# vce.py — Compress videos to send them by e-mail

[Español](README.md) · [Asturianu / Bable](README.ast.md) · [Tutorial (EN)](docs/TUTORIAL_EN.md) · [Guía didáctica (ES)](docs/GUIA_DIDACTICA_ES.md) · [Guía didáctica (AST)](docs/GUIA_DIDAUTICA_AST.md)

`vce.py` is a Python 3 script (no mandatory third-party dependencies) that:

1. **Detects the operating system** (Windows, Linux and macOS too) and checks whether `ffmpeg` is available.
2. **Installs FFmpeg automatically** when missing: `winget`/`choco`/`scoop` or a static ZIP on Windows; `apt`/`dnf`/`yum`/`pacman`/`zypper`/`apk` on Linux; `brew` on macOS; and `imageio-ffmpeg` through `pip` as a last resort.
3. **Compresses videos** using **two-pass** encoding to get as close as possible to the e-mail provider's limit without exceeding it.

> A **10 % safety margin** is applied to account for MIME headers and base64 encoding of the attachment.

## Built-in providers

| Key | Provider | Nominal limit | Actual target |
|---|---|---:|---:|
| `gmail` | Gmail (personal accounts) | 25 MB | 22.5 MB |
| `outlook` | Outlook.com / Hotmail / Live | 20 MB | 18 MB |
| `yahoo` | Yahoo Mail | 25 MB | 22.5 MB |
| `protonmail` | Proton Mail (free plan) | 25 MB | 22.5 MB |
| `icloud` | iCloud Mail | 25 MB | 22.5 MB |
| `custom` | Anything (via `--max-mb N`) | N MB | N × 0.9 MB |

These are typical free-account values and **may change by plan or date**. Always check the provider's official documentation and use `--max-mb` if yours differs. Confirmed reference: [Gmail, 25 MB](https://support.google.com/mail/answer/6584).

## Quick start

Nothing to install if you already have Python 3.8+:

```bash
git clone https://github.com/BENDER35/video-compress-email.git
cd video-compress-email
python vce.py check --install
```

On Windows, if Python is not on PATH, use `py vce.py ...`.

## Usage

```bash
# List providers and limits
python vce.py providers

# Check FFmpeg (install it if missing)
python vce.py check --install

# Compress a video for Gmail
python vce.py compress holidays.mp4 --provider gmail

# Several files, a whole folder or globs, for Outlook
python vce.py compress *.mkv --provider outlook -o ./ready

# Custom 10 MB limit and 1280 px width cap
python vce.py compress talk.mp4 --max-mb 10 --max-width 1280

# Do not re-encode files that already fit
python vce.py compress small.mp4 --provider gmail --skip-small
```

Default output: `<same directory>/<name>_vce.mp4`. Use `--overwrite` to replace existing files.

### Main options

| Option | Description |
|---|---|
| `--provider` | Provider from the table (`gmail` by default). |
| `--max-mb N` | Custom limit; mutually exclusive with `--provider`. |
| `-o, --output-dir` | Output directory. |
| `--suffix` | Resulting filename (default `_vce.mp4`). |
| `--overwrite` | Overwrite previous outputs. |
| `--skip-small` | Skip (without copying) files that already fit. |
| `--vcodec` | `libx264` (default) or `libx265`. |
| `--preset` | FFmpeg preset: `ultrafast`, `faster`, `medium`, `slow`... |
| `--audio-kbps` | Maximum audio bitrate in kbps (default 128). |
| `--max-width`, `--max-height` | Resolution cap, preserving aspect ratio. |
| `--no-install` | Fail if FFmpeg is missing instead of installing it. |
| `-v, --verbose` | Debug traces. |

## How compression works

1. Reads duration, resolution and audio presence (`ffprobe`, or `ffmpeg -i` as fallback).
2. Computes total bitrate: `(target_bytes × 8) / duration`, reserving up to 12 % for audio.
3. Runs **two-pass** H.264 (x264) + AAC encoding, with `+faststart` for streaming playback.
4. If the result is still too large, it lowers the bitrate and, from the second attempt, also reduces resolution (4 attempts max).
5. If duration is unknown, it falls back to increasing CRF values.
6. If the original already fits, it is copied without re-encoding (`--skip-small` skips it entirely).

> **Tip:** for very short clips (a few seconds), a tiny limit may be impossible without destroying quality. Try `--max-width 960` or a slower preset (`--preset slow`).

## Manual FFmpeg installation

If automatic installation fails (e.g. missing permissions):

- **Windows:** `winget install --id Gyan.FFmpeg -e` or grab a build from <https://www.gyan.dev/ffmpeg/builds/>.
- **Linux (Debian/Ubuntu):** `sudo apt install ffmpeg`
- **Linux (Fedora):** `sudo dnf install ffmpeg` (may require RPM Fusion).
- **Linux (Arch):** `sudo pacman -S ffmpeg`
- **macOS:** `brew install ffmpeg`
- **Any OS:** `python -m pip install --user imageio-ffmpeg`, then set `VCE_FFMPEG` to the path printed by `imageio_ffmpeg.get_ffmpeg_exe()`.

You can also force a specific binary with the `VCE_FFMPEG` environment variable.

## Automatic GitHub ↔ GitLab mirror

- GitHub → GitLab: `.github/workflows/mirror-to-gitlab.yml` (GitHub Actions), using a **write-enabled SSH deploy key** registered in the GitLab project.
- GitLab → GitHub: `.gitlab-ci.yml` (GitLab CI), using a GitHub token.

Required secrets/variables:

- GitHub: repository secret `GITLAB_SSH_KEY` holding the ed25519 private key (the public key is registered in GitLab with `can_push: true`). Optional `GITLAB_REPO` variable overrides the destination URL.
- GitLab: protected and masked CI/CD variable `GH_TOKEN` (GitHub token with `repo` permission). `GITHUB_REPO` overrides the destination URL.

> A deploy key is preferred over a GitLab token because it never expires. If you prefer a PAT, create the `GITLAB_TOKEN` secret and adapt the workflow.

The loop stops by itself: once a side is up to date, `git push` produces no event and syncing ends.

## Release

The release ZIP contains the script, READMEs, guides, tests and license; it excludes `.git` and CI configs. Build it with:

```bash
python scripts/build_release.py
```

## License

MIT — see [LICENSE](LICENSE).
