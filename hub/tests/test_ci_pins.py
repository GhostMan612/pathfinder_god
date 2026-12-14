# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""WO-12: CI hygiene.

Every third-party action is pinned to a full commit SHA, the dependency audit runs,
the hub tests run on both supported Pythons, and the image is smoke-tested before
anything is pushed.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = sorted((REPO / ".github" / "workflows").glob("*.y*ml"))
CI = REPO / ".github" / "workflows" / "ci.yml"

_USES = re.compile(r"^\s*-?\s*uses:\s*(\S+)(.*)$")
_PINNED = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def _uses_lines():
    for path in WORKFLOWS:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = _USES.match(line)
            if match:
                yield path.name, number, match.group(1), match.group(2)


def _ci() -> dict:
    return yaml.safe_load(CI.read_text(encoding="utf-8"))


def test_workflows_exist():
    assert CI in WORKFLOWS


@pytest.mark.parametrize("where", [f"{name}:{n}" for name, n, _, _ in _uses_lines()])
def test_every_action_pinned_to_sha(where):
    name, number = where.rsplit(":", 1)
    for file, n, ref, rest in _uses_lines():
        if file == name and str(n) == number:
            if ref.startswith(("./", "docker://")):
                return
            assert _PINNED.match(ref), f"{where}: {ref} is not pinned to a commit SHA"
            assert re.search(r"#\s*v\d", rest), f"{where}: add a '# vN' comment"


def test_pip_audit_step():
    steps = [step for job in _ci()["jobs"].values() for step in job.get("steps", [])]
    assert any("pip-audit" in str(step.get("run", "")) for step in steps)


def test_hub_tests_run_on_313_and_314():
    job = _ci()["jobs"]["hub-test"]
    versions = [str(v) for v in job["strategy"]["matrix"]["python-version"]]
    assert "3.13" in versions and "3.14" in versions


def test_docker_push_waits_for_smoke():
    jobs = _ci()["jobs"]
    assert "docker-smoke" in jobs
    needs = jobs["docker-build"].get("needs", [])
    needs = [needs] if isinstance(needs, str) else needs
    assert "docker-smoke" in needs


def test_smoke_checks_health_and_keyed_campaign_list():
    run = " ".join(str(step.get("run", "")) for step in _ci()["jobs"]["docker-smoke"]["steps"])
    assert "/health" in run
    assert "/campaign/list" in run
    assert "X-API-Key" in run or "Authorization" in run
