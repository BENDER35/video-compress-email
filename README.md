# Mirror Status
- GitHub: https://github.com/BENDER35/comp_vid_multicor
- GitLab: https://gitlab.com/BENDER_5000/comp_vid_multicor

This project is mirrored between GitHub and GitLab for backup and accessibility.


[English](README.en.md) · [Asturianu / Bable](README.ast.md) · [Guía didáctica (ES)](docs/GUIA_DIDACTICA_ES.md) · [Tutorial (EN)](docs/TUTORIAL_EN.md) · [Guía didáctica (AST)](docs/GUIA_DIDAUTICA_AST.md)

`vce.py` es un script de Python 3 (sin dependencias obligatorias) que:

1. **Detecta el sistema operativo** (Windows, Linux y también macOS) y comprueba si `ffmpeg` está disponible.
2. **Instala FFmpeg automáticamente** si no está: `winget`/`choco`/`scoop` o ZIP estático en Windows; `apt`/`dnf`/`yum`/`pacman`/`zypper`/`apk` en Linux; `brew` en macOS; y siempre como último recurso `imageio-ffmpeg` vía `pip`.
3. **Comprime vídeos** con codificación **two-pass** para acercarse al máximo permitido por el proveedor de correo, sin pasarse.

> El límite se aplica con un **margen de seguridad del 10 %** para absorber cabeceras MIME/codificación base64 del adjunto.

## Proveedores incluidos

| Clave | Proveedor | Límite nominal | Objetivo real del script |
|---|---|---:|---:|
| `gmail` | Gmail (cuentas personales) | 25 MB | 22,5 MB |
| `outlook` | Outlook.com / Hotmail / Live | 20 MB | 18 MB |
| `yahoo` | Yahoo Mail | 25 MB | 22,5 MB |
| `protonmail` | Proton Mail (plan gratuito) | 25 MB | 22,5 MB |
| `icloud` | iCloud Mail | 25 MB | 22,5 MB |
| `custom` | Cualquiera (con `--max-mb N`) | N MB | N × 0,9 MB |

Los límites son valores habituales de cuentas gratuitas y **pueden cambiar según el plan o la fecha**. Consulta siempre la documentación oficial y usa `--max-mb` si tu proveedor tiene otro límite. Referencia confirmada: [Gmail, 25 MB](https://support.google.com/mail/answer/6584).

## Instalación rápida

No hay que instalar nada si ya tienes Python 3.8+:

```bash
git clone https://github.com/BENDER35/video-compress-email.git
cd video-compress-email
python vce.py check --install
```

En Windows, si Python no está en el PATH, usa `py vce.py ...`.

## Uso

```bash
# Ver proveedores y límites
python vce.py providers

# Comprobar FFmpeg (instalarlo si falta)
python vce.py check --install

# Comprimir un vídeo para Gmail
python vce.py compress vacaciones.mp4 --provider gmail

# Varios archivos, carpeta completa o comodines, para Outlook
python vce.py compress *.mkv --provider outlook -o ./listo

# Límite propio de 10 MB y reducir resolución a 1280 px de ancho
python vce.py compress charla.mp4 --max-mb 10 --max-width 1280

# No recodificar si el archivo ya cabe
python vce.py compress pequeno.mp4 --provider gmail --skip-small
```

Salida por defecto: `<mismo directorio>/<nombre>_vce.mp4`. Usa `--overwrite` para reemplazar archivos existentes.

### Opciones principales

| Opción | Descripción |
|---|---|
| `--provider` | Proveedor de la tabla (`gmail` por defecto). |
| `--max-mb N` | Límite personalizado; incompatible con `--provider`. |
| `-o, --output-dir` | Carpeta de salida. |
| `--suffix` | Nombre del archivo resultante (por defecto `_vce.mp4`). |
| `--overwrite` | Sobrescribe salidas previas. |
| `--skip-small` | Omite (sin copiar) los archivos que ya caben. |
| `--vcodec` | `libx264` (por defecto) o `libx265`. |
| `--preset` | Preset de FFmpeg: `ultrafast`, `faster`, `medium`, `slow`... |
| `--audio-kbps` | Audio máximo en kbps (por defecto 128). |
| `--max-width`, `--max-height` | Tope de resolución, manteniendo proporción. |
| `--no-install` | Error si FFmpeg no está, sin intentar instalarlo. |
| `-v, --verbose` | Trazas de depuración. |

## Cómo funciona la compresión

1. Lee la duración, resolución y presencia de audio (`ffprobe`, o `ffmpeg -i` si no hay `ffprobe`).
2. Calcula el bitrate total: `(objetivo_bytes × 8) / duración`, y reserva hasta un 12 % para audio.
3. Ejecuta **two-pass** con H.264 (x264) y AAC, `+faststart` para reproducción streaming.
4. Si el resultado sigue demasiado grande, baja el bitrate y, a partir del segundo intento, reduce también la resolución (máximo 4 intentos).
5. Si no se conoce la duración, usa un modo alternativo por CRF creciente.
6. Si el original ya cabe, lo copia sin recodificar (con `--skip-small` directamente lo omite).

> **Consejo:** para vídeos muy cortos (segundos), un límite muy pequeño puede ser imposible sin destruir la calidad. Prueba con `--max-width 960` o un preset más lento (`--preset slow`).

## Instalación manual de FFmpeg

Si la instalación automática falla (por falta de permisos, por ejemplo):

- **Windows:** `winget install --id Gyan.FFmpeg -e` o descarga un build de <https://www.gyan.dev/ffmpeg/builds/>.
- **Linux (Debian/Ubuntu):** `sudo apt install ffmpeg`
- **Linux (Fedora):** `sudo dnf install ffmpeg` (puede requerir RPM Fusion).
- **Linux (Arch):** `sudo pacman -S ffmpeg`
- **macOS:** `brew install ffmpeg`
- **Cualquiera:** `python -m pip install --user imageio-ffmpeg` y define `VCE_FFMPEG` con la ruta que imprime `imageio_ffmpeg.get_ffmpeg_exe()`.

También puedes forzar un binario concreto con la variable de entorno `VCE_FFMPEG`.

## Espejo automático GitHub ↔ GitLab

- GitHub → GitLab: `.github/workflows/mirror-to-gitlab.yml` (GitHub Actions), mediante una **deploy key SSH con permiso de escritura** añadida al proyecto de GitLab.
- GitLab → GitHub: `.gitlab-ci.yml` (GitLab CI), mediante un token de GitHub.

Secretos/variables necesarios:

- GitHub: secreto de repositorio `GITLAB_SSH_KEY` con la clave privada ed25519 de la deploy key (la pública se registra en GitLab con `can_push: true`). Opcionalmente, la variable `GITLAB_REPO` para cambiar la URL destino.
- GitLab: variable CI/CD protegida y enmascarada `GH_TOKEN` (token de GitHub con permiso `repo`). La variable `GITHUB_REPO` permite cambiar la URL destino.

> Se prefiere una deploy key frente a un token de GitLab porque no caduca. Si usas un token PAT en su lugar, crea el secreto `GITLAB_TOKEN` y cambia el workflow para emplearlo.

El bucle se corta solo: cuando un lado ya está actualizado, `git push` no genera evento y la sincronización se detiene.

## Release

El paquete ZIP de la release contiene el script, los README, las guías, los tests y la licencia; no incluye `.git` ni configuraciones de CI. Puedes generarlo con:

```bash
python scripts/build_release.py
```

## Licencia

MIT — consulta [LICENSE](LICENSE).

## Uso en Windows

- **WSL2 (recomendado):** `wsl --install`, después abre Ubuntu y ejecuta los scripts `.sh` como en Linux.
- **PowerShell nativo:** los scripts de espejo tienen versión `.ps1` en `scripts/`:

```powershell
$env:GITLAB_TOKEN = "tu-token-de-gitlab"
.\scripts\mirror-to-gitlab.ps1
$env:GH_TOKEN = "tu-token-de-github"
.\scripts\mirror-to-github.ps1
```

- Si el script principal solo existe en Bash, ejecútalo desde WSL o Git Bash.


## Uso en Android

- **Termux (recomendado):** instala Termux desde F-Droid y ejecuta `pkg update && pkg install git openssh`; después clona el repositorio con `git clone <url>`.
- **Scripts de espejo para Termux:** están en `scripts/` con el sufijo `.termux.sh`:

```bash
export GITLAB_TOKEN="tu-token-de-gitlab"
./scripts/mirror-to-gitlab.termux.sh
export GH_TOKEN="tu-token-de-github"
./scripts/mirror-to-github.termux.sh
```

- Los scripts `.sh` originales también funcionan en Termux. Si alguna herramienta requiere escritorio, usa `proot-distro install ubuntu`.


## Versión Windows (.NET)

El espejo también está implementado en C#/.NET 10 en `dotnet/MirrorNet`:

```powershell
cd dotnet\MirrorNet
dotnet publish -c Release -r win-x64 --self-contained false
$env:GITLAB_TOKEN = "tu-token-de-gitlab"
.\bin\Release\net10.0\win-x64\publish\MirrorNet.exe --to=gitlab
$env:GH_TOKEN = "tu-token-de-github"
.\bin\Release\net10.0\win-x64\publish\MirrorNet.exe --to=github
```

Los repositorios de destino ya vienen configurados en `mirror.json`; también puedes indicarlos con `--repo=owner/name.git`.

<!-- PLATAFORMAS:INICIO -->
## Plataformas: Windows · Android (APK) · Termux y espejo GitHub <-> GitLab

| Plataforma | Versión en este repo | Uso |
|---|---|---|
| Linux | Programa principal del repo (`vce.py`) | Ejecuta el programa como indica el README principal |
| Windows | `windows/video-compress-email.cmd` / `windows/video-compress-email.ps1` | `powershell -ExecutionPolicy Bypass -File windows\video-compress-email.ps1 --list` · `windows\video-compress-email.cmd` |
| Android (APK) | `android/video-compress-email.apk` (WebView + puente a Termux) | Instala el APK y pulsa «Ejecutar en Termux» (requiere Termux de F-Droid) |
| Termux | `termux/video-compress-email.sh` | `bash termux/video-compress-email.sh --install` · `bash termux/video-compress-email.sh --list` · `bash termux/video-compress-email.sh --run 1` |

- **Espejo bidireccional automático:** GitHub: https://github.com/BENDER35/video-compress-email · GitLab: https://gitlab.com/BENDER_5000/video-compress-email
- GitLab → GitHub: *push mirror* nativo de GitLab (Settings → Repository → Mirroring) + respaldo `mirror-pull-gitlab.yml`.
- GitHub → GitLab: workflow `mirror-to-gitlab.yml` + `scripts/mirror.sh --to gitlab` (sin `--force`; si diverge, avisa).
- Verificar sin escribir: `bash scripts/mirror.sh --to gitlab --verify` y `bash scripts/mirror.sh --to github --verify`.
- Detalle completo y comandos de compilación: [`PLATAFORMAS.md`](PLATAFORMAS.md).
<!-- PLATAFORMAS:FIN -->
