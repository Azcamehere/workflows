#!/usr/bin/env python3
"""A blob write the token may not make names the missing permission instead of a bare 404."""
from __future__ import annotations

import sync_repository as sync
import sync_repository_catalog as core


class DeniedGitHub:
    """Reads succeed (the token can read the repository); only the blob write is refused."""

    def __init__(self, status: int) -> None:
        self.status = status

    def get_file(self, repository: str, path: str, ref: str | None = None):
        raise core.ApiError(f"GET https://api.github.com/repos/{repository}/contents/{path} -> 404: Not Found")

    def json(self, method: str, path: str, body=None):
        if method == "GET" and "/git/ref/" in path:
            return {"object": {"sha": "abc"}}
        if method == "GET" and "/git/commits/" in path:
            return {"tree": {"sha": "tree"}}
        raise core.ApiError(f"{method} https://api.github.com{path} -> {self.status}: Not Found")


for status in (404, 403):
    try:
        sync._commit_staged_target_files(
            DeniedGitHub(status),
            "HereLiesAz/example",
            "main",
            {"a.yml": ("x: 1\n", "add a.yml")},
            expected_head="abc",
        )
    except RuntimeError as exc:
        assert "GH_TOKEN cannot write to HereLiesAz/example" in str(exc), exc
        assert "Contents: write" in str(exc), exc
    else:
        raise AssertionError(f"no error for {status}")

print("ok")
