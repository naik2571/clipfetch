from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import DEFAULT_OUTPUT_DIR, download_media, fetch_info


def _fmt_duration(seconds: int | float | None) -> str:
    if not seconds:
        return "Unknown"
    s = int(seconds)
    m, sec = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


GUIDE = """ClipFetch — Video (MP4) & Audio (MP3) downloader (yt-dlp + ffmpeg)

Usage:
  clipfetch <url> [options]        Download a video or extract MP3 audio
  clipfetch --web                  Launch the local web app (http://127.0.0.1:8000)
  clipfetch --gui                  Launch the desktop GUI

Options:
  --info                           Show metadata & available qualities only
  --mp3                            Extract audio as MP3
  --quality <res>                  Max video quality: best, 1080p, 720p, 480p (default: best)
  --bitrate <kbps>                 MP3 bitrate: 128, 192, 256, 320 (default: 192)
  --out <dir>                      Output folder (default: ./downloads)
  --playlist                       Allow downloading full playlists
  -h, --help                       Show full argparse help

Examples:
  clipfetch "https://youtu.be/VIDEO_ID" --info
  clipfetch "https://youtu.be/VIDEO_ID"
  clipfetch "https://youtu.be/VIDEO_ID" --quality 1080p --out D:\\Videos
  clipfetch "https://youtu.be/VIDEO_ID" --mp3 --bitrate 320
  clipfetch "https://youtube.com/playlist?list=PLAYLIST_ID" --playlist --quality 720p
  clipfetch --web
  clipfetch --gui
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="clipfetch",
        description="Download video (MP4) or audio (MP3) from YouTube, Instagram, and other sites using yt-dlp and ffmpeg.",
    )
    parser.add_argument("url", nargs="?", help="Video or audio URL")
    parser.add_argument("--web", action="store_true", help="Launch the local web app")
    parser.add_argument("--gui", action="store_true", help="Launch the desktop GUI")
    parser.add_argument("--mp3", action="store_true", help="Extract audio as MP3")
    parser.add_argument(
        "--quality",
        default="best",
        help="Max video quality (e.g. best, 1080p, 720p, 480p). Ignored with --mp3.",
    )
    parser.add_argument(
        "--bitrate",
        default="192",
        choices=["128", "192", "256", "320"],
        help="MP3 bitrate in kbps (default: 192).",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUTPUT_DIR),
        help="Output directory (default: ./downloads).",
    )
    parser.add_argument(
        "--info",
        action="store_true",
        help="Only show metadata and available qualities without downloading.",
    )
    parser.add_argument(
        "--playlist",
        action="store_true",
        help="Allow downloading full playlists if URL is a playlist.",
    )
    args = parser.parse_args(argv)

    if args.web:
        from .web import main as web_main

        web_main()
        return 0

    if args.gui:
        from .gui import main as gui_main

        gui_main()
        return 0

    if not args.url:
        print(GUIDE)
        return 0

    try:
        if args.info:
            info = fetch_info(args.url)
            print(f"Title    : {info['title']}")
            print(f"Uploader : {info['uploader']}")
            print(f"Site     : {info['extractor']}")
            print(f"Duration : {_fmt_duration(info['duration'])}")
            print(f"Qualities: {', '.join(info['qualities'])}")
            return 0

        def on_progress(ev: dict) -> None:
            status = ev.get("status")
            if status == "downloading":
                pct = ev.get("percent", 0.0)
                speed = ev.get("speed", "")
                eta = ev.get("eta", "")
                print(
                    f"\rDownloading... {pct:5.1f}%  {speed:<12} ETA {eta:<8}",
                    end="",
                    flush=True,
                )
            elif status == "processing":
                print("\nProcessing with ffmpeg...", flush=True)

        mode = "mp3" if args.mp3 else "video"
        result = download_media(
            url=args.url,
            output_dir=Path(args.out),
            mode=mode,
            quality=args.quality,
            mp3_bitrate=args.bitrate,
            no_playlist=not args.playlist,
            progress_cb=on_progress,
        )
        print(f"Saved: {result['path']}")
        return 0
    except Exception as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
