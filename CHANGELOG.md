# Changelog

All notable changes to this project are documented here.

## [1.0.0] - 2026-11-27

### Added

- Cross-platform FFmpeg detection and automatic installation
  (`winget`/`choco`/`scoop`/static ZIP on Windows, native package managers on
  Linux, `brew` on macOS, `imageio-ffmpeg` as fallback).
- Multi-provider attachment limits (`gmail`, `outlook`, `yahoo`, `protonmail`,
  `icloud`, `custom` via `--max-mb`) with a 10 % safety margin.
- Two-pass H.264/AAC compression with iterative bitrate/resolution reduction.
- Batch input: files, directories and glob patterns.
- Documentation and didactic guides in Spanish, English and Asturian (bable).
- Bidirectional mirror: GitHub Actions → GitLab and GitLab CI → GitHub.
- Unit tests and a release ZIP builder.
