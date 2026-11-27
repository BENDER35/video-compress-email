# Guía didáctica — Comprimir vídeos para enviarlos por correo

Esta guía está pensada para alguien que nunca ha usado FFmpeg desde la línea de comandos. Solo necesitas Python 3.8 o superior.

## Lección 1: Entender el problema

Un vídeo de 10 segundos grabado con el móvil puede pesar 40 MB. Gmail admite adjuntos de hasta **25 MB** en cuentas personales. Para enviarlo hay que reducirlo. Reducir un vídeo significa **bajar su bitrate** (cantidad de datos por segundo) y, si hace falta, **bajar su resolución**.

`vce.py` hace esa cuenta automáticamente y deja el archivo lo más grande posible sin superar el límite.

## Lección 2: Preparar el entorno

### Windows

1. Instala Python desde <https://www.python.org/downloads/> (marca **Add Python to PATH**).
2. Abre **PowerShell** o **Símbolo del sistema**.
3. Comprueba: `python --version` (o `py --version`).

### Linux

Python ya viene instalado en la mayoría de distribuciones. Comprueba con `python3 --version`. Si no está:

- Debian/Ubuntu: `sudo apt install python3 python3-pip`
- Fedora: `sudo dnf install python3`
- Arch: `sudo pacman -S python`

## Lección 3: Descargar el script

```bash
git clone https://github.com/BENDER35/video-compress-email.git
cd video-compress-email
```

Si no tienes `git`, puedes descargar el ZIP de la release y descomprimirlo.

## Lección 4: Comprobar e instalar FFmpeg

```bash
python vce.py check --install
```

- Si FFmpeg ya está, verás su ruta y versión.
- Si no está, el script probará el gestor de tu sistema. En Windows intentará `winget`, después `choco`, después `scoop` y finalmente una descarga estática. En Linux usará `apt`, `dnf`, `yum`, `pacman`, `zypper` o `apk` según tu distribución.
- Como último recurso instala `imageio-ffmpeg` con `pip`, que trae un FFmpeg estático.

Si no tienes permisos de administrador, instalación manual:

```bash
python -m pip install --user imageio-ffmpeg
python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
```

Copia la ruta que imprime y ejecuta:

- Windows (PowerShell): `$env:VCE_FFMPEG = "PEGAR_RUTA_AQUI"`
- Linux/macOS: `export VCE_FFMPEG="/ruta/pegada/aqui"`

## Lección 5: Elegir el proveedor

```bash
python vce.py providers
```

Verás una tabla. Escribe la clave de la primera columna:

| Proveedor | Clave | Límite |
|---|---|---|
| Gmail | `gmail` | 25 MB |
| Outlook | `outlook` | 20 MB |
| Yahoo | `yahoo` | 25 MB |
| Proton Mail | `protonmail` | 25 MB |
| iCloud | `icloud` | 25 MB |

El script usa el **90 % del límite**. Es decir, con Gmail el objetivo son 22,5 MB. Ese margen evita que el adjunto crezca por la codificación base64 del correo.

Si tu proveedor tiene otro límite, usa `--max-mb`. Por ejemplo, para 8 MB:

```bash
python vce.py compress video.mp4 --max-mb 8
```

## Lección 6: Comprimir tu primer vídeo

```bash
python vce.py compress MiVideo.mp4 --provider gmail
```

Verás algo parecido a:

```text
Objetivo: 22.50 MiB (gmail, con margen del 10 %).
[1/1] MiVideo.mp4
INFO: FFmpeg encontrado: /usr/bin/ffmpeg
INFO: Sondeo de MiVideo.mp4: duración=42.3s, resolución=1920x1080, audio=sí (ffprobe)
INFO: Intento 1/4: vídeo=4277 kbps, audio=128 kbps, escala=1.00
INFO: Resultado: 22.31 MiB / objetivo 22.50 MiB

[OK ] MiVideo.mp4: Comprimido en 1 intento(s).
       -> MiVideo_vce.mp4 (22.31 MiB)
```

Ahora arrastra `MiVideo_vce.mp4` al correo y adjúntalo.

## Lección 7: Varios vídeos a la vez

```bash
python vce.py compress *.mp4 *.mov --provider gmail -o ./para_enviar
```

También puedes pasar una carpeta y se buscarán recursively todos los vídeos:

```bash
python vce.py compress ./Videos --provider outlook -o ./para_enviar
```

En Windows, los comodines `*.mp4` funcionan aunque PowerShell no los expanda: el script los expande por su cuenta.

## Lección 8: Ajustar calidad y tamaño

Si el resultado se ve mal, tienes tres palancas:

1. **Preset más lento**, misma calidad a menor tamaño:
   ```bash
   python vce.py compress video.mp4 --provider gmail --preset slow
   ```
2. **Bajar la resolución** (la opción que más reduce):
   ```bash
   python vce.py compress video.mp4 --provider gmail --max-width 1280
   ```
3. **Bajar el audio** si es una conferencia:
   ```bash
   python vce.py compress video.mp4 --provider gmail --audio-kbps 64
   ```

Si el archivo original ya cabe y no quieres una copia extra:

```bash
python vce.py compress video.mp4 --provider gmail --skip-small
```

## Lección 9: Comprobar que funciona (tests)

El repositorio incluye una prueba que genera un vídeo sintético y verifica que el resultado no supera el objetivo:

```bash
python -m unittest discover -s tests -v
```

## Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `ERROR: FFmpeg no está instalado` | No se pudo instalar automáticamente. | Instálalo a mano y define `VCE_FFMPEG`. |
| `No se alcanzó el límite tras 4 intentos` | El vídeo es muy corto o la resolución muy alta. | Añade `--max-width 960` o `--preset slow`. |
| `El archivo de salida ya existe` | Hay un `_vce.mp4` anterior. | Añade `--overwrite`. |
| El correo sigue rechazando el adjunto | El proveedor bajó su límite o hay varios adjuntos. | Usa `--max-mb` con un valor menor. |
| `FFmpeg no incluye libx264` | Build muy recortado. | Instala un build completo de gyan.dev o `imageio-ffmpeg`. |

## Resumen de comandos

```bash
python vce.py providers                       # ver límites
python vce.py check --install                 # comprobar/instalar FFmpeg
python vce.py compress video.mp4 --provider gmail
python vce.py compress *.mkv --provider outlook -o ./listo
python vce.py compress video.mp4 --max-mb 10 --max-width 1280
python -m unittest discover -s tests -v       # verificar
```
