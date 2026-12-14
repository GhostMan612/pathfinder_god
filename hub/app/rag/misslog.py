# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Miss log — queries nobody could answer, queued for chunked backfill.

When /rules/fetch can't find or scrape a term (or the Spoke was offline),
the miss lands here as one JSON line in data/misses.jsonl. Bulk runs read
this file to prioritize what the fleet scrapes next, so every miss makes
the database permanently more complete.
"""
from __future__ import annotations

import json
import logging
import os
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)


class MissLogError(RuntimeError):
    """The miss could not be written. Already logged with its traceback."""


def miss_path() -> Path:
    return get_settings().data_dir / "misses.jsonl"


def _rotate_if_needed(path: Path, incoming: int) -> None:
    """Keep misses.jsonl under misslog_max_bytes (WO-08, audit M6).

    One generation only: the current file becomes misses.jsonl.1, replacing
    the previous .1. Nothing older is kept, and nothing is deleted while the
    file is under the cap.
    """
    try:
        size = path.stat().st_size
    except FileNotFoundError:
        return
    if size and size + incoming > get_settings().misslog_max_bytes:
        os.replace(path, path.with_name(path.name + ".1"))


def log_miss(query: str, edition: str = "both", source: str = "spoke") -> None:
    """Append one miss. Raises MissLogError if the write fails.

    Write errors used to be swallowed, so a full disk or a read-only data dir
    looked like a working backfill queue.
    """
    query = (query or "").strip()
    if not query:
        return
    line = json.dumps({
        "ts": datetime.now(timezone.utc).isoformat(),
        "query": query[:200],
        "edition": edition,
        "source": source,
    }, ensure_ascii=False) + "\n"
    try:
        path = miss_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        _rotate_if_needed(path, len(line.encode("utf-8")))
        with open(path, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception as exc:
        logger.exception("could not write the rules miss log")
        raise MissLogError("miss log unavailable") from exc


def read_misses(limit: int = 500) -> list[dict[str, Any]]:
    try:
        # Read only the tail. misses.jsonl is append-only with no size cap and is
        # reachable via POST /rules/missed, so limit=1000 used to load the whole
        # file into memory just to slice the last 1000 lines.
        with miss_path().open("r", encoding="utf-8") as fh:
            lines = list(deque(fh, maxlen=max(limit, 1)))
    except FileNotFoundError:
        return []
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except Exception:
            continue
    return out
