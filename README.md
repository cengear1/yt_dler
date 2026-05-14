# yt_dler

Simple GUI downloader for YouTube using `yt-dlp` and `ffmpeg`.

## Run

1. Put `yt-dlp.exe` and `ffmpeg.exe` in the project root.
2. Run:

```bat
run_gui.bat
```

or

```powershell
python yt_dlp_gui.py
```

## Download arguments

The GUI uses:

```text
-f bv[ext=mp4]+ba[ext=m4a] --embed-metadata --merge-output-format mp4
```
