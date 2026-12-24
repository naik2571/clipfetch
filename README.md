# ClipFetch

A lightweight, multi-interface video (MP4) and audio (MP3) downloader built on **yt-dlp** and **ffmpeg**.

All three interfaces share the same core engine (`clipfetch/core.py`):
- **CLI** (`clipfetch/cli.py`)
- **Web App** (`clipfetch/web.py` + `clipfetch/static/index.html`)
- **Desktop GUI** (`clipfetch/gui.py`)

## Prerequisites
- Python 3.10+
- `ffmpeg` on your `PATH`
- Install Python dependencies:
  ```bash
  pip install -r requirements.txt
  ```

## Usage

### 1. CLI
```bash
# Inspect metadata & available qualities
python -m clipfetch.cli "https://..." --info

# Download best MP4
python -m clipfetch.cli "https://..."

# Download 1080p MP4 to a specific folder
python -m clipfetch.cli "https://..." --quality 1080p --out ./my_videos

# Extract MP3 audio (192 kbps default)
python -m clipfetch.cli "https://..." --mp3 --bitrate 320
```

### 2. Local Web App
```bash
python -m clipfetch.web
```
Then open `http://127.0.0.1:8000` in your browser.

### 3. Desktop GUI
```bash
python -m clipfetch.gui
```

## Note
Use ClipFetch responsibly and only download content you have permission to save.
