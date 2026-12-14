# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Size-capped uploads (WO-08, audit M7).

The import routes used to call ``await file.read()`` and only then compare
the length to 200 MB, so one request could pull an arbitrary body into RAM;
the character import had no cap at all. ``read_upload_capped`` refuses on
Content-Length up front, then streams the upload in chunks to a temp file
under ``$PFGOD_DATA_DIR/tmp`` and stops reading at ``max_bytes + 1``.
The caller owns the returned file and must unlink it.
"""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path
from typing import Protocol

from fastapi import HTTPException

from app.config import get_settings

CHUNK_BYTES = 1024 * 1024
# A multipart request's Content-Length also counts the form framing around
# the file, so the early check allows this much on top of max_bytes.
FORM_OVERHEAD_BYTES = 64 * 1024


class _Readable(Protocol):
    async def read(self, size: int = -1) -> bytes: ...


def upload_tmp_dir() -> Path:
    path = get_settings().data_dir / "tmp"
    path.mkdir(parents=True, exist_ok=True)
    return path


def request_content_length(request) -> int | None:
    """The request's declared Content-Length, or None when absent/garbled."""
    if request is None:
        return None
    raw = request.headers.get("content-length")
    try:
        return int(raw) if raw is not None else None
    except ValueError:
        return None


def _too_large() -> HTTPException:
    return HTTPException(status_code=413, detail="upload too large")


async def read_upload_capped(
    file: _Readable,
    max_bytes: int,
    *,
    content_length: int | None = None,
    chunk: int = CHUNK_BYTES,
    suffix: str = ".db",
) -> Path:
    """Stream ``file`` to a temp file; 413 past ``max_bytes``, 400 if empty."""
    if content_length is not None and content_length > max_bytes + FORM_OVERHEAD_BYTES:
        raise _too_large()
    fd, name = tempfile.mkstemp(suffix=suffix, dir=upload_tmp_dir())
    path = Path(name)
    total = 0
    try:
        with os.fdopen(fd, "wb") as out:
            while True:
                want = min(chunk, max_bytes + 1 - total)
                data = await file.read(want)
                if not data:
                    break
                total += len(data)
                if total > max_bytes:
                    raise _too_large()
                await asyncio.to_thread(out.write, data)
        if total == 0:
            raise HTTPException(status_code=400, detail="empty upload")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path
