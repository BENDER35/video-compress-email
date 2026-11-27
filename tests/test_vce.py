"""Pruebas básicas de vce.py (generan un vídeo sintético con FFmpeg)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import vce  # noqa: E402


class TestProviderLimits(unittest.TestCase):
    def test_gmail_target_includes_safety_margin(self):
        expected = int(25 * 1000 * 1000 * vce.SAFETY_FACTOR)
        self.assertEqual(vce.target_bytes_for("gmail", None), expected)

    def test_custom_limit(self):
        expected = max(vce.MIN_TARGET_BYTES, int(8 * 1_000_000 * vce.SAFETY_FACTOR))
        self.assertEqual(vce.target_bytes_for("custom", 8), expected)

    def test_unknown_provider_raises(self):
        with self.assertRaises(vce.VCEError):
            vce.target_bytes_for("no-existe", None)

    def test_custom_requires_max_mb(self):
        with self.assertRaises(vce.VCEError):
            vce.target_bytes_for("custom", None)


class TestCompression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.ffmpeg, cls.ffprobe = vce.resolve_ffmpeg(allow_install=False)
        except vce.VCEError as exc:
            raise unittest.SkipTest(str(exc))
        if not vce.encoder_available(cls.ffmpeg, "libx264"):
            raise unittest.SkipTest("Este FFmpeg no incluye libx264")

    def make_video(self, folder: Path) -> Path:
        src = folder / "sintetico.mp4"
        cmd = [
            self.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=640x480:rate=25",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=22050",
            "-t", "6", "-c:v", "libx264", "-b:v", "1500k", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", str(src),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            self.fail(f"No se pudo generar el vídeo de prueba: {result.stderr}")
        return src

    def parse_args(self, src: Path, out: Path, extra=None):
        argv = ["compress", str(src), "--max-mb", "0.15",
                "--preset", "ultrafast", "-o", str(out), "--overwrite"]
        if extra:
            argv += extra
        return vce.build_parser().parse_args(argv)

    def test_compress_respects_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            src = self.make_video(folder)
            out = folder / "salida"
            out.mkdir()
            target = vce.target_bytes_for("custom", 0.15)
            args = self.parse_args(src, out)
            result = vce.compress_one(src, self.ffmpeg, self.ffprobe, target, args)
            self.assertEqual(result.status, "ok", result.message)
            self.assertIsNotNone(result.output)
            self.assertLessEqual(result.size, target)
            self.assertLess(result.size, src.stat().st_size)

    def test_skip_small_copies_without_reencoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            src = self.make_video(folder)
            out = folder / "salida"
            out.mkdir()
            args = self.parse_args(src, out, ["--skip-small", "--max-mb", "100"])
            # --max-mb duplicado: se usa el último valor
            target = vce.target_bytes_for("custom", 100)
            result = vce.compress_one(src, self.ffmpeg, self.ffprobe, target, args)
            self.assertEqual(result.status, "copiado", result.message)
            self.assertIsNone(result.output)

    def test_probe_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self.make_video(Path(tmp))
            info = vce.probe_media(src, self.ffmpeg, self.ffprobe)
            self.assertIsNotNone(info.duration)
            self.assertGreater(info.duration, 0)
            self.assertEqual(info.width, 640)
            self.assertEqual(info.height, 480)


if __name__ == "__main__":
    unittest.main()
