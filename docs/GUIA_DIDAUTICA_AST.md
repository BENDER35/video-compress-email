# Guía didáctica — Comprimir vidéos pa unvialos per corréu

Esta guía ta fecha pa daquien que nunca usó FFmpeg dende la llinia de comandos. Namás rique Python 3.8 o superior.

## Lleición 1: Entender el problema

Un vidéu de 10 segundos grabáu col móvil pue pesar 40 MB. Gmail almite adjuntos de hasta **25 MB** en cuentes personales. Pa unvialu hai que reduce-lo. Reducir un vidéu significa **baxar el so bitrate** (cantidá de datos per segundu) y, si fai falta, **baxar la resolución**.

`vce.py` fai esa cuenta automáticamente y dexa'l ficheru lo más grande posible ensin pasase de la llende.

## Lleición 2: Preparar l'enteornu

### Windows

1. Instala Python dende <https://www.python.org/downloads/> (marca **Add Python to PATH**).
2. Abre **PowerShell** o **Símbolu del sistema**.
3. Comprueba: `python --version` (o `py --version`).

### Linux

Python yá vien instaláu na mayoría de les distribuciones. Comprueba con `python3 --version`. Si nun ta:

- Debian/Ubuntu: `sudo apt install python3 python3-pip`
- Fedora: `sudo dnf install python3`
- Arch: `sudo pacman -S python`

## Lleición 3: Descargar el script

```bash
git clone https://github.com/BENDER35/video-compress-email.git
cd video-compress-email
```

Si nun tienes `git`, descarga'l ZIP de la release y descomprímilu.

## Lleición 4: Comprobar ya instalar FFmpeg

```bash
python vce.py check --install
```

- Si FFmpeg yá ta, verás la so ruta y versión.
- Si nun ta, el script probará'l xestor del to sistema. En Windows intenta `winget`, depués `choco`, depués `scoop` y a la fin una descarga estática. En Linux usa `apt`, `dnf`, `yum`, `pacman`, `zypper` o `apk` según la to distribución.
- como últimu recursu instala `imageio-ffmpeg` con `pip`, que trai un FFmpeg estáticu.

Si nun tienes permisos d'alministrador, instalación manual:

```bash
python -m pip install --user imageio-ffmpeg
python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
```

Copia la ruta que imprime y executa:

- Windows (PowerShell): `$env:VCE_FFMPEG = "PEGA_AQUI_LA_RUTA"`
- Linux/macOS: `export VCE_FFMPEG="/ruta/pegada/aqui"`

## Lleición 5: Escoyer el proveedor

```bash
python vce.py providers
```

Verás una tabla. Escribe la clave de la primer columna:

| Proveedor | Clave | Llende |
|---|---|---|
| Gmail | `gmail` | 25 MB |
| Outlook | `outlook` | 20 MB |
| Yahoo | `yahoo` | 25 MB |
| Proton Mail | `protonmail` | 25 MB |
| iCloud | `icloud` | 25 MB |

El script usa'l **90 % de la llende**. Ye dicir, con Gmail l'oxetivu son 22,5 MB. Ese marxe evita que l'adjuntu creza por mor de la codificación base64 del corréu.

Si'l to proveedor tien otra llende, usa `--max-mb`. Por exemplu, pa 8 MB:

```bash
python vce.py compress video.mp4 --max-mb 8
```

## Lleición 6: Comprimir el to primer vidéu

```bash
python vce.py compress MiVideo.mp4 --provider gmail
```

Verás daqué paecío a:

```text
Oxetivu: 22.50 MiB (gmail, con marxe del 10 %).
[1/1] MiVideo.mp4
INFO: FFmpeg atopáu: /usr/bin/ffmpeg
INFO: Sondeo de MiVideo.mp4: duración=42.3s, resolución=1920x1080, audio=sí (ffprobe)
INFO: Intentu 1/4: vídeo=4277 kbps, audio=128 kbps, escala=1.00
INFO: Resultáu: 22.31 MiB / oxetivu 22.50 MiB

[OK ] MiVideo.mp4: Comprimíu en 1 intentu(s).
       -> MiVideo_vce.mp4 (22.31 MiB)
```

Ahora abasca `MiVideo_vce.mp4` al corréu y adjúntalu.

## Lleición 7: Dellos vidéos al empar

```bash
python vce.py compress *.mp4 *.mov --provider gmail -o ./pa_unviar
```

Tamién puedes pasar una carpeta y van atopase tolos vidéos de forma recursiva:

```bash
python vce.py compress ./Videos --provider outlook -o ./pa_unviar
```

En Windows, los comodines `*.mp4` funcionen anque PowerShell nun los espanda: el script espándelos él.

## Lleición 8: Afitar calidá y tamañu

Si'l resultáu viése mal, tienes trés palanques:

1. **Preset más lentu**, mesma calidá a menor tamañu:
   ```bash
   python vce.py compress video.mp4 --provider gmail --preset slow
   ```
2. **Baxar la resolución** (la opción que más reduce):
   ```bash
   python vce.py compress video.mp4 --provider gmail --max-width 1280
   ```
3. **Baxar el audio** si ye una conferencia:
   ```bash
   python vce.py compress video.mp4 --provider gmail --audio-kbps 64
   ```

Si l'archivu orixinal yá cabe y nun quieres una copia extra:

```bash
python vce.py compress video.mp4 --provider gmail --skip-small
```

## Lleición 9: Comprobar que funciona (tests)

El repositorio inclúi una prueba que xenera un vidéu sintéticu y comprueba que'l resultáu nun supera l'oxetivu:

```bash
python -m unittest discover -s tests -v
```

## Solución de problemes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `ERROR: FFmpeg nun ta instaláu` | Nun se pudo instalar automáticamente. | Instálalu a mano y define `VCE_FFMPEG`. |
| `Nun se alcanzó la llende tres 4 intentos` | El vidéu ye mui curtiu o la resolución mui alta. | Añade `--max-width 960` o `--preset slow`. |
| `El ficheru de salida yá esiste` | Hai un `_vce.mp4` anterior. | Añade `--overwrite`. |
| El corréu sigue refulgando l'adjuntu | El proveedor baxó la so llende o hai dellos adjuntos. | Usa `--max-mb` con un valor menor. |
| `FFmpeg nun inclúi libx264` | Build mui recortáu. | Instala un build completu de gyan.dev o `imageio-ffmpeg`. |

## Resume de comandos

```bash
python vce.py providers                       # ver llendes
python vce.py check --install                 # comprobar/instalar FFmpeg
python vce.py compress video.mp4 --provider gmail
python vce.py compress *.mkv --provider outlook -o ./llistu
python vce.py compress video.mp4 --max-mb 10 --max-width 1280
python -m unittest discover -s tests -v       # verificar
```
