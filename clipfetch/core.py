from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Callable, Optional

import yt_dlp

ProgressCallback = Callable[[dict[str, Any]], None]

DEFAULT_OUTPUT_DIR = Path.cwd() / "downloads"


def _clean_ansi(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", text or "")


def fetch_info(url: str) -> dict[str, Any]:
    """Fetch metadata for a URL (video or playlist) without downloading it."""
    is_playlist_hint = "list=" in url or "/playlist" in url
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": not is_playlist_hint,
    }
    if is_playlist_hint:
        opts["extract_flat"] = "in_playlist"

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)

    if info.get("_type") == "playlist":
        entries = [e for e in (info.get("entries") or []) if e]
        first_thumb = info.get("thumbnail")
        if not first_thumb and entries:
            thumbs = entries[0].get("thumbnails") or []
            if thumbs:
                first_thumb = thumbs[-1].get("url")
        return {
            "title": info.get("title") or "Untitled Playlist",
            "uploader": info.get("uploader") or info.get("channel") or "Unknown",
            "duration": None,
            "thumbnail": first_thumb,
            "extractor": info.get("extractor_key") or info.get("extractor") or "Web",
            "webpage_url": info.get("webpage_url") or url,
            "qualities": ["best", "1080p", "720p", "480p", "360p"],
            "is_playlist": True,
            "playlist_count": len(entries),
        }

    heights: set[int] = set()
    for fmt in info.get("formats") or []:
        h = fmt.get("height")
        if isinstance(h, int) and h > 0 and fmt.get("vcodec") != "none":
            heights.add(h)

    qualities = ["best"] + [f"{h}p" for h in sorted(heights, reverse=True)]
    duration = info.get("duration")

    return {
        "title": info.get("title") or "Untitled",
        "uploader": info.get("uploader") or info.get("channel") or "Unknown",
        "duration": duration,
        "thumbnail": info.get("thumbnail"),
        "extractor": info.get("extractor_key") or info.get("extractor") or "Web",
        "webpage_url": info.get("webpage_url") or url,
        "qualities": qualities,
        "is_playlist": False,
        "playlist_count": 1,
    }


def _build_format_selector(quality: str) -> str:
    q = (quality or "best").strip().lower().rstrip("p")
    if q in ("best", "max", ""):
        return "bestvideo+bestaudio/best"
    if q.isdigit():
        h = int(q)
        return f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"
    return "bestvideo+bestaudio/best"


def download_media(
    url: str,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    mode: str = "video",
    quality: str = "best",
    mp3_bitrate: str = "192",
    no_playlist: bool = True,
    progress_cb: Optional[ProgressCallback] = None,
) -> dict[str, Any]:
    """Download video (merged via ffmpeg) or extract MP3 audio using yt-dlp."""
    out_path = Path(output_dir).expanduser().resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    last_file: dict[str, Optional[str]] = {"path": None}

    def _hook(d: dict[str, Any]) -> None:
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            percent = (downloaded / total * 100.0) if total > 0 else 0.0
            if progress_cb:
                progress_cb(
                    {
                        "status": "downloading",
                        "percent": round(percent, 1),
                        "speed": _clean_ansi(str(d.get("_speed_str") or "")).strip(),
                        "eta": _clean_ansi(str(d.get("_eta_str") or "")).strip(),
                        "filename": d.get("filename"),
                    }
                )
        elif status == "finished":
            last_file["path"] = d.get("filename")
            if progress_cb:
                progress_cb(
                    {
                        "status": "processing",
                        "percent": 100.0,
                        "speed": "",
                        "eta": "",
                        "filename": d.get("filename"),
                    }
                )

    if no_playlist:
        outtmpl = str(out_path / "%(title).120B [%(id)s].%(ext)s")
    else:
        outtmpl = str(
            out_path
            / "%(playlist_title,title).80B"
            / "%(playlist_index,1)02d - %(title).120B [%(id)s].%(ext)s"
        )

    opts: dict[str, Any] = {
        "outtmpl": outtmpl,
        "noplaylist": no_playlist,
        "ignoreerrors": not no_playlist,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [_hook],
    }

    if mode.lower() == "mp3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(mp3_bitrate),
            }
        ]
    else:
        opts["format"] = _build_format_selector(quality)
        opts["merge_output_format"] = "mp4"

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if not no_playlist and info.get("_type") == "playlist":
            entries = [e for e in (info.get("entries") or []) if e]
            playlist_title = info.get("title") or "Playlist"
            final_path = str(out_path / playlist_title)
            title = f"{playlist_title} ({len(entries)} items)"
        else:
            prepared = ydl.prepare_filename(info)
            final_path = prepared
            if mode.lower() == "mp3":
                final_path = os.path.splitext(prepared)[0] + ".mp3"
            elif not os.path.exists(final_path):
                mp4_candidate = os.path.splitext(prepared)[0] + ".mp4"
                if os.path.exists(mp4_candidate):
                    final_path = mp4_candidate
                elif last_file["path"] and os.path.exists(last_file["path"]):
                    final_path = last_file["path"]
            title = info.get("title") or "Untitled"

    result = {
        "title": title,
        "path": final_path,
        "mode": mode.lower(),
        "output_dir": str(out_path),
    }

    if progress_cb:
        progress_cb({"status": "done", "percent": 100.0, **result})

    return result
