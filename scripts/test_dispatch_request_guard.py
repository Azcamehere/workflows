#!/usr/bin/env python3
"""Regression test: pull-request heads outside the target repository never reach secrets."""
from __future__ import annotations

from dispatch_request import _untrusted_pull_request_head

REPO = "HereLiesAz/hereliesaz.github.io"


def pr(head_repo):
    return {"pull_request": {"head": {"repo": head_repo}}}


# Same-repository branch: trusted (case-insensitive owner/name).
assert not _untrusted_pull_request_head(pr({"full_name": REPO, "fork": False}), REPO)
assert not _untrusted_pull_request_head(pr({"full_name": REPO.upper(), "fork": False}), REPO)
# Fork flag set.
assert _untrusted_pull_request_head(pr({"full_name": "someone/hereliesaz.github.io", "fork": True}), REPO)
# Deleted fork: GitHub nulls head.repo. Must fail closed.
assert _untrusted_pull_request_head(pr(None), REPO)
assert _untrusted_pull_request_head({"pull_request": {"head": {}}}, REPO)
assert _untrusted_pull_request_head({"pull_request": {}}, REPO)
assert _untrusted_pull_request_head({}, REPO)
# A different, non-fork repository is still untrusted.
assert _untrusted_pull_request_head(pr({"full_name": "someone/else", "fork": False}), REPO)
print("dispatch request guard ok")


# A failed API write must not suppress other eligible workflows or replay the
# uncertain dispatch. The aggregate must remain failed, including setup sync.
import contextlib
import io
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import dispatch_request as router

def verify_independent_dispatches(sync_fails: bool, dispatch_fails: bool) -> None:
    request = {
        "repository": REPO,
        "repository_id": "42",
        "event_name": "push",
        "event": {"ref": "refs/heads/main"},
    }
    manifest = {
        "repository": {"id": "42", "full_name": REPO,
                       "owner_id": router.OWNER_ID, "owner_login": router.OWNER_LOGIN},
        "workflows": {
            ".github/workflows/a.yml": {"status": "active"},
            ".github/workflows/b.yml": {"status": "active"},
        },
    }
    calls = []

    def sync(*args):
        calls.append("sync")
        if sync_fails:
            raise router.ApiError("POST -> 500: uncertain")
        return {"status": "sync-requested"}

    def dispatch(_gh, _request, _repo, _id, path, _entry, _event, **_kwargs):
        calls.append(path)
        if dispatch_fails and path.endswith("/a.yml"):
            raise router.ApiError("POST -> 500: uncertain")
        return {"status": "dispatched", "source_workflow": path}

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "event.json"
        path.write_text(json.dumps(request), encoding="utf-8")
        output = io.StringIO()
        with (
            patch("sys.argv", ["dispatch_request.py", "--request", str(path)]),
            patch.object(router, "GitHub"),
            patch.object(router, "_local_manifest", return_value=manifest),
            patch.object(router, "_changed_files", return_value=[]),
            patch.object(router, "_request_sync_if_setup_changed", side_effect=sync),
            patch.object(router, "_source_document", return_value=("", {})),
            patch.object(router, "_event_trigger", return_value="push"),
            patch.object(router, "_dispatch_entry", side_effect=dispatch),
            contextlib.redirect_stdout(output),
        ):
            result = router.main()
        report = json.loads(output.getvalue())

    assert calls == ["sync", ".github/workflows/a.yml", ".github/workflows/b.yml"]
    assert result == (1 if sync_fails or dispatch_fails else 0)
    assert report["status"] == ("failed" if sync_fails or dispatch_fails else "routed")
    assert report["dispatch_count"] == (1 if dispatch_fails else 2)
    assert sum(row["status"] == "failed" for row in report["results"]) == sync_fails + dispatch_fails


verify_independent_dispatches(False, False)
verify_independent_dispatches(True, False)
verify_independent_dispatches(False, True)
verify_independent_dispatches(True, True)
print("independent dispatch isolation ok")
