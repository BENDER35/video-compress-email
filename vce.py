#!/usr/bin/env python3
"""vce.py - Video Compressor for E-mail.

Detecta si FFmpeg está instalado en Windows/Linux (y macOS de paso), lo instala
si falta y comprime vídeos para que quepan como adjunto en el proveedor de
correo elegido.

Solo usa la biblioteca estándar de Python 3.8+. La instalación de FFmpeg puede
recurrir a imageio-ffmpeg como último recurso (se instala con pip).

Uso rápido:
    python vce.py providers
    python vce.py check --install
    python vce.py compress video.mp4 --provider gmail
"""

from __future__ import annotations

import argparse
import glob
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

__version__ = "1.0.0"

LOG = logging.getLogger("vce")

# Límites nominales de adjuntos (MB decimales). Son valores habituales de las
# cuentas gratuitas; pueden cambiar o depender del plan, por eso se puede
# sobrescribir siempre con --max-mb.
PROVIDERS: Dict[str, Dict[str, object]] = {
    "gmail": {
        "label": "Gmail (cuentas personales)",
        "mb": 25,
        "url": "https://support.google.com/mail/answer/6584",
    },
    "outlook": {
        "label": "Outlook.com / Hotmail / Live",
        "mb": 20,
        "url": "https://support.microsoft.com/en-us/outlook",
    },
    "yahoo": {
        "label": "Yahoo Mail",
        "mb": 25,
        "url": "https://help.yahoo.com/kb/mail",
    },
    "protonmail": {
        "label": "Proton Mail (plan gratuito)",
        "mb": 25,
        "url": "https://proton.me/support",
    },
    "icloud": {
        "label": "iCloud Mail",
        "mb": 25,
        "url": "https://support.apple.com/mail",
    },
}

VIDEO_EXTENSIONS = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mpg", ".mpeg",
    ".wmv", ".flv", ".ts", ".mts", ".3gp", ".ogv", ".vob", ".divx",
}

# Margen de seguridad: el objetivo real es un porcentaje del límite para
# absorber cabeceras MIME/base64 y pequeñas variaciones del codificador.
SAFETY_FACTOR = 0.90
MIN_TARGET_BYTES = 64 * 1024
MIN_VIDEO_BPS = 48_000
MAX_ATTEMPTS = 4
COMMAND_TIMEOUT = 900  # segundos por llamada a ffmpeg

DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
RESOLUTION_RE = re.compile(r"(\d{2,5})x(\d{2,5})")


class VCEError(RuntimeError):
    """Error de usuario (no un traceback)."""


@dataclass
class MediaInfo:
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    has_audio: bool = True
    source: str = "desconocida"


@dataclass
class Result:
    source: Path
    output: Optional[Path]
    status: str  # "ok" | "copiado" | "fallido"
    size: int = 0
    target: int = 0
    message: str = ""


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def human_size(num_bytes: int) -> str:
    value = float(num_bytes)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(value) < 1024.0 or unit == "TiB":
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.2f} {unit}"
        value /= 1024.0
    return f"{value:.2f} TiB"


def os_name() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform == "darwin":
        return "macos"
    return sys.platform


def run_command(cmd: Sequence[str], *, timeout: int = COMMAND_TIMEOUT,
                env: Optional[Dict[str, str]] = None) -> subprocess.CompletedProcess:
    LOG.debug("Ejecutando: %s", " ".join(cmd))
    return subprocess.run(
        list(cmd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
        env=env,
        check=False,
    )


def is_root() -> bool:
    return hasattr(os, "geteuid") and os.geteuid() == 0


def with_sudo(cmd: Sequence[str]) -> List[str]:
    if is_root() or os_name() != "linux":
        return list(cmd)
    if shutil.which("sudo"):
        return ["sudo"] + list(cmd)
    return list(cmd)


def expand_inputs(paths: Iterable[str]) -> List[Path]:
    found: List[Path] = []
    for raw in paths:
        matches = sorted(glob.glob(os.path.expanduser(raw)))
        if not matches:
            LOG.warning("No se encontró ningún archivo para '%s'", raw)
            continue
        for match in matches:
            path = Path(match)
            if path.is_dir():
                for child in sorted(path.rglob("*")):
                    if child.is_file() and child.suffix.lower() in VIDEO_EXTENSIONS:
                        found.append(child)
            elif path.is_file():
                if path.suffix.lower() in VIDEO_EXTENSIONS:
                    found.append(path)
                else:
                    LOG.warning("Omitido (no parece vídeo): %s", path)
    # Eliminar duplicados conservando el orden
    seen = set()
    unique = []
    for path in found:
        key = str(path.resolve())
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def target_bytes_for(provider: str, max_mb: Optional[float]) -> int:
    if max_mb is not None:
        mb = max_mb
    elif provider == "custom":
        raise VCEError("Con --provider custom debes indicar --max-mb.")
    elif provider in PROVIDERS:
        mb = float(PROVIDERS[provider]["mb"])  # type: ignore[index]
    else:
        raise VCEError(
            f"Proveedor desconocido '{provider}'. Opciones: "
            + ", ".join(list(PROVIDERS) + ["custom"])
        )
    if mb <= 0:
        raise VCEError("--max-mb debe ser mayor que 0.")
    return max(MIN_TARGET_BYTES, int(mb * 1000 * 1000 * SAFETY_FACTOR))


# ---------------------------------------------------------------------------
# Detección e instalación de FFmpeg
# ---------------------------------------------------------------------------

def binary_is_valid(path: Optional[str]) -> bool:
    if not path or not Path(path).is_file():
        return False
    try:
        result = run_command([path, "-hide_banner", "-version"], timeout=20)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and "ffmpeg version" in (result.stdout + result.stderr)


def probe_is_valid(path: Optional[str]) -> bool:
    if not path or not Path(path).is_file():
        return False
    try:
        result = run_command([path, "-hide_banner", "-version"], timeout=20)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def sibling_probe(ffmpeg_path: str) -> Optional[str]:
    folder = Path(ffmpeg_path).parent
    name = "ffprobe.exe" if os_name() == "windows" else "ffprobe"
    candidate = folder / name
    if probe_is_valid(str(candidate)):
        return str(candidate)
    found = shutil.which("ffprobe")
    return found if probe_is_valid(found) else None


def known_locations() -> List[str]:
    system = os_name()
    paths = [
        os.environ.get("VCE_FFMPEG"),
        os.environ.get("FFMPEG_BINARY"),
        shutil.which("ffmpeg"),
    ]
    if system == "windows":
        local = os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
        paths += [
            str(Path(local) / "vce" / "ffmpeg" / "bin" / "ffmpeg.exe"),
            str(Path(local) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe"),
            r"C:\ffmpeg\bin\ffmpeg.exe",
            r"C:\ProgramData\chocolatey\bin\ffmpeg.exe",
        ]
    elif system == "linux":
        paths += [
            str(Path.home() / ".vce" / "ffmpeg" / "bin" / "ffmpeg"),
            "/usr/bin/ffmpeg",
            "/usr/local/bin/ffmpeg",
        ]
    elif system == "macos":
        paths += [
            "/opt/homebrew/bin/ffmpeg",
            "/usr/local/bin/ffmpeg",
            str(Path.home() / ".vce" / "ffmpeg" / "bin" / "ffmpeg"),
        ]
    return [p for p in paths if p]


def install_via_pip() -> Optional[str]:
    """Último recurso: imageio-ffmpeg trae un binario estático."""
    LOG.info("Probando instalación alternativa con imageio-ffmpeg (pip)...")
    cmd = [sys.executable, "-m", "pip", "install", "--user", "--disable-pip-version-check",
           "imageio-ffmpeg"]
    result = run_command(cmd, timeout=600)
    if result.returncode != 0:
        LOG.debug("pip falló: %s", result.stderr.strip()[-800:])
        return None
    probe = run_command(
        [sys.executable, "-c",
         "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
        timeout=60,
    )
    path = probe.stdout.strip().splitlines()
    if probe.returncode == 0 and path and binary_is_valid(path[-1]):
        return path[-1]
    return None


def install_ffmpeg_windows() -> Optional[str]:
    LOG.info("Instalando FFmpeg en Windows...")
    candidates = [
        ("winget", ["winget", "install", "--id", "Gyan.FFmpeg", "-e",
                    "--accept-source-agreements", "--accept-package-agreements",
                    "--disable-interactivity"]),
        ("choco", ["choco", "install", "ffmpeg", "-y", "--no-progress"]),
        ("scoop", ["scoop", "install", "ffmpeg"]),
    ]
    for name, cmd in candidates:
        if not shutil.which(name):
            continue
        LOG.info("Usando %s...", name)
        try:
            result = run_command(cmd, timeout=900)
        except subprocess.SubprocessError as exc:
            LOG.warning("%s falló: %s", name, exc)
            continue
        if result.returncode == 0:
            resolved = next((p for p in known_locations() if binary_is_valid(p)), None)
            if resolved:
                return resolved
        LOG.warning("%s terminó con código %s", name, result.returncode)

    LOG.info("Descargando build estático de gyan.dev...")
    url = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
    local = os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
    destination = Path(local) / "vce" / "ffmpeg"
    try:
        destination.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "ffmpeg.zip"
            with urllib.request.urlopen(url, timeout=120) as response, \
                    archive.open("wb") as handle:
                shutil.copyfileobj(response, handle)
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(tmp)
            exe = next(
                (p for p in Path(tmp).rglob("ffmpeg.exe") if "bin" in p.parts),
                None,
            )
            if not exe:
                raise VCEError("No se encontró ffmpeg.exe dentro del ZIP descargado.")
            target_dir = destination / "bin"
            target_dir.mkdir(parents=True, exist_ok=True)
            for binary in ("ffmpeg.exe", "ffprobe.exe"):
                candidate = exe.parent / binary
                if candidate.is_file():
                    shutil.copy2(candidate, target_dir / binary)
        os.environ["PATH"] = str(destination / "bin") + os.pathsep + os.environ.get("PATH", "")
        resolved = str(destination / "bin" / "ffmpeg.exe")
        return resolved if binary_is_valid(resolved) else None
    except (OSError, zipfile.BadZipFile, VCEError) as exc:
        LOG.warning("Descarga directa fallida: %s", exc)
        return install_via_pip()


def install_ffmpeg_linux() -> Optional[str]:
    LOG.info("Instalando FFmpeg en Linux...")
    managers: List[Tuple[str, List[str]]] = [
        ("apt-get", ["apt-get", "install", "-y", "ffmpeg"]),
        ("dnf", ["dnf", "install", "-y", "ffmpeg"]),
        ("yum", ["yum", "install", "-y", "ffmpeg"]),
        ("pacman", ["pacman", "-S", "--noconfirm", "ffmpeg"]),
        ("zypper", ["zypper", "--non-interactive", "install", "ffmpeg"]),
        ("apk", ["apk", "add", "ffmpeg"]),
    ]
    for name, args in managers:
        if not shutil.which(name):
            continue
        LOG.info("Usando %s...", name)
        try:
            if name == "apt-get" and not is_root():
                run_command(with_sudo(["apt-get", "update"]), timeout=600)
            result = run_command(with_sudo(args), timeout=900)
        except subprocess.SubprocessError as exc:
            LOG.warning("%s falló: %s", name, exc)
            continue
        if result.returncode == 0:
            resolved = next((p for p in known_locations() if binary_is_valid(p)), None)
            if resolved:
                return resolved
        LOG.warning("%s terminó con código %s: %s", name, result.returncode,
                    result.stderr.strip()[-300:])
    return install_via_pip()


def install_ffmpeg_macos() -> Optional[str]:
    LOG.info("Instalando FFmpeg en macOS...")
    if shutil.which("brew"):
        result = run_command(["brew", "install", "ffmpeg"], timeout=900)
        if result.returncode == 0:
            resolved = next((p for p in known_locations() if binary_is_valid(p)), None)
            if resolved:
                return resolved
    return install_via_pip()


def resolve_ffmpeg(allow_install: bool = True) -> Tuple[str, Optional[str]]:
    for candidate in known_locations():
        if binary_is_valid(candidate):
            LOG.info("FFmpeg encontrado: %s", candidate)
            return candidate, sibling_probe(candidate)

    if not allow_install:
        raise VCEError(
            "FFmpeg no está instalado. Ejecuta: python vce.py install-ffmpeg"
        )

    system = os_name()
    if system == "windows":
        installed = install_ffmpeg_windows()
    elif system == "linux":
        installed = install_ffmpeg_linux()
    elif system == "macos":
        installed = install_ffmpeg_macos()
    else:
        installed = install_via_pip()

    if not installed or not binary_is_valid(installed):
        raise VCEError(
            "No se pudo instalar FFmpeg automáticamente. Instálalo manualmente "
            "o define VCE_FFMPEG con la ruta al ejecutable."
        )
    LOG.info("FFmpeg instalado correctamente: %s", installed)
    return installed, sibling_probe(installed)


# ---------------------------------------------------------------------------
# Sondeo del archivo
# ---------------------------------------------------------------------------

def probe_media(path: Path, ffmpeg: str, ffprobe: Optional[str]) -> MediaInfo:
    info = MediaInfo()
    if ffprobe and Path(ffprobe).is_file():
        cmd = [
            ffprobe, "-v", "error", "-show_entries",
            "format=duration:stream=index,codec_type,width,height",
            "-of", "default=noprint_wrappers=1", str(path),
        ]
        try:
            result = run_command(cmd, timeout=90)
            if result.returncode == 0:
                info.source = "ffprobe"
                for line in result.stdout.splitlines():
                    if line.startswith("duration="):
                        try:
                            info.duration = float(line.split("=", 1)[1])
                        except ValueError:
                            pass
                    elif line.startswith("width="):
                        try:
                            info.width = int(line.split("=", 1)[1])
                        except ValueError:
                            pass
                    elif line.startswith("height="):
                        try:
                            info.height = int(line.split("=", 1)[1])
                        except ValueError:
                            pass
                    elif line.startswith("codec_type=audio"):
                        info.has_audio = True
                if info.duration:
                    return info
        except subprocess.SubprocessError:
            LOG.debug("ffprobe falló, se usará ffmpeg.")
        info.has_audio = True

    # Fallback: parsear la salida informativa de ffmpeg
    try:
        result = run_command(
            [ffmpeg, "-hide_banner", "-i", str(path)], timeout=90
        )
    except subprocess.SubprocessError as exc:
        LOG.debug("No se pudo sondear el archivo: %s", exc)
        return info
    text = result.stderr + result.stdout
    match = DURATION_RE.search(text)
    if match:
        hours, minutes, seconds = match.groups()
        info.duration = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
        info.source = "ffmpeg -i"
    resolution = RESOLUTION_RE.search(text)
    if resolution:
        info.width, info.height = int(resolution.group(1)), int(resolution.group(2))
    info.has_audio = bool(re.search(r"Stream #\d+:\d+.*Audio:", text))
    return info


def encoder_available(ffmpeg: str, encoder: str) -> bool:
    try:
        result = run_command([ffmpeg, "-hide_banner", "-encoders"], timeout=60)
    except subprocess.SubprocessError:
        return False
    return encoder in result.stdout


# ---------------------------------------------------------------------------
# Compresión
# ---------------------------------------------------------------------------

def choose_audio_bps(total_bps: int, has_audio: bool, requested_kbps: int) -> int:
    if not has_audio:
        return 0
    wanted = requested_kbps * 1000
    return max(32_000, min(wanted, int(total_bps * 0.12)))


def scale_filter(width: Optional[int], height: Optional[int],
                 max_width: Optional[int], max_height: Optional[int],
                 factor: float = 1.0) -> Optional[List[str]]:
    limit_w = max_width
    limit_h = max_height
    if factor < 1.0:
        base_w = width or 1920
        base_h = height or 1080
        limit_w = int((max_width or base_w) * factor)
        limit_h = int((max_height or base_h) * factor)
    if not limit_w and not limit_h:
        return None
    w = str(limit_w) if limit_w else "iw"
    h = str(limit_h) if limit_h else "ih"
    return [
        "-vf",
        f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2",
    ]


def encode_attempt(ffmpeg: str, src: Path, dst: Path, info: MediaInfo,
                   target: int, video_bps: int, audio_bps: int, opts: argparse.Namespace,
                   log_prefix: str, factor: float) -> bool:
    scale = scale_filter(info.width, info.height, opts.max_width, opts.max_height, factor)
    null_device = "NUL" if os_name() == "windows" else "/dev/null"
    common = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src)]
    if scale:
        common += scale

    pass1 = common + [
        "-c:v", opts.vcodec, "-b:v", str(video_bps), "-preset", opts.preset,
        "-pass", "1", "-passlogfile", log_prefix, "-an",
        "-f", "null", null_device,
    ]
    result = run_command(pass1)
    if result.returncode != 0:
        LOG.debug("Pass 1 falló: %s", result.stderr.strip()[-1500:])
        return False

    pass2 = common + [
        "-c:v", opts.vcodec, "-b:v", str(video_bps), "-preset", opts.preset,
        "-pass", "2", "-passlogfile", log_prefix, "-pix_fmt", "yuv420p",
    ]
    if audio_bps > 0:
        pass2 += ["-c:a", "aac", "-b:a", str(audio_bps)]
    else:
        pass2 += ["-an"]
    pass2 += ["-movflags", "+faststart", str(dst)]

    result = run_command(pass2)
    if result.returncode != 0:
        LOG.debug("Pass 2 falló: %s", result.stderr.strip()[-1500:])
        return False
    return dst.is_file() and dst.stat().st_size > 0


def encode_crf_fallback(ffmpeg: str, src: Path, dst: Path, info: MediaInfo,
                        target: int, opts: argparse.Namespace) -> bool:
    """Cuando no hay duración conocida, probamos CRF creciente."""
    scale = scale_filter(info.width, info.height, opts.max_width, opts.max_height)
    for crf in (26, 30, 34, 38, 42):
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src)]
        if scale:
            cmd += scale
        cmd += ["-c:v", opts.vcodec, "-crf", str(crf), "-preset", opts.preset,
                "-pix_fmt", "yuv420p"]
        if info.has_audio:
            cmd += ["-c:a", "aac", "-b:a", "64k"]
        else:
            cmd += ["-an"]
        cmd += ["-movflags", "+faststart", str(dst)]
        result = run_command(cmd)
        if result.returncode != 0:
            LOG.debug("CRF %s falló: %s", crf, result.stderr.strip()[-600:])
            continue
        if dst.is_file() and dst.stat().st_size <= target:
            return True
    return False


def compress_one(src: Path, ffmpeg: str, ffprobe: Optional[str],
                 target: int, opts: argparse.Namespace) -> Result:
    size = src.stat().st_size
    output_dir = opts.output_dir or src.parent
    output_dir = Path(os.path.expanduser(str(output_dir)))
    output_dir.mkdir(parents=True, exist_ok=True)

    suffix = str(opts.suffix).strip()
    if suffix.startswith("."):
        name = f"{src.stem}{suffix}"
    else:
        name = f"{src.stem}_{suffix.lstrip('_')}"
    dst = output_dir / name
    if dst.resolve() == src.resolve() and not opts.overwrite:
        dst = output_dir / f"{src.stem}_vce.mp4"

    if dst.exists() and not opts.overwrite:
        LOG.warning("Ya existe %s (usa --overwrite para reemplazarlo)", dst)
        return Result(src, dst, "fallido", size, target, "El archivo de salida ya existe.")

    if size <= target:
        if opts.skip_small:
            LOG.info("%s ya cabe (%s <= %s). Se omite.", src.name, human_size(size), human_size(target))
            return Result(src, None, "copiado", size, target, "Ya cumple el límite; no se recodifica.")
        LOG.info("%s ya cabe (%s). Se copia sin recodificar.", src.name, human_size(size))
        shutil.copy2(src, dst)
        return Result(src, dst, "copiado", size, target, "Copiado sin recodificar.")

    info = probe_media(src, ffmpeg, ffprobe)
    LOG.info(
        "Sondeo de %s: duración=%s, resolución=%sx%s, audio=%s (%s)",
        src.name,
        f"{info.duration:.1f}s" if info.duration else "desconocida",
        info.width or "?", info.height or "?", "sí" if info.has_audio else "no",
        info.source,
    )

    if not encoder_available(ffmpeg, opts.vcodec):
        if opts.vcodec != "libx264":
            LOG.warning("El codificador %s no está disponible; se usa libx264.", opts.vcodec)
            opts.vcodec = "libx264"
        if not encoder_available(ffmpeg, "libx264"):
            raise VCEError("FFmpeg no incluye libx264. Instala un build con H.264.")

    if not info.duration or info.duration <= 0:
        LOG.warning("Duración desconocida: se usa el modo CRF iterativo.")
        ok = encode_crf_fallback(ffmpeg, src, dst, info, target, opts)
        if ok:
            return Result(src, dst, "ok", dst.stat().st_size, target, "Comprimido (modo CRF).")
        if dst.exists():
            dst.unlink()
        return Result(src, None, "fallido", size, target, "No se alcanzó el tamaño objetivo.")

    total_bps = target * 8 / info.duration
    audio_bps = choose_audio_bps(int(total_bps), info.has_audio, opts.audio_kbps)
    video_bps = max(MIN_VIDEO_BPS, int(total_bps * SAFETY_FACTOR) - audio_bps)

    with tempfile.TemporaryDirectory(prefix="vce-pass-") as tmp:
        log_prefix = str(Path(tmp) / "passlog")
        factor = 1.0
        for attempt in range(1, MAX_ATTEMPTS + 1):
            LOG.info(
                "Intento %s/%s: vídeo=%s kbps, audio=%s kbps, escala=%.2f",
                attempt, MAX_ATTEMPTS, video_bps // 1000, audio_bps // 1000, factor,
            )
            if dst.exists():
                dst.unlink()
            ok = encode_attempt(ffmpeg, src, dst, info, target, video_bps,
                                audio_bps, opts, log_prefix, factor)
            if not ok:
                continue
            final_size = dst.stat().st_size
            LOG.info("Resultado: %s / objetivo %s", human_size(final_size), human_size(target))
            if final_size <= target:
                return Result(src, dst, "ok", final_size, target,
                              f"Comprimido en {attempt} intento(s).")
            ratio = final_size / target
            video_bps = max(MIN_VIDEO_BPS, int(video_bps / max(1.10, ratio ** 0.8)))
            if audio_bps > 0:
                audio_bps = max(32_000, int(audio_bps * 0.85))
            if attempt >= 2:
                factor = max(0.5, factor * 0.8)

    if dst.exists():
        dst.unlink()
    return Result(src, None, "fallido", size, target,
                  f"No se alcanzó el límite tras {MAX_ATTEMPTS} intentos.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vce.py",
        description="Comprime vídeos para enviarlos por correo (FFmpeg multiplataforma).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Ejemplos:\n"
            "  python vce.py providers\n"
            "  python vce.py check --install\n"
            "  python vce.py compress vacaciones.mp4 --provider gmail\n"
            "  python vce.py compress *.mkv --provider outlook -o ./listo\n"
            "  python vce.py compress video.mp4 --max-mb 10 --max-width 1280\n"
        ),
    )
    parser.add_argument("--version", action="version", version=f"vce {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="Muestra trazas de depuración.")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("providers", help="Lista los proveedores y sus límites.")

    check = sub.add_parser("check", help="Comprueba FFmpeg (y lo instala con --install).")
    check.add_argument("--install", action="store_true", help="Instálalo si no está.")

    sub.add_parser("install-ffmpeg", help="Instala FFmpeg de forma explícita.")

    comp = sub.add_parser("compress", help="Comprime uno o varios vídeos.")
    comp.add_argument("inputs", nargs="+", help="Archivos, directorios o comodines.")
    provider = comp.add_mutually_exclusive_group()
    provider.add_argument("--provider", default="gmail",
                          help="Proveedor de correo (por defecto: gmail).")
    provider.add_argument("--max-mb", type=float, default=None,
                          help="Límite personalizado en MB (se aplica margen de seguridad).")
    comp.add_argument("-o", "--output-dir", default=None, help="Directorio de salida.")
    comp.add_argument("--suffix", default="_vce.mp4", help="Sufijo/nombre de salida.")
    comp.add_argument("--overwrite", action="store_true", help="Sobrescribe salidas existentes.")
    comp.add_argument("--skip-small", action="store_true",
                      help="No crea archivo si el original ya cabe (por defecto lo copia).")
    comp.add_argument("--vcodec", default="libx264", help="Codificador de vídeo (libx264/libx265).")
    comp.add_argument("--preset", default="medium",
                      help="Preset de FFmpeg (ultrafast, faster, medium, slow...).")
    comp.add_argument("--audio-kbps", type=int, default=128, help="Audio máximo en kbps.")
    comp.add_argument("--max-width", type=int, default=None, help="Ancho máximo en píxeles.")
    comp.add_argument("--max-height", type=int, default=None, help="Alto máximo en píxeles.")
    comp.add_argument("--no-install", action="store_true",
                      help="No intente instalar FFmpeg si falta.")
    return parser


def print_providers() -> None:
    print("Límites nominales de adjuntos (se aplica un margen de seguridad del 10 %):")
    for key, data in PROVIDERS.items():
        print(f"  {key:<12} {data['mb']:>3} MB  - {data['label']}")
        print(f"               Docs: {data['url']}")
    print("  custom        usa --max-mb N")
    print("\nEjemplo: python vce.py compress video.mp4 --provider gmail")


def cmd_check(args: argparse.Namespace) -> int:
    try:
        ffmpeg, ffprobe = resolve_ffmpeg(allow_install=args.install)
    except VCEError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"FFmpeg : {ffmpeg}")
    print(f"Versión: {run_command([ffmpeg, '-version']).stdout.splitlines()[0]}")
    print(f"ffprobe: {ffprobe or 'no disponible (se usa ffmpeg -i como alternativa)'}")
    print(f"Sistema: {os_name()} ({platform.platform()})")
    print("Estado : OK")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    try:
        ffmpeg, _ = resolve_ffmpeg(allow_install=True)
    except VCEError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"FFmpeg listo para usar: {ffmpeg}")
    return 0


def cmd_compress(args: argparse.Namespace) -> int:
    try:
        target = target_bytes_for(args.provider, args.max_mb)
    except VCEError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    label = args.provider if args.max_mb is None else f"custom ({args.max_mb:g} MB)"
    print(f"Objetivo: {human_size(target)} ({label}, con margen del 10 %).", flush=True)

    try:
        ffmpeg, ffprobe = resolve_ffmpeg(allow_install=not args.no_install)
    except VCEError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    inputs = expand_inputs(args.inputs)
    if not inputs:
        print("ERROR: no hay vídeos válidos en la entrada.", file=sys.stderr)
        return 2

    results: List[Result] = []
    for index, src in enumerate(inputs, 1):
        print(f"\n[{index}/{len(inputs)}] {src}")
        try:
            results.append(compress_one(src, ffmpeg, ffprobe, target, args))
        except VCEError as exc:
            print(f"ERROR con {src.name}: {exc}", file=sys.stderr)
            results.append(Result(src, None, "fallido", src.stat().st_size, target, str(exc)))
        except subprocess.SubprocessError as exc:
            print(f"ERROR inesperado con {src.name}: {exc}", file=sys.stderr)
            results.append(Result(src, None, "fallido", src.stat().st_size, target, str(exc)))

    print("\n" + "=" * 64)
    print("Resumen")
    print("=" * 64)
    for result in results:
        icon = {"ok": "OK ", "copiado": "-- ", "fallido": "ERR"}[result.status]
        print(f"[{icon}] {result.source.name}: {result.message}")
        if result.output and result.status == "ok":
            print(f"       -> {result.output} ({human_size(result.size)})")
    failures = sum(1 for r in results if r.status == "fallido")
    print(f"\nCorrectos: {len(results) - failures} | Fallidos: {failures}")
    return 1 if failures else 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "providers":
        print_providers()
        return 0
    if args.command == "check":
        return cmd_check(args)
    if args.command == "install-ffmpeg":
        return cmd_install(args)
    if args.command == "compress":
        return cmd_compress(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
