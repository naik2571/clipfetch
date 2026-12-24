from __future__ import annotations

import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .core import DEFAULT_OUTPUT_DIR, download_media, fetch_info

app = FastAPI(title="ClipFetch", version="1.0.0")

STATIC_DIR = Path(__file__).parent / "static"
JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()


class InfoRequest(BaseModel):
    url: str


class DownloadRequest(BaseModel):
    url: str
    mode: str = "video"
    quality: str = "best"
    mp3_bitrate: str = "192"
    output_dir: str | None = None
    playlist: bool = False


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/info")
def api_info(req: InfoRequest) -> dict[str, Any]:
    url = req.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required.")
    try:
        return fetch_info(url)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/download")
def api_download(req: DownloadRequest) -> dict[str, Any]:
    url = req.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required.")

    job_id = uuid.uuid4().hex[:10]
    job = {
        "id": job_id,
        "url": url,
        "mode": req.mode,
        "quality": req.quality,
        "status": "queued",
        "percent": 0.0,
        "speed": "",
        "eta": "",
        "title": "",
        "path": "",
        "error": "",
    }
    with JOBS_LOCK:
        JOBS[job_id] = job

    def _run() -> None:
        def _cb(ev: dict[str, Any]) -> None:
            with JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id].update(ev)

        try:
            with JOBS_LOCK:
                JOBS[job_id]["status"] = "starting"
            result = download_media(
                url=url,
                output_dir=req.output_dir or DEFAULT_OUTPUT_DIR,
                mode=req.mode,
                quality=req.quality,
                mp3_bitrate=req.mp3_bitrate,
                no_playlist=not req.playlist,
                progress_cb=_cb,
            )
            with JOBS_LOCK:
                JOBS[job_id].update({"status": "done", "percent": 100.0, **result})
        except Exception as exc:
            with JOBS_LOCK:
                JOBS[job_id].update({"status": "error", "error": str(exc)})

    threading.Thread(target=_run, daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def api_job(job_id: str) -> dict[str, Any]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@app.get("/api/jobs")
def api_jobs() -> list[dict[str, Any]]:
    with JOBS_LOCK:
        return list(JOBS.values())


def main() -> None:
    import uvicorn

    uvicorn.run("clipfetch.web:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
