# Tutorial — Compress videos for e-mail attachments

This tutorial assumes you have never used FFmpeg from the command line. You only need Python 3.8+.

## Lesson 1: Understand the problem

A 10-second video recorded on a phone can weigh 40 MB. Gmail allows attachments up to **25 MB** for personal accounts. To send it you must reduce it. Reducing a video means lowering its **bitrate** (data per second) and, if needed, its **resolution**.

`vce.py` does the math for you and leaves the file as large as possible without exceeding the limit.

## Lesson 2: Prepare the environment

### Windows

1. Install Python from <https://www.python.org/downloads/> (tick **Add Python to PATH**).
2. Open **PowerShell** or **Command Prompt**.
3. Check it: `python --version` (or `py --version`).

### Linux

Python is preinstalled on most distributions. Check with `python3 --version`. If missing:

- Debian/Ubuntu: `sudo apt install python3 python3-pip`
- Fedora: `sudo dnf install python3`
- Arch: `sudo pacman -S python`

## Lesson 3: Download the script

```bash
git clone https://github.com/BENDER35/video-compress-email.git
cd video-compress-email
```

No `git`? Download the release ZIP and unzip it.

## Lesson 4: Check and install FFmpeg

```bash
python vce.py check --install
```

- If FFmpeg exists, you will see its path and version.
- If not, the script tries your system package manager. On Windows: `winget`, then `choco`, then `scoop`, then a static download. On Linux: `apt`, `dnf`, `yum`, `pacman`, `zypper` or `apk` depending on the distro.
- Last resort: `imageio-ffmpeg` via `pip`, which bundles a static FFmpeg.

Without admin rights, install manually:

```bash
python -m pip install --user imageio-ffmpeg
python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
```

Copy the printed path and set:

- Windows (PowerShell): `$env:VCE_FFMPEG = "PASTE_PATH_HERE"`
- Linux/macOS: `export VCE_FFMPEG="/pasted/path/here"`

## Lesson 5: Pick a provider

```bash
python vce.py providers
```

You will see a table. Use the key from the first column:

| Provider | Key | Limit |
|---|---|---|
| Gmail | `gmail` | 25 MB |
| Outlook | `outlook` | 20 MB |
| Yahoo | `yahoo` | 25 MB |
| Proton Mail | `protonmail` | 25 MB |
| iCloud | `icloud` | 25 MB |

The script targets **90 % of the limit**: with Gmail, 22.5 MB. The margin compensates for base64 growth in the e-mail attachment.

If your provider has a different limit, use `--max-mb`:

```bash
python vce.py compress video.mp4 --max-mb 8
```

## Lesson 6: Compress your first video

```bash
python vce.py compress MyVideo.mp4 --provider gmail
```

Expected output:

```text
Target: 22.50 MiB (gmail, with a 10% safety margin).
[1/1] MyVideo.mp4
INFO: FFmpeg found: /usr/bin/ffmpeg
INFO: Probing MyVideo.mp4: duration=42.3s, resolution=1920x1080, audio=yes (ffprobe)
INFO: Attempt 1/4: video=4277 kbps, audio=128 kbps, scale=1.00
INFO: Result: 22.31 MiB / target 22.50 MiB

[OK ] MyVideo.mp4: Compressed in 1 attempt(s).
       -> MyVideo_vce.mp4 (22.31 MiB)
```

Drag `MyVideo_vce.mp4` into your e-mail and send it.

## Lesson 7: Several videos at once

```bash
python vce.py compress *.mp4 *.mov --provider gmail -o ./ready_to_send
```

You can also pass a folder; all videos inside are found recursively:

```bash
python vce.py compress ./Videos --provider outlook -o ./ready_to_send
```

On Windows, wildcards like `*.mp4` work even if PowerShell does not expand them: the script expands them itself.

## Lesson 8: Tune quality and size

Three levers if the result looks bad:

1. **Slower preset**, same quality at a smaller size:
   ```bash
   python vce.py compress video.mp4 --provider gmail --preset slow
   ```
2. **Lower resolution** (the most effective option):
   ```bash
   python vce.py compress video.mp4 --provider gmail --max-width 1280
   ```
3. **Lower audio** for a conference recording:
   ```bash
   python vce.py compress video.mp4 --provider gmail --audio-kbps 64
   ```

If the original already fits and you do not want an extra copy:

```bash
python vce.py compress video.mp4 --provider gmail --skip-small
```

## Lesson 9: Verify it works (tests)

The repo includes a test that generates a synthetic video and checks that the output stays under the target:

```bash
python -m unittest discover -s tests -v
```

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `ERROR: FFmpeg is not installed` | Automatic install failed. | Install it manually and set `VCE_FFMPEG`. |
| `Could not reach the limit after 4 attempts` | Very short video or very high resolution. | Add `--max-width 960` or `--preset slow`. |
| `Output file already exists` | An earlier `_vce.mp4` is there. | Add `--overwrite`. |
| The e-mail still rejects the attachment | Provider lowered its limit or multiple attachments. | Use a smaller `--max-mb`. |
| `FFmpeg does not include libx264` | Very stripped-down build. | Install a full gyan.dev build or `imageio-ffmpeg`. |

## Command cheat sheet

```bash
python vce.py providers                       # list limits
python vce.py check --install                 # check/install FFmpeg
python vce.py compress video.mp4 --provider gmail
python vce.py compress *.mkv --provider outlook -o ./ready
python vce.py compress video.mp4 --max-mb 10 --max-width 1280
python -m unittest discover -s tests -v       # verify
```
