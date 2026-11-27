# vce.py — Comprime vidéos pa unvialos per corréu

[Español](README.md) · [English](README.en.md) · [Guía didáctica (ES)](docs/GUIA_DIDACTICA_ES.md) · [Tutorial (EN)](docs/TUTORIAL_EN.md) · [Guía didáctica (AST)](docs/GUIA_DIDAUTICA_AST.md)

`vce.py` ye un script de Python 3 (sin dependicies obligatories) que:

1. **Detecta'l sistema operativu** (Windows, Linux y tamién macOS) y comprueba si `ffmpeg` ta disponible.
2. **Instala FFmpeg automáticamente** si nun lu ta: `winget`/`choco`/`scoop` o un ZIP estáticu en Windows; `apt`/`dnf`/`yum`/`pacman`/`zypper`/`apk` en Linux; `brew` en macOS; y como últimu recursu `imageio-ffmpeg` per `pip`.
3. **Comprime los vidéos** con codificación **de dos pasaes** pa averase al máximu permitíu pol proveedor de corréu ensin pasase.

> Aplícase un **marxe de seguridá del 10 %** por mor de les cabeceres MIME y la codificación base64 del ficheru adjuntu.

## Proveedores incluyíos

| Clave | Proveedor | Llende nominal | Oxetivu real del script |
|---|---|---:|---:|
| `gmail` | Gmail (cuentes personales) | 25 MB | 22,5 MB |
| `outlook` | Outlook.com / Hotmail / Live | 20 MB | 18 MB |
| `yahoo` | Yahoo Mail | 25 MB | 22,5 MB |
| `protonmail` | Proton Mail (plan gratuitu) | 25 MB | 22,5 MB |
| `icloud` | iCloud Mail | 25 MB | 22,5 MB |
| `custom` | Cualquiera (con `--max-mb N`) | N MB | N × 0,9 MB |

Estes llendes son valores habituales de cuentes gratuites y **pueden camudar según el plan o la data**. Mira siempre la documentación oficial del proveedor y usa `--max-mb` si la tuya llende ye otra. Referencia confirmada: [Gmail, 25 MB](https://support.google.com/mail/answer/6584).

## Instalación rápida

Nun hai que instalar nada si yá tienes Python 3.8+:

```bash
git clone https://github.com/BENDER35/video-compress-email.git
cd video-compress-email
python vce.py check --install
```

En Windows, si Python nun ta nel PATH, usa `py vce.py ...`.

## Usu

```bash
# Ver los proveedores y les llendes
python vce.py providers

# Comprobar FFmpeg (instalalu si falta)
python vce.py check --install

# Comprimir un vidéu pa Gmail
python vce.py compress vacaciones.mp4 --provider gmail

# Dellos ficheros, una carpeta entera o comodines, pa Outlook
python vce.py compress *.mkv --provider outlook -o ./llistu

# Llende propia de 10 MB y tope d'anchu de 1280 px
python vce.py compress charla.mp4 --max-mb 10 --max-width 1280

# Nun recodificar si'l ficheru yá cabe
python vce.py compress pequeno.mp4 --provider gmail --skip-small
```

La salida por defectu: `<mesmu directoriu>/<nome>_vce.mp4`. Usa `--overwrite` pa reemplazar ficheros esistentes.

### Opciones principales

| Opción | Descripción |
|---|---|
| `--provider` | Proveedor de la tabla (`gmail` por defectu). |
| `--max-mb N` | Llende personalizada; nun se pue usar con `--provider`. |
| `-o, --output-dir` | Direutoriu de salida. |
| `--suffix` | Nome del ficheru resultante (por defectu `_vce.mp4`). |
| `--overwrite` | Sobrescribir salidas anteriores. |
| `--skip-small` | Omitir ( ensin copiar) los ficheros que yá caben. |
| `--vcodec` | `libx264` (por defectu) o `libx265`. |
| `--preset` | Preset de FFmpeg: `ultrafast`, `faster`, `medium`, `slow`... |
| `--audio-kbps` | Audio máximu en kbps (por defectu 128). |
| `--max-width`, `--max-height` | Tope de resolución, calteniendo la proporción. |
| `--no-install` | Error si FFmpeg nun ta, ensin intentar instalalu. |
| `-v, --verbose` | Trazes de depuración. |

## Cómo funciona la compresión

1. Llee la duración, la resolución y si hai audio (`ffprobe`, o `ffmpeg -i` si nun hai `ffprobe`).
2. Calcula'l bitrate total: `(oxetivu_bytes × 8) / duración`, y reserva hasta un 12 % pal audio.
3. Executa la codificación **de dos pasaes** con H.264 (x264) y AAC, con `+faststart` pa reproducción en streaming.
4. Si'l resultáu sigue demasiao grande, baxa'l bitrate y, dende la segunda intentada, reduce tamién la resolución (4 intentadaes como máximu).
5. Si nun se conoz la duración, usa un mou alternativu con CRF creciente.
6. Si l'orixinal yá cabe, cópialu ensin recodificar (con `--skip-small` omítese direutamente).

> **Conseyu:** pa vidéos mui curtios (segundos), una llende mui pequeña pue ser imposible ensin estropiar la calidá. Prueba con `--max-width 960` o un preset más lentu (`--preset slow`).

## Instalación manual de FFmpeg

Si la instalación automática falla (por falta de permisos, por exemplu):

- **Windows:** `winget install --id Gyan.FFmpeg -e` o descarga un build de <https://www.gyan.dev/ffmpeg/builds/>.
- **Linux (Debian/Ubuntu):** `sudo apt install ffmpeg`
- **Linux (Fedora):** `sudo dnf install ffmpeg` (puede riquir RPM Fusion).
- **Linux (Arch):** `sudo pacman -S ffmpeg`
- **macOS:** `brew install ffmpeg`
- **Cualquiera:** `python -m pip install --user imageio-ffmpeg` y define `VCE_FFMPEG` cola ruta que imprime `imageio_ffmpeg.get_ffmpeg_exe()`.

Tamién puedes forzar un binariu concretu cola variable d'enteornu `VCE_FFMPEG`.

## Espeyu automáticu GitHub ↔ GitLab

- GitHub → GitLab: `.github/workflows/mirror-to-gitlab.yml` (GitHub Actions), per una **clave de despliegue SSH con permisu d'escritura** rexistrada nel proyeutu de GitLab.
- GitLab → GitHub: `.gitlab-ci.yml` (GitLab CI), per un token de GitHub.

Secretos/variables necesaries:

- GitHub: secretu de repositoriu `GITLAB_SSH_KEY` cola clave privada ed25519 (la pública rexístrase en GitLab con `can_push: true`). La variable `GITLAB_REPO` ye opcional y cambia la URL de destín.
- GitLab: variable CI/CD protexida y enmascarada `GH_TOKEN` (token de GitHub con permisu `repo`). `GITHUB_REPO` cambia la URL de destín.

> Prefierse una clave de despliegue frente a un token de GitLab porque nun caduca. Si usas un PAT, crea'l secretu `GITLAB_TOKEN` y afita'l workflow.

El bucle córtase sólu: cuando un llau yá ta al día, `git push` nun xenera eventu y la sincronización acaba.

## Release

El paquete ZIP de la release contién el script, los README, les guíes, los tests y la llicencia; nun inclúi `.git` nin configuraciones de CI. Puedes xeneralu con:

```bash
python scripts/build_release.py
```

## Llicencia

MIT — mira [LICENSE](LICENSE).
