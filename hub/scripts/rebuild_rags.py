# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Rebuild the local Pathfinder RAG v2 databases.

    python hub/scripts/rebuild_rags.py [--spoke]

Runs ``hub/scripts/build_rag_v2.py`` (the current builder) against the
upstream Foundry data in ``hub/scripts/external/`` and publishes the
result into ``data/``:

- hub profile (default) -> ``data/pathfinder_rag_v2.db`` — the DB the hub
  serves; ``hub/app/rag/search.py`` prefers it over the legacy v1 DB.
- ``--spoke`` also builds the spoke profile ->
  ``data/pathfinder_rag_v2_spoke.db``, gzipped to
  ``spoke_kt/app/src/main/assets/rules/pathfinder_rag_rules.bin`` — the
  asset ``DatabaseAssetManager`` extracts on device. After a spoke
  rebuild, bump ``DatabaseAssetManager.BUNDLE_VERSION`` or devices keep
  the stale extracted copy.

The v2 builder writes atomically to a ``.new`` file, runs its own
validation gates (``--validate``) and writes a build report. This driver
then re-checks integrity + v2 shape, backs the live DB up to ``.bak``,
and swaps the new file into place.

SUPERSEDED (kept on disk for legacy fallback only, NOT run here):
``build_rag.py`` / ``build_2e_rag.py`` — the Oct 2026 v1 builders
producing ``data/pathfinder_rag.db`` (table ``rules``). The hub only
reads that DB when no v2 file exists. Do not re-wire them without a
design decision; the v1 driver logic (``.new`` temp file, ``rules``-table
checks) does not fit the v2 builder, which publishes atomically itself.
"""
from __future__ import annotations

import argparse
import gzip
import sqlite3
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[1]
DATA_DIR = REPO_ROOT / "data"
EXTERNAL_DIR = SCRIPTS_DIR / "external"

V2_BUILDER = "build_rag_v2.py"
# Oct 2026 v1 builders — superseded, retained for legacy fallback only.
V1_BUILDERS = ("build_rag.py", "build_2e_rag.py")

HUB_DB = DATA_DIR / "pathfinder_rag_v2.db"
HUB_NEW = DATA_DIR / "pathfinder_rag_v2.db.new"
HUB_BAK = DATA_DIR / "pathfinder_rag_v2.db.bak"
HUB_REPORT = DATA_DIR / "rag_v2_build_report.md"

SPOKE_DB = DATA_DIR / "pathfinder_rag_v2_spoke.db"
SPOKE_NEW = DATA_DIR / "pathfinder_rag_v2_spoke.db.new"
SPOKE_BAK = DATA_DIR / "pathfinder_rag_v2_spoke.db.bak"
SPOKE_REPORT = DATA_DIR / "rag_v2_spoke_build_report.md"
SPOKE_ASSET = (
    REPO_ROOT / "spoke_kt/app/src/main/assets/rules/pathfinder_rag_rules.bin"
)


def upstream_present() -> bool:
    return EXTERNAL_DIR.is_dir()


def builder_argv(profile: str, out: Path, report: Path) -> list[str]:
    return [
        sys.executable,
        str(SCRIPTS_DIR / V2_BUILDER),
        "--out",
        str(out),
        "--profile",
        profile,
        "--validate",
        "--report",
        str(report),
    ]


def run_builder(profile: str, out: Path, report: Path) -> int:
    print(f"=== Running {V2_BUILDER} --profile {profile} ===", flush=True)
    # build_rag_v2.py resolves its upstream dir relative to the CWD, so
    # run it from the repo root, not from hub/scripts/.
    result = subprocess.run(
        builder_argv(profile, out, report), check=False, cwd=str(REPO_ROOT)
    )
    if result.returncode != 0:
        print(f"{V2_BUILDER} ({profile}) exited with code {result.returncode}; aborting.")
    return result.returncode


def validate_v2_db(path: Path) -> tuple[bool, str]:
    """Light post-build check: integrity + v2 shape (entities, schema 2)."""
    if not path.is_file():
        return False, f"missing file: {path}"
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            total = conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
            version = conn.execute(
                "SELECT value FROM meta WHERE key = 'schema_version'"
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return False, f"unreadable as a v2 DB: {exc}"
    version = version[0] if version else None
    if integrity != "ok":
        return False, f"integrity_check={integrity}"
    if version != "2":
        return False, f"schema_version={version!r} (want '2')"
    if total == 0:
        return False, "entities table is empty"
    return True, f"integrity=ok entities={total} schema_version=2"


def publish(new_path: Path, live_path: Path, bak_path: Path) -> None:
    if live_path.exists():
        if bak_path.exists():
            bak_path.unlink()
        live_path.rename(bak_path)
        print(f"Backed up live DB to {bak_path.name}")
    new_path.rename(live_path)


def gzip_asset(source: Path, asset: Path) -> None:
    tmp = asset.with_name(asset.name + ".tmp")
    with (
        tmp.open("wb") as raw_out,
        source.open("rb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw_out, mtime=0) as target,
    ):
        for chunk in iter(lambda: raw.read(1024 * 1024), b""):
            target.write(chunk)
    tmp.replace(asset)
    print(f"Wrote spoke asset: {asset} ({asset.stat().st_size} bytes)")


def build_profile(
    profile: str, new_db: Path, live_db: Path, bak_db: Path, report: Path
) -> int:
    if new_db.exists():
        new_db.unlink()
    code = run_builder(profile, new_db, report)
    if code != 0:
        return code
    if not new_db.exists():
        print(f"Rebuild failed: no {new_db.name} produced.")
        return 1
    ok, detail = validate_v2_db(new_db)
    print(f"New DB validation: {detail}")
    if not ok:
        print("Rebuild failed validation; live DB untouched.")
        return 1
    publish(new_db, live_db, bak_db)
    print(f"Done. Live {live_db.name} rebuilt.")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--spoke",
        action="store_true",
        help="also build the spoke profile and re-gzip the device asset",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    builder = SCRIPTS_DIR / V2_BUILDER
    if not builder.exists():
        print(f"Missing builder script: {builder}")
        return 1
    if not upstream_present():
        print(f"Missing upstream directory: {EXTERNAL_DIR}")
        print("Fetch the Foundry upstream data there first (see build_rag_v2.py).")
        return 1

    code = build_profile("hub", HUB_NEW, HUB_DB, HUB_BAK, HUB_REPORT)
    if code != 0:
        return code
    if args.spoke:
        code = build_profile("spoke", SPOKE_NEW, SPOKE_DB, SPOKE_BAK, SPOKE_REPORT)
        if code != 0:
            return code
        gzip_asset(SPOKE_DB, SPOKE_ASSET)
        print(
            "Remember to bump DatabaseAssetManager.BUNDLE_VERSION or "
            "devices keep the stale extracted copy."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
