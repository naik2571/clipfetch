from __future__ import annotations

import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from .core import DEFAULT_OUTPUT_DIR, download_media, fetch_info

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class ClipFetchApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("ClipFetch")
        self.geometry("640x430")
        self.minsize(560, 400)

        self.output_dir = str(DEFAULT_OUTPUT_DIR)

        header = ctk.CTkLabel(
            self, text="ClipFetch", font=ctk.CTkFont(size=24, weight="bold")
        )
        header.pack(pady=(18, 2))
        sub = ctk.CTkLabel(
            self,
            text="Video (MP4) & Audio (MP3) downloader powered by yt-dlp + ffmpeg",
            text_color="gray70",
        )
        sub.pack(pady=(0, 14))

        url_frame = ctk.CTkFrame(self, fg_color="transparent")
        url_frame.pack(fill="x", padx=24, pady=6)
        self.url_entry = ctk.CTkEntry(
            url_frame, placeholder_text="Paste YouTube, Instagram, or any supported URL..."
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.info_btn = ctk.CTkButton(
            url_frame, text="Fetch Info", width=100, command=self._on_fetch_info
        )
        self.info_btn.pack(side="right")

        opts_frame = ctk.CTkFrame(self)
        opts_frame.pack(fill="x", padx=24, pady=12)

        self.mode_var = ctk.StringVar(value="video")
        self.mode_menu = ctk.CTkSegmentedButton(
            opts_frame,
            values=["video", "mp3"],
            variable=self.mode_var,
            command=self._on_mode_change,
        )
        self.mode_menu.pack(side="left", padx=12, pady=12)

        self.quality_var = ctk.StringVar(value="best")
        self.quality_menu = ctk.CTkOptionMenu(
            opts_frame,
            values=["best", "1080p", "720p", "480p"],
            variable=self.quality_var,
            width=110,
        )
        self.quality_menu.pack(side="left", padx=8, pady=12)

        self.bitrate_var = ctk.StringVar(value="192")
        self.bitrate_menu = ctk.CTkOptionMenu(
            opts_frame,
            values=["320", "256", "192", "128"],
            variable=self.bitrate_var,
            width=95,
        )

        self.playlist_var = ctk.BooleanVar(value=False)
        self.playlist_check = ctk.CTkCheckBox(
            opts_frame,
            text="Playlist",
            variable=self.playlist_var,
            width=80,
        )
        self.playlist_check.pack(side="left", padx=8, pady=12)

        self.folder_btn = ctk.CTkButton(
            opts_frame,
            text="Choose Folder",
            width=120,
            fg_color="gray28",
            command=self._pick_folder,
        )
        self.folder_btn.pack(side="right", padx=12, pady=12)

        self.folder_label = ctk.CTkLabel(
            self, text=f"Output: {self.output_dir}", text_color="gray70", anchor="w"
        )
        self.folder_label.pack(fill="x", padx=28, pady=(0, 8))

        self.dl_btn = ctk.CTkButton(
            self, text="Download", height=38, command=self._on_download
        )
        self.dl_btn.pack(fill="x", padx=24, pady=6)

        self.progress = ctk.CTkProgressBar(self)
        self.progress.pack(fill="x", padx=24, pady=(12, 6))
        self.progress.set(0)

        self.status_label = ctk.CTkLabel(
            self, text="Ready", text_color="gray80", wraplength=580, justify="left"
        )
        self.status_label.pack(fill="x", padx=24, pady=(4, 12))

    def _on_mode_change(self, mode: str) -> None:
        if mode == "mp3":
            self.quality_menu.pack_forget()
            self.bitrate_menu.pack(side="left", padx=8, pady=12)
        else:
            self.bitrate_menu.pack_forget()
            self.quality_menu.pack(side="left", padx=8, pady=12)

    def _pick_folder(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.output_dir)
        if chosen:
            self.output_dir = chosen
            self.folder_label.configure(text=f"Output: {self.output_dir}")

    def _set_status(self, text: str) -> None:
        self.after(0, lambda: self.status_label.configure(text=text))

    def _on_fetch_info(self) -> None:
        url = self.url_entry.get().strip()
        if not url:
            return
        self.info_btn.configure(state="disabled")
        self._set_status("Fetching metadata...")

        def _work() -> None:
            try:
                info = fetch_info(url)
                quals = info.get("qualities") or ["best"]
                self.after(0, lambda: self.quality_menu.configure(values=quals))
                self.after(0, lambda: self.quality_var.set(quals[0]))
                if info.get("is_playlist"):
                    self.after(0, lambda: self.playlist_var.set(True))
                    self._set_status(
                        f"{info['title']} ({info.get('playlist_count', 0)} videos)  •  {info['uploader']}"
                    )
                else:
                    self._set_status(f"{info['title']}  •  {info['uploader']} ({info['extractor']})")
            except Exception as exc:
                self._set_status(f"Error: {exc}")
            finally:
                self.after(0, lambda: self.info_btn.configure(state="normal"))

        threading.Thread(target=_work, daemon=True).start()

    def _on_download(self) -> None:
        url = self.url_entry.get().strip()
        if not url:
            return
        self.dl_btn.configure(state="disabled")
        self.progress.set(0)
        self._set_status("Starting download...")

        def _work() -> None:
            def _cb(ev: dict) -> None:
                status = ev.get("status")
                if status == "downloading":
                    pct = float(ev.get("percent") or 0.0) / 100.0
                    self.after(0, lambda p=pct: self.progress.set(p))
                    self._set_status(
                        f"Downloading {ev.get('percent', 0)}%  {ev.get('speed', '')}  ETA {ev.get('eta', '')}"
                    )
                elif status == "processing":
                    self.after(0, lambda: self.progress.set(1.0))
                    self._set_status("Processing with ffmpeg...")

            try:
                result = download_media(
                    url=url,
                    output_dir=Path(self.output_dir),
                    mode=self.mode_var.get(),
                    quality=self.quality_var.get(),
                    mp3_bitrate=self.bitrate_var.get(),
                    no_playlist=not self.playlist_var.get(),
                    progress_cb=_cb,
                )
                self.after(0, lambda: self.progress.set(1.0))
                self._set_status(f"Saved: {result['path']}")
            except Exception as exc:
                self._set_status(f"Error: {exc}")
            finally:
                self.after(0, lambda: self.dl_btn.configure(state="normal"))

        threading.Thread(target=_work, daemon=True).start()


def main() -> None:
    app = ClipFetchApp()
    app.mainloop()


if __name__ == "__main__":
    main()
