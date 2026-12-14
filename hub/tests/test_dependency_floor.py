# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""WO-12: dependency floor and manifest agreement.

requirements.txt is the lock file. These checks fail when a known-vulnerable pin
comes back, when an unused package returns, or when pyproject.toml stops naming a
package the lock installs.
"""

from __future__ import annotations

import re
from pathlib import Path

import tomllib

HUB = Path(__file__).resolve().parents[1]
REQUIREMENTS = HUB / "requirements.txt"
PYPROJECT = HUB / "pyproject.toml"

_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pins() -> dict[str, str]:
    pins: dict[str, str] = {}
    for raw in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        name, sep, version = line.partition("==")
        assert sep, f"requirements.txt line is not an exact pin: {raw!r}"
        pins[_norm(name.split("[", 1)[0])] = version.strip()
    return pins


def _version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version)[:3])


def _pyproject_names() -> set[str]:
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    project = data["project"]
    specs = list(project.get("dependencies", []))
    for group in project.get("optional-dependencies", {}).values():
        specs.extend(group)
    names = set()
    for spec in specs:
        match = _NAME.match(spec)
        assert match, f"unreadable dependency spec: {spec!r}"
        names.add(_norm(match.group(1)))
    return names


def test_requirements_are_all_exact_pins():
    assert _pins()


def test_aiohttp_floor():
    assert _version_tuple(_pins()["aiohttp"]) >= (3, 14, 4)


def test_pillow_floor():
    assert _version_tuple(_pins()["pillow"]) >= (13, 0, 0)


def test_pyjwt_removed():
    assert "pyjwt" not in _pins()


def test_nothing_imports_jwt():
    pattern = re.compile(r"^\s*(import\s+jwt\b|from\s+jwt\b)", re.MULTILINE)
    offenders = [
        str(path.relative_to(HUB))
        for folder in ("app", "scripts")
        for path in (HUB / folder).rglob("*.py")
        if pattern.search(path.read_text(encoding="utf-8", errors="replace"))
    ]
    assert offenders == []


def test_pyproject_names_every_locked_package():
    missing = set(_pins()) - _pyproject_names()
    assert missing == set(), f"pyproject.toml does not name: {sorted(missing)}"


def test_pyproject_names_point_at_the_lock():
    text = PYPROJECT.read_text(encoding="utf-8")
    assert "requirements.txt" in text
