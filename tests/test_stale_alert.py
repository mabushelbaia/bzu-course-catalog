"""The stale-data alert, with a stand-in for gh that records what it was asked to do."""

import json
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "stale-alert.sh"
NOW = 1798632000  # 2026-12-30 12:00 UTC


def run(tmp_path, checked_at, open_issue=""):
    (tmp_path / "gh").write_text(f'#!/bin/bash\necho "$1 $2 $3" >> "{tmp_path}/calls"\n[ "$2" = list ] && echo "{open_issue}"\nexit 0\n')
    (tmp_path / "gh").chmod(0o755)
    (tmp_path / "index.json").write_text(json.dumps({"checked_at": checked_at}))
    r = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "INDEX": str(tmp_path / "index.json"), "NOW": str(NOW)})
    calls = (tmp_path / "calls").read_text().splitlines() if (tmp_path / "calls").exists() else []
    return r, [c for c in calls if not c.startswith("issue list")]


@pytest.mark.parametrize("checked, issue, does", [
    ("2026-12-29T12:00:00+00:00", "", []),
    ("2026-12-26T12:00:01+00:00", "", []),  # a second short of 4 days
    ("2026-12-26T12:00:00+00:00", "", ["issue create --title"]),
    ("2026-12-01T00:00:00+00:00", "7", []),  # already reported
    ("2026-12-30T06:00:00+00:00", "7", ["issue close 7"]),
])
def test_alert(tmp_path, checked, issue, does):
    r, calls = run(tmp_path, checked, issue)
    assert r.returncode == 0, r.stdout + r.stderr
    assert calls == does


def test_a_missing_date_fails(tmp_path):
    r, calls = run(tmp_path, None)
    assert r.returncode == 1 and calls == []
