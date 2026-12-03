"""Block 58a: managed update provenance and immutable source discovery."""
from __future__ import annotations

import io
import json
import os
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import zipfile
from pathlib import Path

import pytest

from microclaw import updates


@pytest.fixture(autouse=True)
def isolated_extension_records(tmp_path, monkeypatch):
    from microclaw import extensions
    monkeypatch.setattr(extensions, "user_data_dir", lambda: tmp_path / "extension-data")


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=False,
        env={**os.environ, "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
             "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid"},
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def commit(repo: Path, name: str, contents: str) -> str:
    (repo / name).write_text(contents, encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-m", f"write {contents}")
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def clone_pair(tmp_path):
    remote = tmp_path / "remote.git"
    seed = tmp_path / "seed"
    clone = tmp_path / "clone"
    git(tmp_path, "init", "--bare", str(remote))
    git(tmp_path, "init", "-b", "main", str(seed))
    first = commit(seed, "tracked.txt", "one")
    git(seed, "remote", "add", "origin", str(remote))
    git(seed, "push", "-u", "origin", "main")
    git(tmp_path, "clone", "-b", "main", str(remote), str(clone))
    git(clone, "config", "user.name", "Test")
    git(clone, "config", "user.email", "test@example.invalid")
    return remote, seed, clone, first


def clone_state(clone: Path, installed: str) -> dict:
    return updates.clone_provenance(clone, installed, git_executable=shutil_git())


def shutil_git() -> str:
    import shutil
    found = shutil.which("git")
    assert found
    return found


class Response:
    def __init__(self, body=b"", status=200, headers=None):
        self._stream = io.BytesIO(body)
        self.status = status
        self.headers = headers or {}

    def getcode(self):
        return self.status

    def read(self, size=-1):
        return self._stream.read(size)

    def close(self):
        pass


class SequenceOpener:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.urls = []

    def __call__(self, request, timeout):
        self.urls.append(request.full_url)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def api_body(sha="a" * 40, message="Useful change\n\nDetails"):
    return json.dumps({"sha": sha, "commit": {"message": message}}).encode()


def zip_bytes(entries):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, value in entries:
            if isinstance(value, zipfile.ZipInfo):
                archive.writestr(value, b"target")
            else:
                archive.writestr(name, value)
    return stream.getvalue()


def http_error(url, code, location=None):
    return urllib.error.HTTPError(url, code, "test", {"Location": location} if location else {}, None)


def test_compiled_identity_and_atomic_state_are_not_configurable(tmp_path):
    assert (updates.REPO_ID, updates.REPO, updates.BRANCH) == (
        1238975695, "Micro-Claw/microclaw", "main",
    )
    path = tmp_path / updates.STATE_NAME
    updates.write_state(updates.public_provenance(), path)
    assert updates.load_state(path)["repo_id"] == updates.REPO_ID
    assert not list(tmp_path.glob(f".{updates.STATE_NAME}.*"))


def test_git_is_located_on_path_and_recorded(clone_pair):
    remote, seed, clone, first = clone_pair
    located = updates.locate_git(path=os.environ.get("PATH"))
    state = updates.clone_provenance(clone, first, git_executable=located)
    assert Path(state["git_executable"]).is_file()
    assert state["clone_path"] == str(clone.resolve())


@pytest.mark.parametrize(
    ("remote_url", "renamed_from"),
    [
        ("https://github.com/zacsimile/microclaw.git", "zacsimile/microclaw"),
        ("git@github.com:zacsimile/microclaw.git", "zacsimile/microclaw"),
        ("https://github.com/Micro-Claw/microclaw.git", None),
    ],
)
def test_github_clone_name_is_recorded_without_rejecting_transferred_remote(
    clone_pair, remote_url, renamed_from,
):
    remote, seed, clone, first = clone_pair
    git(clone, "remote", "set-url", "origin", remote_url)
    state = updates.clone_provenance(clone, first, git_executable=shutil_git())
    assert state["remote_identity"] == (
        "github:zacsimile/microclaw" if renamed_from else "github:micro-claw/microclaw"
    )
    assert state["clone_repository_note"] == (
        None if renamed_from is None else
        "This clone tracks zacsimile/microclaw, which GitHub may redirect to "
        "Micro-Claw/microclaw. Private Git transport does not expose the immutable "
        "repository id, so this name redirect is recorded but not numerically verified."
    )
    updates._verify_clone_remote(state, "origin", updates.GIT_TIMEOUT_SECONDS)


def test_private_404_is_cached_and_preserves_last_success(tmp_path, monkeypatch):
    path = tmp_path / updates.STATE_NAME
    previous = {"checked_at": 1, "candidate": {"sha": "b" * 40}}
    updates.write_state({**updates.public_provenance(), "last_success": previous}, path)
    monkeypatch.setattr(sys, "platform", "win32")
    opener = SequenceOpener(http_error("https://api.github.com/x", 404))
    assert updates.check_for_update(state_file=path, opener=opener, now=100, jitter=lambda a, b: 0) is None
    state = updates.load_state(path)
    assert state["last_attempt"] == 100
    assert "404" in state["last_error"]
    assert state["last_success"] == previous


@pytest.mark.parametrize(
    ("response", "reason"),
    [(Response(b"not json"), "malformed API body"),
     (Response(api_body("short")), "non-40-hex")],
)
def test_public_malformed_metadata_is_distinguishable(response, reason):
    with pytest.raises(updates.UpdateError, match=reason):
        updates.discover_public(updates.public_provenance(), opener=SequenceOpener(response))


def test_truncated_archive_is_distinguishable(tmp_path):
    candidate = updates.Candidate("a" * 40, "x", "public-head")
    with pytest.raises(updates.UpdateError, match="truncated or invalid"):
        updates.materialize_public({}, candidate, tmp_path / "stage", opener=SequenceOpener(Response(b"PK")))


@pytest.mark.parametrize("name", ["/absolute.txt", "root/../escape.txt"])
def test_archive_rejects_unsafe_paths(tmp_path, name):
    candidate = updates.Candidate("a" * 40, "x", "public-head")
    data = zip_bytes([(name, b"bad")])
    with pytest.raises(updates.UpdateError, match="unsafe path"):
        updates.materialize_public({}, candidate, tmp_path / "stage", opener=SequenceOpener(Response(data)))


def test_archive_rejects_symlink(tmp_path):
    info = zipfile.ZipInfo("root/link")
    info.create_system = 3
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    candidate = updates.Candidate("a" * 40, "x", "public-head")
    with pytest.raises(updates.UpdateError, match="link or device"):
        updates.materialize_public(
            {}, candidate, tmp_path / "stage",
            opener=SequenceOpener(Response(zip_bytes([("ignored", info)]))),
        )


def test_plain_oversize_archive_is_rejected_before_extraction(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "MAX_DOWNLOAD_BYTES", 8)
    candidate = updates.Candidate("a" * 40, "x", "public-head")
    with pytest.raises(updates.UpdateError, match="download exceeds"):
        updates.materialize_public(
            {}, candidate, tmp_path / "stage", opener=SequenceOpener(Response(b"123456789"))
        )
    assert not (tmp_path / "stage").exists()


def test_public_materialization_is_pinned_to_full_sha(tmp_path):
    sha = "c" * 40
    candidate = updates.Candidate(sha, "x", "public-head", "Micro-Claw/microclaw")
    opener = SequenceOpener(Response(zip_bytes([("microclaw-root/file.txt", b"exact")])) )
    stage = updates.materialize_public({}, candidate, tmp_path / "stage", opener=opener)
    assert opener.urls == [f"https://codeload.github.com/Micro-Claw/microclaw/zip/{sha}"]
    assert (stage / "file.txt").read_bytes() == b"exact"
    updates.verify_staged_source(stage, sha)


def test_archive_rejects_extracted_size_over_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "MAX_EXTRACTED_BYTES", 3)
    candidate = updates.Candidate("a" * 40, "x", "public-head")

    class LyingArchive:
        """The member header claims one byte while its stream yields four."""
        def __init__(self, _stream):
            self.member = zipfile.ZipInfo("root/file.txt")
            self.member.file_size = 1

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def infolist(self):
            return [self.member]

        def open(self, _member):
            return io.BytesIO(b"four")

        def extractall(self, destination):
            target = Path(destination) / "root" / "file.txt"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"four")

    monkeypatch.setattr(updates.zipfile, "ZipFile", LyingArchive)
    with pytest.raises(updates.UpdateError, match="extracted size"):
        updates.materialize_public(
            {}, candidate, tmp_path / "stage", opener=SequenceOpener(Response(b"archive"))
        )


def test_redirect_to_different_repository_id_is_rejected():
    redirect = Response(status=301, headers={"Location": "https://api.github.com/repos/Else/other/commits/main"})
    opener = SequenceOpener(redirect, Response(api_body()), Response(json.dumps({"id": 7, "full_name": "Else/other"}).encode()))
    with pytest.raises(updates.UpdateError, match="id does not match"):
        updates.discover_public(updates.public_provenance(), opener=opener)


def test_redirect_with_matching_id_persists_canonical_name():
    redirect = Response(status=301, headers={"Location": "https://api.github.com/repos/New/home/commits/main"})
    metadata = json.dumps({"id": updates.REPO_ID, "full_name": "New/home"}).encode()
    opener = SequenceOpener(redirect, Response(api_body()), Response(metadata))
    state = updates.public_provenance()
    candidate = updates.discover_public(state, opener=opener)
    assert candidate.canonical_repo == "New/home"
    assert state["canonical_repo"] == "New/home"


def test_redirect_to_non_allowlisted_host_is_rejected_at_hop():
    opener = SequenceOpener(Response(status=302, headers={"Location": "https://evil.invalid/archive.zip"}))
    with pytest.raises(updates.UpdateError, match="not allowlisted"):
        updates.discover_public(updates.public_provenance(), opener=opener)
    assert opener.urls == [f"https://api.github.com/repos/{updates.REPO}/commits/main"]


def test_dirty_feature_checkout_is_unchanged_and_discovers_main(clone_pair):
    remote, seed, clone, first = clone_pair
    git(clone, "switch", "-c", "feature")
    (clone / "tracked.txt").write_text("dirty", encoding="utf-8")
    before = (git(clone, "status", "--porcelain=v1"), git(clone, "rev-parse", "HEAD"),
              git(clone, "branch", "--show-current"), (clone / "tracked.txt").read_bytes())
    newest = commit(seed, "new.txt", "two")
    git(seed, "push", "origin", "main")
    candidate = updates.discover_clone(clone_state(clone, first))
    after = (git(clone, "status", "--porcelain=v1"), git(clone, "rev-parse", "HEAD"),
             git(clone, "branch", "--show-current"), (clone / "tracked.txt").read_bytes())
    assert candidate.sha == newest
    assert after == before


def test_diverged_installed_commit_offers_nothing(clone_pair, tmp_path, monkeypatch):
    remote, seed, clone, first = clone_pair
    git(clone, "switch", "--orphan", "unrelated")
    divergent = commit(clone, "other.txt", "unrelated")
    state = clone_state(clone, divergent)
    path = tmp_path / updates.STATE_NAME
    updates.write_state(state, path)
    monkeypatch.setattr(sys, "platform", "win32")
    assert updates.check_for_update(state_file=path, now=10, jitter=lambda a, b: 0) is None
    cached = updates.load_state(path)
    assert cached["discovery"]["status"] == "diverged"
    assert "GitHub Desktop" in cached["discovery"]["message"]
    assert cached["last_error"] is None


def test_missing_installed_commit_is_reported_separately(clone_pair):
    remote, seed, clone, first = clone_pair
    state = clone_state(clone, "f" * 40)
    assert updates.discover_clone(state) is None
    assert state["discovery"]["status"] == "installed-commit-missing"
    assert "missing" in state["discovery"]["message"]


def test_current_clone_is_reported_separately(clone_pair):
    remote, seed, clone, first = clone_pair
    state = clone_state(clone, first)
    assert updates.discover_clone(state) is None
    assert state["discovery"] == {
        "status": "current", "message": "The installed commit is current.",
    }


@pytest.mark.parametrize("checkout", ["tracking-feature", "detached", "no-upstream"])
def test_clone_discovery_always_tracks_remote_main(clone_pair, checkout):
    remote, seed, clone, first = clone_pair
    if checkout == "tracking-feature":
        git(clone, "switch", "-c", "feature")
        git(clone, "remote", "add", "fork", str(remote))
        git(clone, "push", "-u", "fork", "feature")
    elif checkout == "detached":
        git(clone, "switch", "--detach", first)
    else:
        git(clone, "switch", "-c", "local-only")
    newest = commit(seed, f"{checkout}.txt", checkout)
    git(seed, "push", "origin", "main")
    state = clone_state(clone, first)
    assert state["tracked_branch"] == "main"
    assert state["remote"] == "origin"
    if checkout == "tracking-feature":
        assert state["upstream"] == "fork/feature"
    assert updates.discover_clone(state).sha == newest


def test_clone_repointed_to_another_repository_is_refused(clone_pair, tmp_path):
    remote, seed, clone, first = clone_pair
    other = tmp_path / "other.git"
    git(tmp_path, "init", "--bare", str(other))
    state = clone_state(clone, first)
    git(clone, "remote", "set-url", "origin", str(other))
    with pytest.raises(updates.UpdateError, match="repository identity"):
        updates.discover_clone(state)


def test_github_clone_repointed_after_provenance_is_refused(clone_pair):
    remote, seed, clone, first = clone_pair
    git(clone, "remote", "set-url", "origin", "https://github.com/Micro-Claw/microclaw.git")
    state = updates.clone_provenance(clone, first, git_executable=shutil_git())
    git(clone, "remote", "set-url", "origin", "git@github.com:someone-else/microclaw.git")
    with pytest.raises(updates.UpdateError, match="repository identity"):
        updates._verify_clone_remote(state, "origin", updates.GIT_TIMEOUT_SECONDS)


def test_noninteractive_fetch_failure_uses_desktop_guidance(tmp_path, monkeypatch):
    """A fetch that would prompt fails fast, with the GitHub Desktop sentence.

    This drove a `/bin/sh` fake that slept unless GIT_TERMINAL_PROMPT was 0 and
    inferred "we did not prompt" from elapsed time. Windows cannot exec a shell
    script -- the first CI run died with `WinError 193` -- and the timing was
    only ever a proxy for the argument. So assert the argument: every git
    invocation must carry GIT_TERMINAL_PROMPT=0 in its environment, which is
    what makes a credential prompt impossible rather than merely unobserved.
    Same reasoning as install.bat's stdin guard, asserted on the argument
    because no test runner can have a console.
    """
    invocations = []

    def fake_run(command, **kwargs):
        invocations.append((list(command), dict(kwargs.get("env") or {})))
        failing = {"fetch", "rev-parse"} & set(command)
        return subprocess.CompletedProcess(command, 1 if failing else 0, "", "")

    monkeypatch.setattr(updates.subprocess, "run", fake_run)
    state = {**updates.clone_provenance.__annotations__, "git_executable": "git",
             "clone_path": str(tmp_path), "remote": "origin", "installed_commit": "a" * 40,
             "remote_identity": updates._normalize_remote_url("", tmp_path)}
    with pytest.raises(updates.UpdateError, match="Open GitHub Desktop, Fetch origin, then Check again"):
        updates.discover_clone(state, timeout=1)
    assert invocations, "discover_clone ran no git at all"
    for command, env in invocations:
        assert env.get("GIT_TERMINAL_PROMPT") == "0", command


def test_git_archive_materializes_exact_sha_and_mismatch_refuses(clone_pair, tmp_path):
    remote, seed, clone, first = clone_pair
    second = commit(seed, "tracked.txt", "two")
    stage = updates.materialize_clone(
        clone_state(clone, first), updates.Candidate(first, "first", "clone"), tmp_path / "stage"
    )
    assert (stage / "tracked.txt").read_text(encoding="utf-8") == "one"
    assert second != first
    marker = stage / updates.STAGED_SOURCE_NAME
    marker.write_text(json.dumps({"commit": second}), encoding="utf-8")
    with pytest.raises(updates.UpdateError, match="does not match"):
        updates.verify_staged_source(stage, first)


def test_source_checkout_without_state_offers_nothing(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(sys, "platform", "win32")
    opener = SequenceOpener(Response(api_body()))
    assert updates.check_for_update(state_file=tmp_path / "missing.json", opener=opener) is None
    assert opener.urls == []


def test_corrupt_state_never_interrupts_startup_or_changes_bytes(tmp_path, monkeypatch):
    path = tmp_path / updates.STATE_NAME
    original = b"{broken\r\nprovenance might still be recoverable"
    path.write_bytes(original)
    monkeypatch.setattr(sys, "platform", "win32")
    assert updates.check_for_update(state_file=path, now=10, jitter=lambda a, b: 0) is None
    assert path.read_bytes() == original


def test_truncated_clone_state_never_interrupts_startup_and_caches_failure(tmp_path, monkeypatch):
    path = tmp_path / updates.STATE_NAME
    updates.write_state({"provenance": "clone", "clone_path": str(tmp_path)}, path)
    monkeypatch.setattr(sys, "platform", "win32")
    assert updates.check_for_update(state_file=path, now=10, jitter=lambda a, b: 0) is None
    state = updates.load_state(path)
    assert state["last_attempt"] == 10
    assert "missing git_executable" in state["last_error"]


def test_every_update_entry_point_is_silent_off_windows(tmp_path, monkeypatch):
    path = tmp_path / updates.STATE_NAME
    updates.write_state(updates.public_provenance(), path)
    monkeypatch.setattr(sys, "platform", "darwin")
    opener = SequenceOpener(Response(api_body()))
    assert updates.check_for_update(state_file=path, opener=opener) is None
    assert opener.urls == []


def test_slot_identity_follows_own_executable_through_activation_and_rollback(tmp_path):
    sha_a, sha_b = "a" * 40, "b" * 40
    exe_a, exe_b = tmp_path / "env-a" / "Scripts" / "python.exe", tmp_path / "env-b" / "Scripts" / "python.exe"
    exe_a.parent.mkdir(parents=True)
    exe_b.parent.mkdir(parents=True)
    updates.write_slot_marker(sha_a, 1, executable=exe_a)
    updates.write_slot_marker(sha_b, 1, executable=exe_b)
    assert updates.read_slot_marker(executable=exe_a)["commit"] == sha_a
    assert updates.read_slot_marker(executable=exe_b)["commit"] == sha_b  # activation
    assert updates.read_slot_marker(executable=exe_a)["commit"] == sha_a  # rollback


def _slot(root, name, sha="a" * 40, protocol=1):
    exe = root / f"env-{name}" / "Scripts" / "python.exe"
    updates.write_slot_marker(sha, protocol, executable=exe)
    return exe


def test_launcher_state_activates_and_consumes_pending(tmp_path):
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    _slot(tmp_path, "b")
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("b\n", encoding="ascii")
    assert updates.activate_pending(tmp_path, 1) == ("b", "a")
    assert (tmp_path / updates.ACTIVE_SLOT_NAME).read_text(encoding="ascii").strip() == "b"
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()


def test_launcher_discards_pending_candidate_requiring_newer_protocol(tmp_path):
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    _slot(tmp_path, "b", protocol=updates.LAUNCHER_PROTOCOL + 1)
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("b\n", encoding="ascii")
    assert updates.activate_pending(tmp_path, 1) == ("a", None)
    assert (tmp_path / updates.ACTIVE_SLOT_NAME).read_text(encoding="ascii").strip() == "a"
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()


def test_launcher_discards_pending_with_missing_metadata(tmp_path):
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("b\n", encoding="ascii")
    assert updates.activate_pending(tmp_path, 1) == ("a", None)
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()


def test_launcher_discards_corrupt_pending_selector_and_runs_known_good(tmp_path):
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("not-a-slot\n", encoding="ascii")
    assert updates.activate_pending(tmp_path, 1) == ("a", None)
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()


def test_fresh_nonce_removes_stale_marker_and_only_matching_health_passes(tmp_path):
    marker = tmp_path / updates.HEALTH_NAME
    marker.write_text("old-nonce\n", encoding="ascii")
    nonce, resolved = updates.fresh_launch(tmp_path, "a", nonce="new_nonce_123456")
    assert resolved == marker and not marker.exists()
    marker.write_text("old-nonce\n", encoding="ascii")
    assert not updates.health_matches(marker, nonce)
    marker.write_text(nonce + "\n", encoding="ascii")
    assert updates.health_matches(marker, nonce)


def test_health_wait_returns_child_exited_without_sleeping(tmp_path):
    sleeps = []
    verdict = updates.wait_for_launcher_health(
        tmp_path / "missing", "nonce_abcdefghijkl", 42,
        clock=lambda: 0, sleep=sleeps.append, alive=lambda pid: False,
    )
    assert verdict == "child-exited"
    assert sleeps == []


def test_health_wait_times_out_with_injected_clock(tmp_path):
    now = [0.0]
    sleeps = []

    def sleep(interval):
        sleeps.append(interval)
        now[0] += interval

    verdict = updates.wait_for_launcher_health(
        tmp_path / "missing", "nonce_abcdefghijkl", 42, timeout=0.2,
        poll_interval=0.1, clock=lambda: now[0], sleep=sleep, alive=lambda pid: True,
    )
    assert verdict == "timeout"
    assert sleeps == [0.1, 0.1]


def test_health_wait_accepts_marker_even_after_child_exits(tmp_path):
    marker = tmp_path / updates.HEALTH_NAME
    marker.write_text("nonce_abcdefghijkl\n", encoding="ascii")
    assert updates.wait_for_launcher_health(
        marker, "nonce_abcdefghijkl", 42, clock=lambda: 0,
        sleep=lambda interval: pytest.fail("healthy marker must not sleep"),
        alive=lambda pid: False,
    ) == "healthy"


def test_slot_metadata_for_other_slot_refuses_health(tmp_path):
    exe = _slot(tmp_path, "b")
    env = {updates.LAUNCHER_OWNED_ENV: "1", updates.LAUNCH_ROOT_ENV: str(tmp_path),
           updates.LAUNCH_SLOT_ENV: "a", updates.LAUNCH_NONCE_ENV: "nonce_abcdefghijkl"}
    with pytest.raises(updates.UpdateError, match="does not match"):
        updates.write_launcher_health(env, executable=exe)
    assert not (tmp_path / updates.HEALTH_NAME).exists()


@pytest.mark.parametrize("missing", [updates.LAUNCH_NONCE_ENV, updates.LAUNCH_SLOT_ENV])
def test_missing_launcher_identity_writes_no_health(tmp_path, missing):
    exe = _slot(tmp_path, "a")
    env = {updates.LAUNCHER_OWNED_ENV: "1", updates.LAUNCH_ROOT_ENV: str(tmp_path),
           updates.LAUNCH_SLOT_ENV: "a", updates.LAUNCH_NONCE_ENV: "nonce_abcdefghijkl"}
    del env[missing]
    with pytest.raises(updates.UpdateError, match="incomplete"):
        updates.write_launcher_health(env, executable=exe)
    assert not (tmp_path / updates.HEALTH_NAME).exists()


def test_rollback_restores_known_good_and_defers_report(tmp_path):
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("b\n", encoding="ascii")
    assert updates.rollback_slot(tmp_path, "b", "a") == "a"
    assert (tmp_path / updates.ACTIVE_SLOT_NAME).read_text(encoding="ascii").strip() == "a"
    assert "rolled back from slot b" in (tmp_path / updates.ROLLBACK_NAME).read_text(encoding="utf-8")
    assert "rolled back" in updates.consume_rollback_report(tmp_path)
    assert updates.consume_rollback_report(tmp_path) is None



def fake_uv(root, *, classification="ready", classifications=None, seen=None,
            fail_extras=False, fail_serve=False, fail_venv=False):
    """A `uv` that behaves like the one on the demo machine (0.11.28).

    `uv venv` **refuses an existing environment** with exit 2 unless `--clear`
    is passed.  Every fake in this file used to return 0 unconditionally, which
    is why block 58e's first demo gate was the first thing ever to run staging
    against a slot that already existed -- on a machine that had updated once,
    which is every machine after the first update.  The fake encodes the
    hardware's behaviour now, not our assumption about it.
    """
    calls = seen if seen is not None else []

    installed_extras = set()

    def run(command, **kwargs):
        calls.append(command)
        if command[1] == "venv":
            if fail_venv:
                return subprocess.CompletedProcess(command, 2, "", "venv creation failed")
            installed_extras.clear()
            target = Path(command[-1])
            if (target / "pyvenv.cfg").exists() and "--clear" not in command:
                return subprocess.CompletedProcess(
                    command, 2, "",
                    "error: Failed to create virtual environment\n"
                    f"  Caused by: A virtual environment already exists at: {target}\n"
                    "hint: Use the `--clear` flag or set `UV_VENV_CLEAR=1`",
                )
            (target / "Scripts").mkdir(parents=True, exist_ok=True)
            (target / "pyvenv.cfg").write_text("home = python\n", encoding="ascii")
            return subprocess.CompletedProcess(command, 0, "", "")
        if command[1] == "pip":
            extras = set(command[-1].rsplit("[", 1)[-1].rstrip("]").split(","))
            if (fail_extras and extras - {"serve", "mcp"}) or fail_serve:
                return subprocess.CompletedProcess(
                    command, 1, "", "discarded prefix" + "x" * 2100 +
                    "\nNo solution found when resolving dependencies: fixture conflict")
            installed_extras.update(extras)
            return subprocess.CompletedProcess(command, 0, "", "")
        if "-c" in command:
            # The staged slot's smoke check.  It succeeds only when the install
            # asked for the [serve,mcp] extra -- which is what the real one proves.
            served = {"serve", "mcp"} <= installed_extras
            if served:
                return subprocess.CompletedProcess(command, 0, "", "")
            return subprocess.CompletedProcess(
                command, 1, "", "ModuleNotFoundError: No module named 'fastapi'")
        slot = "a" if "env-a" in command[0] else "b"
        value = (classifications or {}).get(slot, classification)
        return subprocess.CompletedProcess(
            command, 0, json.dumps({"classification": value}), ""
        )

    return run, calls

def test_failed_uv_stage_keeps_active_selector_and_publishes_no_pending(tmp_path, monkeypatch):
    updates.write_state({"provenance": "public-head", "next_check": 100},
                        tmp_path / updates.STATE_NAME)
    (tmp_path / updates.LAUNCHER_PROTOCOL_NAME).write_text("1\n", encoding="ascii")
    source = tmp_path / "source"
    (source / "scripts").mkdir(parents=True)
    (source / "scripts" / updates.LAUNCHER_PROTOCOL_NAME).write_text("1\n", encoding="ascii")
    active_path = tmp_path / updates.ACTIVE_SLOT_NAME
    active_path.write_bytes(b"a\n")
    calls = []

    def fail(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 1, "", "PyPI unavailable")

    monkeypatch.setattr(updates.subprocess, "run", fail)
    candidate = updates.Candidate("b" * 40, "candidate", "public-head")
    with pytest.raises(updates.UpdateError, match="the update could not be built"):
        updates.stage_inactive_slot(tmp_path, source, candidate,
                                    uv_executable="uv.exe", now=10)
    assert calls and all(str(tmp_path / "env-b") in " ".join(call) for call in calls)
    assert active_path.read_bytes() == b"a\n"
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()
    assert updates.load_state(tmp_path / updates.STATE_NAME)["build_failed_commit"] == candidate.sha
    calls.clear()
    with pytest.raises(updates.UpdateError, match="the update could not be built"):
        updates.stage_inactive_slot(tmp_path, source, candidate,
                                    uv_executable="uv.exe", now=11)
    assert calls == []


def test_staging_reads_candidate_protocol_and_refuses_old_installed_launcher(tmp_path):
    updates.write_state({"provenance": "public-head"}, tmp_path / updates.STATE_NAME)
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.LAUNCHER_PROTOCOL_NAME).write_text("1\n", encoding="ascii")
    source = tmp_path / "source"
    (source / "scripts").mkdir(parents=True)
    (source / "scripts" / updates.LAUNCHER_PROTOCOL_NAME).write_text("2\n", encoding="ascii")
    with pytest.raises(updates.UpdateError, match="bootstrap the launcher"):
        updates.stage_inactive_slot(
            tmp_path, source, updates.Candidate("c" * 40, "new", "clone"),
            uv_executable="uv.exe",
        )


def test_config_comparison_refusal_is_before_pending_publish(tmp_path, monkeypatch):
    updates.write_state({"provenance": "public-head"}, tmp_path / updates.STATE_NAME)
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.LAUNCHER_PROTOCOL_NAME).write_text("1\n", encoding="ascii")
    source = tmp_path / "source"
    (source / "scripts").mkdir(parents=True)
    (source / "scripts" / updates.LAUNCHER_PROTOCOL_NAME).write_text("1\n", encoding="ascii")

    commands = []

    run, _ = fake_uv(tmp_path, classifications={"a": "ready", "b": "blocked"})

    def recording(command, **kwargs):
        # Only the classification calls. The staged slot's smoke check also runs
        # a non-uv executable, and this test is about the order of the two
        # classifications relative to the pending publish.
        if command[0] != "uv.exe" and "-c" not in command:
            commands.append(command)
        return run(command, **kwargs)

    monkeypatch.setattr(updates.subprocess, "run", recording)
    candidate = updates.Candidate("d" * 40, "unsafe", "public-head")
    with pytest.raises(updates.UpdateError, match="downgrade a reviewed config"):
        updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe")
    assert [command[0] for command in commands] == [
        str(tmp_path / "env-a" / "Scripts" / "microclaw.exe"),
        str(tmp_path / "env-b" / "Scripts" / "microclaw.exe"),
    ]
    assert (tmp_path / updates.PENDING_SLOT_NAME).read_text(encoding="ascii") == "a\n"
    state = updates.load_state(tmp_path / updates.STATE_NAME)
    assert state["comparison_refused_commit"] == candidate.sha
    assert "downgrade a reviewed config" in state["comparison_refusal_reason"]


def test_successful_stage_clears_stale_build_failure(tmp_path, monkeypatch):
    updates.write_state({
        "provenance": "public-head", "build_error": "old failure",
        "build_failed_commit": "c" * 40,
    }, tmp_path / updates.STATE_NAME)
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.LAUNCHER_PROTOCOL_NAME).write_text("1\n", encoding="ascii")
    source = tmp_path / "source"
    (source / "scripts").mkdir(parents=True)
    (source / "scripts" / updates.LAUNCHER_PROTOCOL_NAME).write_text("1\n", encoding="ascii")

    run, _ = fake_uv(tmp_path)
    monkeypatch.setattr(updates.subprocess, "run", run)
    updates.stage_inactive_slot(
        tmp_path, source, updates.Candidate("d" * 40, "fixed", "public-head"),
        uv_executable="uv.exe",
    )
    state = updates.load_state(tmp_path / updates.STATE_NAME)
    assert "build_error" not in state
    assert "build_failed_commit" not in state
    assert (tmp_path / updates.PENDING_SLOT_NAME).read_text(encoding="ascii") == "b\n"



def _staging_fixture(tmp_path):
    updates.write_state({"provenance": "public-head"}, tmp_path / updates.STATE_NAME)
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.LAUNCHER_PROTOCOL_NAME).write_text("1\n", encoding="ascii")
    source = tmp_path / "source"
    (source / "scripts").mkdir(parents=True)
    (source / "scripts" / updates.LAUNCHER_PROTOCOL_NAME).write_text("1\n", encoding="ascii")
    return source



def test_staging_installs_serve_and_mcp_extras(tmp_path, monkeypatch):
    """Without it the staged slot cannot run `microclaw serve`.

    The desktop icon runs nothing else.  Block 58e's fifth demo gate staged,
    activated and restarted into a slot with no fastapi and no uvicorn: the
    update reported success and the application could not start afterwards.
    """
    source = _staging_fixture(tmp_path)
    run, calls = fake_uv(tmp_path)
    monkeypatch.setattr(updates.subprocess, "run", run)
    updates.stage_inactive_slot(
        tmp_path, source, updates.Candidate("a" * 40, "x", "public-head"),
        uv_executable="uv.exe",
    )
    install = next(call for call in calls if call[1] == "pip")
    assert install[-1].endswith("[serve,mcp]"), install
    assert "--compile-bytecode" in install
    smoke = next(call for call in calls if "-c" in call)
    assert "microclaw.mcp_server, mcp" in smoke[-1]


@pytest.mark.parametrize("enumeration_error", [False, True])
def test_staging_defers_before_running_uv_and_can_retry(tmp_path, monkeypatch, enumeration_error):
    source = _staging_fixture(tmp_path)
    run, calls = fake_uv(tmp_path)
    monkeypatch.setattr(updates.subprocess, "run", run)

    def check(target):
        assert target == tmp_path.resolve() / "env-b"
        if enumeration_error:
            raise OSError("EnumProcesses failed")
        return True

    monkeypatch.setattr(updates, "_slot_in_use", check)
    candidate = updates.Candidate("a" * 40, "x", "public-head")
    state_path = tmp_path / updates.STATE_NAME
    with pytest.raises(updates.StagingDeferred) as exc:
        updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe")
    assert calls == []
    state = updates.load_state(state_path)
    assert state["staging"] == {
        "status": "deferred", "commit": candidate.sha, "reason": str(exc.value),
    }
    assert ("could not check" if enumeration_error else "Quit Claude Desktop") in str(exc.value)
    assert "build_failed_commit" not in state
    assert not (tmp_path / "env-b").exists()
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()

    monkeypatch.setattr(updates, "_slot_in_use", lambda target: False)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe")
    assert updates.load_state(state_path)["staging"]["status"] == "staged"


@pytest.mark.skipif(sys.platform != "win32", reason="the real process enumeration is Windows-only")
def test_real_slot_check_sees_a_process_running_from_the_slot(tmp_path):
    """Drive the real ctypes enumeration on a real Windows process list.

    windows-latest refuses to name some system processes with
    ERROR_GEN_FAILURE (31); the first version failed closed on that, so every
    update would have been deferred on every machine. A copied ping.exe stands
    in for the uv trampoline: a self-contained executable whose image path is
    inside the slot's Scripts folder.
    """
    slot = tmp_path.resolve() / "env-b"
    scripts = slot / "Scripts"
    scripts.mkdir(parents=True)
    system32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    shutil.copy2(system32 / "PING.EXE", scripts / "microclaw.exe")
    assert updates._slot_in_use(slot) is False          # also: the check ran without raising
    child = subprocess.Popen([str(scripts / "microclaw.exe"), "-n", "60", "127.0.0.1"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL)
    try:
        assert updates._slot_in_use(slot) is True
        assert updates._slot_in_use(tmp_path.resolve() / "env-a") is False
    finally:
        child.kill()
        child.wait(timeout=30)
    assert updates._slot_in_use(slot) is False


def test_a_slot_that_cannot_import_serve_is_never_published_as_pending(tmp_path, monkeypatch):
    """The bounded smoke check the design always specified.

    A slot that cannot start must not become pending, because the next desktop
    launch would activate it and the application would be gone.
    """
    source = _staging_fixture(tmp_path)
    run, calls = fake_uv(tmp_path)

    def broken(command, **kwargs):
        if "-c" in command:
            return subprocess.CompletedProcess(
                command, 1, "", "ModuleNotFoundError: No module named 'uvicorn'")
        return run(command, **kwargs)

    monkeypatch.setattr(updates.subprocess, "run", broken)
    with pytest.raises(updates.UpdateError, match="the update could not be built"):
        updates.stage_inactive_slot(
            tmp_path, source, updates.Candidate("b" * 40, "x", "public-head"),
            uv_executable="uv.exe",
        )
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()
    detail = updates.load_state(tmp_path / updates.STATE_NAME)["build_error_detail"]
    assert "smoke check" in detail and "uvicorn" in detail

def test_staging_replaces_an_inactive_slot_that_already_exists(tmp_path, monkeypatch):
    """The second update a machine performs must not fail on its own first one.

    Found on the demo machine, block 58e gate round 1: `uv venv` refuses an
    existing environment (uv 0.11.28, exit 2), and after one update the inactive
    slot always is one.  Every fake in this file returned 0 for `venv`
    regardless, so the suite could not see it.
    """
    source = _staging_fixture(tmp_path)
    run, calls = fake_uv(tmp_path)
    monkeypatch.setattr(updates.subprocess, "run", run)

    first = updates.Candidate("a" * 40, "first update", "public-head")
    updates.stage_inactive_slot(tmp_path, source, first, uv_executable="uv.exe")
    assert (tmp_path / "env-b" / "pyvenv.cfg").exists()

    # Exactly the state a machine is in when its second update arrives.
    (tmp_path / updates.PENDING_SLOT_NAME).unlink()
    calls.clear()
    second = updates.Candidate("b" * 40, "second update", "public-head")
    updates.stage_inactive_slot(tmp_path, source, second, uv_executable="uv.exe")

    venv = next(call for call in calls if call[1] == "venv")
    assert "--clear" in venv, venv
    assert (tmp_path / updates.PENDING_SLOT_NAME).read_text(encoding="ascii") == "b\n"
    state = updates.load_state(tmp_path / updates.STATE_NAME)
    assert "build_error" not in state
    assert updates.read_slot_marker(
        executable=tmp_path / "env-b" / "Scripts" / "python.exe"
    )["commit"] == second.sha


def test_build_failure_records_which_command_failed_and_why(tmp_path, monkeypatch):
    """A rig that reports only "could not be built" costs another trip."""
    source = _staging_fixture(tmp_path)

    def refuse(command, **kwargs):
        return subprocess.CompletedProcess(command, 2, "", "error: no space left on device")

    monkeypatch.setattr(updates.subprocess, "run", refuse)
    with pytest.raises(updates.UpdateError, match="the update could not be built"):
        updates.stage_inactive_slot(
            tmp_path, source, updates.Candidate("c" * 40, "doomed", "public-head"),
            uv_executable="uv.exe",
        )
    detail = updates.load_state(tmp_path / updates.STATE_NAME)["build_error_detail"]
    assert detail.startswith("uv venv exit 2:")
    assert "no space left on device" in detail


def test_write_state_retries_a_replace_a_concurrent_reader_is_blocking(tmp_path, monkeypatch):
    """`[WinError 5] Access is denied` on os.replace killed 58e's second gate.

    Windows refuses to replace a file another process holds open, and every
    `GET /api/update` reads this one -- the browser polls it every 2s while
    staging is running, which is precisely when the staging job writes it most.
    """
    target = tmp_path / updates.STATE_NAME
    monkeypatch.setattr(updates.time, "sleep", lambda seconds: None)
    real_replace = os.replace
    attempts = []

    def flaky(source, destination):
        attempts.append(destination)
        if len(attempts) < 4:
            raise PermissionError(5, "Access is denied")
        return real_replace(source, destination)

    monkeypatch.setattr(updates.os, "replace", flaky)
    updates.write_state({"provenance": "clone"}, target)
    assert len(attempts) == 4
    assert updates.load_state(target)["provenance"] == "clone"


def test_write_state_still_raises_when_the_replace_never_succeeds(tmp_path, monkeypatch):
    monkeypatch.setattr(updates.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(updates.os, "replace", lambda *a: (_ for _ in ()).throw(
        PermissionError(5, "Access is denied")))
    with pytest.raises(PermissionError):
        updates.write_state({"provenance": "clone"}, tmp_path / updates.STATE_NAME)
    assert not list(tmp_path.glob(".*"))

def test_slot_marker_deliberately_accepts_unknown_for_public_zip(tmp_path):
    exe = tmp_path / "env-a" / "Scripts" / "python.exe"
    updates.write_slot_marker("unknown", 1, executable=exe)
    assert updates.read_slot_marker(executable=exe)["commit"] == "unknown"


def test_installer_provenance_degrades_visibly_when_git_is_unavailable(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(
        updates, "clone_provenance",
        lambda *args, **kwargs: (_ for _ in ()).throw(updates.UpdateError("Git was not found")),
    )
    state, note = updates.installer_provenance(tmp_path, "d" * 40)
    assert state["provenance"] == "public-head"
    assert state["installed_commit"] == "d" * 40
    assert "Git was not found" in note
    assert "updates will follow public head" in note


def test_interval_jitter_and_cached_failure_suppress_retry(tmp_path, monkeypatch):
    path = tmp_path / updates.STATE_NAME
    updates.write_state(updates.public_provenance(), path)
    monkeypatch.setattr(sys, "platform", "win32")
    opener = SequenceOpener(http_error("https://api.github.com/x", 404))
    updates.check_for_update(state_file=path, opener=opener, now=10, jitter=lambda a, b: 123)
    state = updates.load_state(path)
    assert state["next_check"] == 10 + updates.CHECK_INTERVAL_SECONDS + 123
    assert updates.check_for_update(state_file=path, opener=opener, now=11) is None
    assert len(opener.urls) == 1


def test_opt_out_flag_and_environment_make_no_attempt(tmp_path, monkeypatch):
    path = tmp_path / updates.STATE_NAME
    updates.write_state(updates.public_provenance(), path)
    monkeypatch.setattr(sys, "platform", "win32")
    opener = SequenceOpener(Response(api_body()), Response(api_body()))
    assert updates.check_for_update(state_file=path, no_update_check=True, opener=opener, now=1) is None
    monkeypatch.setenv("MICROCLAW_UPDATE_CHECK", "0")
    assert updates.check_for_update(state_file=path, opener=opener, now=2) is None
    assert "last_attempt" not in updates.load_state(path)
    assert opener.urls == []


def test_update_facility_is_not_an_agent_tool_or_schema():
    from microclaw.tools import TOOL_REGISTRY
    from microclaw.tools_schema import TOOLS
    names = set(TOOL_REGISTRY)
    schema_names = {item["name"] for item in TOOLS}
    assert names == schema_names
    assert not any("update" in name for name in names)


def test_top_level_parser_defines_no_update_check_beside_safety_config():
    source = (Path(__file__).parents[1] / "microclaw" / "__main__.py").read_text(encoding="utf-8")
    assert source.index('"--safety-config"') < source.index('"--no-update-check"') < source.index("sub = parser.add_subparsers")


def test_restart_request_is_consumed_only_by_matching_child(tmp_path):
    nonce = "child_nonce_123456"
    assert updates.consume_restart_request(tmp_path, nonce) is False
    updates.write_restart_request(tmp_path, "different_nonce_1234")
    assert updates.consume_restart_request(tmp_path, nonce) is False
    assert not (tmp_path / updates.RESTART_REQUEST_NAME).exists()
    updates.write_restart_request(tmp_path, nonce)
    assert updates.consume_restart_request(tmp_path, nonce) is True
    assert updates.consume_restart_request(tmp_path, nonce) is False


def test_fresh_launch_removes_stale_restart_request(tmp_path):
    stale = tmp_path / updates.RESTART_REQUEST_NAME
    stale.write_text("stale_nonce_123456\n", encoding="ascii")
    updates.fresh_launch(tmp_path, "a", nonce="fresh_nonce_123456")
    assert not stale.exists()


def test_activation_and_rollback_reconcile_commit_from_slot_marker(tmp_path):
    old, new = "a" * 40, "b" * 40
    updates.write_state(updates.public_provenance(old), tmp_path / updates.STATE_NAME)
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("b\n", encoding="ascii")
    updates.write_slot_marker(old, 1, executable=tmp_path / "env-a" / "Scripts" / "python.exe")
    updates.write_slot_marker(new, 1, executable=tmp_path / "env-b" / "Scripts" / "python.exe")
    assert updates.activate_pending(tmp_path, 1) == ("b", "a")
    assert updates.load_state(tmp_path / updates.STATE_NAME)["installed_commit"] == new
    updates.rollback_slot(tmp_path, "b", "a")
    assert updates.load_state(tmp_path / updates.STATE_NAME)["installed_commit"] == old


def test_unknown_slot_marker_does_not_replace_arranged_installed_commit(tmp_path):
    arranged = "c" * 40
    updates.write_state(updates.public_provenance(arranged), tmp_path / updates.STATE_NAME)
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("b\n", encoding="ascii")
    updates.write_slot_marker("unknown", 1, executable=tmp_path / "env-b" / "Scripts" / "python.exe")
    updates.activate_pending(tmp_path, 1)
    assert updates.load_state(tmp_path / updates.STATE_NAME)["installed_commit"] == arranged


def test_malformed_marker_commit_does_not_block_pending_activation(tmp_path):
    old = "a" * 40
    updates.write_state(updates.public_provenance(old), tmp_path / updates.STATE_NAME)
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("b\n", encoding="ascii")
    marker = updates.slot_marker_path(tmp_path / "env-b" / "Scripts" / "python.exe")
    marker.parent.mkdir(parents=True)
    marker.write_text(
        json.dumps({"commit": "malformed", "required_launcher_protocol": 1}),
        encoding="utf-8",
    )
    assert updates.activate_pending(tmp_path, 1) == ("b", "a")
    assert (tmp_path / updates.ACTIVE_SLOT_NAME).read_text(encoding="ascii").strip() == "b"
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()
    assert updates.load_state(tmp_path / updates.STATE_NAME)["installed_commit"] == old


def test_reconciliation_write_failure_does_not_block_rollback_report(tmp_path, monkeypatch):
    updates.write_state(updates.public_provenance("b" * 40), tmp_path / updates.STATE_NAME)
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("b\n", encoding="ascii")
    updates.write_slot_marker(
        "a" * 40, 1, executable=tmp_path / "env-a" / "Scripts" / "python.exe",
    )
    monkeypatch.setattr(updates, "write_state", lambda *a, **k: (_ for _ in ()).throw(OSError("locked")))
    assert updates.rollback_slot(tmp_path, "b", "a") == "a"
    assert (tmp_path / updates.ACTIVE_SLOT_NAME).read_text(encoding="ascii").strip() == "a"
    assert "rolled back" in (tmp_path / updates.ROLLBACK_NAME).read_text(encoding="utf-8")


def test_terminal_notice_reads_cached_candidate_and_public_404(tmp_path):
    path = tmp_path / updates.STATE_NAME
    candidate = updates.Candidate("a" * 40, "Useful change", "public-head")
    state = updates.public_provenance()
    state["last_success"] = {"candidate": candidate.__dict__}
    updates.write_state(state, path)
    assert updates.terminal_update_notice(state_file=path) == (
        "A newer Microclaw commit is available: aaaaaaa — Useful change.", candidate,
    )
    state.pop("last_success")
    state["last_error"] = "repository is not public (404)"
    updates.write_state(state, path)
    assert updates.terminal_update_notice(state_file=path) == (
        "Automatic updates become available when the repository is public.", None,
    )


def test_terminal_notice_unmanaged_install_is_silent_and_untouched(tmp_path):
    path = tmp_path / updates.STATE_NAME
    assert updates.terminal_update_notice(state_file=path) == (None, None)
    assert not path.exists()


def test_start_due_check_is_shared_nonblocking_opt_out_boundary(monkeypatch):
    started = []
    monkeypatch.setattr(updates, "check_for_update", lambda **kwargs: started.append(kwargs))
    thread = updates.start_due_check(False)
    thread.join(timeout=1)
    assert started == [{"no_update_check": False}]
    assert updates.start_due_check(True) is None


def test_stage_cached_candidate_uses_shared_materialize_and_slot_builder(tmp_path, monkeypatch):
    path = tmp_path / updates.STATE_NAME
    updates.write_state(updates.public_provenance(), path)
    monkeypatch.setattr(updates, "state_path", lambda: path)
    calls = []
    monkeypatch.setattr(
        updates, "materialize_public",
        lambda state, candidate, source: calls.append(("materialize", candidate.sha)) or source.mkdir(),
    )
    monkeypatch.setattr(updates.shutil, "which", lambda name, **kw: "uv.exe")
    monkeypatch.setattr(
        updates, "stage_inactive_slot",
        lambda root, source, candidate, **kwargs: calls.append(
            ("stage", root, candidate.sha, kwargs["config_path"])
        ) or (root / "env-b"),
    )
    candidate = updates.Candidate("a" * 40, "Useful", "public-head")
    config = tmp_path / "safety.yaml"
    assert updates.stage_cached_candidate(candidate, config_path=config) == tmp_path / "env-b"
    assert calls == [
        ("materialize", candidate.sha),
        ("stage", tmp_path, candidate.sha, config),
    ]
    assert list((tmp_path / "downloads").iterdir()) == []


def test_terminal_notice_does_not_offer_the_commit_already_installed(tmp_path):
    """The cached candidate outlives the update that consumed it.

    `last_success` is written only by `check_for_update`, which is due once a
    day, so for the whole interval after a successful update the state file
    still names the commit that is now running.  Offering it back is what made
    the demo machines report an update immediately after installing that exact
    update, and then loop: staging it rebuilds the other slot at the same SHA.
    """
    path = tmp_path / updates.STATE_NAME
    installed = "b" * 40
    state = updates.public_provenance(installed)
    state["last_success"] = {
        "candidate": updates.Candidate(installed, "The commit now running", "clone").__dict__,
    }
    updates.write_state(state, path)
    assert updates.terminal_update_notice(state_file=path) == (None, None)


def test_activation_invalidates_the_cached_candidate_and_the_check_interval(tmp_path):
    """Activating a slot makes the check that produced the cache obsolete."""
    old, new = "a" * 40, "b" * 40
    state = updates.public_provenance(old)
    state["last_attempt"] = 10.0
    state["next_check"] = 10.0 + updates.CHECK_INTERVAL_SECONDS
    state["last_success"] = {
        "checked_at": 10.0,
        "candidate": updates.Candidate(new, "Newer main", "clone").__dict__,
    }
    state["staging"] = {"status": "staged", "commit": new}
    updates.write_state(state, tmp_path / updates.STATE_NAME)
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("a\n", encoding="ascii")
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("b\n", encoding="ascii")
    updates.write_slot_marker(old, 1, executable=tmp_path / "env-a" / "Scripts" / "python.exe")
    updates.write_slot_marker(new, 1, executable=tmp_path / "env-b" / "Scripts" / "python.exe")

    assert updates.activate_pending(tmp_path, 1) == ("b", "a")

    after = updates.load_state(tmp_path / updates.STATE_NAME)
    assert after["installed_commit"] == new
    assert after["last_success"]["candidate"] is None
    assert "staging" not in after
    # The interval was measured against the previous install; the next launch
    # must be free to discover whatever main holds now.
    assert "next_check" not in after


def test_retract_pending_slot_removes_and_reports_it(tmp_path):
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("a\n", encoding="ascii")
    assert updates.retract_pending_slot(tmp_path) == "a"
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()
    assert updates.retract_pending_slot(tmp_path) is None


def test_retract_pending_slot_removes_an_unreadable_selector(tmp_path):
    """A pending selector nobody can parse is not a pending update."""
    (tmp_path / updates.PENDING_SLOT_NAME).write_bytes(b"\xff\xfe not ascii")
    assert updates.retract_pending_slot(tmp_path) is None
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()


def test_reinstalling_over_a_staged_slot_is_not_undone_by_the_next_launch(tmp_path):
    """The M5 state of 2026-08-28: active=b with pending=a left standing.

    `install.bat` builds the active slot and writes its commit.  Without the
    retraction the next launch activates the staged slot instead and
    `_reconcile_installed_commit` overwrites the installer's record from *that*
    slot's marker -- so the reinstall is discarded and the machine runs the
    commit it was reinstalled to escape.  Reinstalling is the documented
    recovery path from a broken update.
    """
    old, reinstalled = "d" * 40, "3" * 40
    (tmp_path / updates.ACTIVE_SLOT_NAME).write_text("b\n", encoding="ascii")
    (tmp_path / updates.PENDING_SLOT_NAME).write_text("a\n", encoding="ascii")
    updates.write_slot_marker(old, 1, executable=tmp_path / "env-a" / "Scripts" / "python.exe")

    # What install.bat's :write_managed does, in its order.
    discarded = updates.retract_pending_slot(tmp_path)
    updates.write_state(updates.public_provenance(reinstalled), tmp_path / updates.STATE_NAME)
    updates.write_slot_marker(
        reinstalled, 1, executable=tmp_path / "env-b" / "Scripts" / "python.exe",
    )
    assert discarded == "a"

    assert updates.activate_pending(tmp_path, 1) == ("b", None)
    assert (tmp_path / updates.ACTIVE_SLOT_NAME).read_text(encoding="ascii").strip() == "b"
    assert updates.load_state(tmp_path / updates.STATE_NAME)["installed_commit"] == reinstalled


def test_terminal_notice_carries_a_fetch_warning(tmp_path):
    path = tmp_path / updates.STATE_NAME
    state = updates.public_provenance()
    state["last_success"] = {"candidate": updates.Candidate(
        "a" * 40, "Useful change", "clone",
        warning="Open GitHub Desktop, Fetch origin, then Check again.",
    ).__dict__}
    updates.write_state(state, path)
    notice, _ = updates.terminal_update_notice(state_file=path)
    assert notice == (
        "A newer Microclaw commit is available: aaaaaaa — Useful change. "
        "Open GitHub Desktop, Fetch origin, then Check again."
    )


@pytest.mark.parametrize("platform,path_found,fallback,expected", [
    ("linux", "controlled-uv", False, "controlled-uv"),
    ("win32", None, True, "fallback"),
    ("win32", None, False, None),
    ("linux", None, True, None),
])
def test_locate_uv_controlled(monkeypatch, tmp_path, platform, path_found, fallback, expected):
    search = tmp_path / "path"
    search.mkdir()
    if path_found:
        executable = search / ("uv.exe" if os.name == "nt" else "uv")
        executable.write_text("fixture", encoding="utf-8")
        executable.chmod(0o755)
    candidate = tmp_path / ".local" / "bin" / "uv.exe"
    if fallback:
        candidate.parent.mkdir(parents=True)
        candidate.write_text("fixture", encoding="utf-8")
    if expected is None:
        with pytest.raises(updates.UpdateError, match="uv was not found"):
            updates.locate_uv(path=str(search), user_profile=tmp_path, platform=platform)
    else:
        # Compare as paths, not strings: shutil.which resolves through PATHEXT
        # and returns "uv.EXE" on Windows for a file created as "uv.exe".
        # WindowsPath equality is case-insensitive and PosixPath's is not, which
        # is the right rule on each platform.
        found = updates.locate_uv(path=str(search), user_profile=tmp_path, platform=platform)
        assert Path(found) == (candidate if expected == "fallback" else executable)


@pytest.fixture
def extension_stage(tmp_path, monkeypatch):
    from microclaw import extensions as ext
    source = _staging_fixture(tmp_path)
    monkeypatch.setattr(ext, "user_data_dir", lambda: tmp_path / "data")
    ext.record("ilastik", ["h5py>=3.10"])
    candidate = updates.Candidate("e" * 40, "extensions", "public-head")
    state = updates.load_state(tmp_path / updates.STATE_NAME)
    state["next_check"] = 100
    updates.write_state(state, tmp_path / updates.STATE_NAME)
    return source, candidate, ext


def test_staging_carries_recorded_extras(extension_stage, tmp_path, monkeypatch):
    source, candidate, ext = extension_stage
    run, calls = fake_uv(tmp_path)
    monkeypatch.setattr(updates.subprocess, "run", run)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
    assert [c[-1] for c in calls if c[1] == "pip"] == [f"{source}[serve,mcp,ilastik]"]


def test_extras_failure_still_stages(extension_stage, tmp_path, monkeypatch):
    source, candidate, ext = extension_stage
    run, calls = fake_uv(tmp_path, fail_extras=True)
    monkeypatch.setattr(updates.subprocess, "run", run)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
    assert (tmp_path / updates.PENDING_SLOT_NAME).read_text(encoding="utf-8").strip() == "b"
    assert any("-c" in c for c in calls)
    error = ext._records().get("errors", {}).get("ilastik")
    assert error, "extras failure was not recorded"
    assert candidate.sha in error
    assert "combined" in error and "ilastik" in error
    assert "No solution found" in error and "fixture conflict" in error
    assert "discarded prefix" not in error
    assert len(error) < 2400
    assert [c[-1] for c in calls if c[1] == "pip"] == [
        f"{source}[serve,mcp,ilastik]", f"{source}[serve,mcp]"]


def test_extras_failure_does_not_poison_commit(extension_stage, tmp_path, monkeypatch):
    source, candidate, ext = extension_stage
    run, calls = fake_uv(tmp_path, fail_extras=True)
    monkeypatch.setattr(updates.subprocess, "run", run)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
    state = json.loads((tmp_path / updates.STATE_NAME).read_text(encoding="utf-8"))
    assert "build_failed_commit" not in state
    assert "build_error" not in state and "build_error_detail" not in state
    assert any(c[-1] == f"{source}[serve,mcp,ilastik]" for c in calls), "extras failure was never exercised"
    calls.clear()
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=11)
    assert calls
    assert "build_failed_commit" not in json.loads((tmp_path / updates.STATE_NAME).read_text(encoding="utf-8"))


def test_extras_success_clears_previous_error(extension_stage, tmp_path, monkeypatch):
    source, candidate, ext = extension_stage
    ext.record("ilastik", [], error="previous extras failure")
    before = ext._records()["installed"]
    run, _ = fake_uv(tmp_path)
    monkeypatch.setattr(updates.subprocess, "run", run)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
    assert "ilastik" not in ext._records().get("errors", {})
    assert ext._records()["installed"] == before


@pytest.mark.parametrize("broken", ["malformed", "shape", "errors-shape", "unreadable"])
def test_staging_survives_bad_extension_record(extension_stage, tmp_path, monkeypatch, broken):
    source, candidate, ext = extension_stage
    path = ext.user_data_dir() / "extensions.json"
    path.unlink()
    if broken == "unreadable":
        path.mkdir()  # read_text raises OSError on all platforms, without chmod assumptions.
    else:
        path.write_text({"malformed": "{", "shape": '{"installed": []}',
                         "errors-shape": '{"installed": {"ilastik": {}}, "errors": []}'}[broken], encoding="utf-8")
    run, calls = fake_uv(tmp_path)
    monkeypatch.setattr(updates.subprocess, "run", run)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
    assert [c[-1] for c in calls if c[1] == "pip"] == [f"{source}[serve,mcp]"]
    assert (tmp_path / updates.PENDING_SLOT_NAME).read_text(encoding="utf-8").strip() == "b"


def test_staging_filters_and_sorts_extras_and_keeps_smoke_bounded(extension_stage, tmp_path, monkeypatch):
    source, candidate, ext = extension_stage
    monkeypatch.setattr(ext, "EXTENSIONS", {"zeta": "", "ilastik": "", "alpha": ""})
    for name in ["zeta", "obsolete", "alpha"]:
        ext.record(name, [])
    run, calls = fake_uv(tmp_path)
    monkeypatch.setattr(updates.subprocess, "run", run)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
    assert [c[-1] for c in calls if c[1] == "pip"] == [f"{source}[serve,mcp,alpha,ilastik,zeta]"]
    assert [c[-1] for c in calls if "-c" in c] == [
        "import microclaw, microclaw.webserve, uvicorn, microclaw.mcp_server, mcp",
    ]


@pytest.mark.parametrize("failure", ["venv", "serve"])
def test_extensions_do_not_hide_base_build_failure(extension_stage, tmp_path, monkeypatch, failure):
    source, candidate, ext = extension_stage
    run, calls = fake_uv(tmp_path, fail_extras=True,
                         fail_venv=failure == "venv", fail_serve=failure == "serve")
    monkeypatch.setattr(updates.subprocess, "run", run)
    with pytest.raises(updates.UpdateError, match="could not be built"):
        updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
    assert updates.load_state(tmp_path / updates.STATE_NAME)["build_failed_commit"] == candidate.sha
    assert not (tmp_path / updates.PENDING_SLOT_NAME).exists()
    assert not ext._records().get("errors")
    if failure == "venv":
        assert len(calls) == 1


def test_combined_failure_is_attributed_to_each_extra(extension_stage, tmp_path, monkeypatch):
    source, candidate, ext = extension_stage
    monkeypatch.setattr(ext, "EXTENSIONS", {"ilastik": "", "other": ""})
    ext.record("other", [])
    run, _ = fake_uv(tmp_path, fail_extras=True)
    monkeypatch.setattr(updates.subprocess, "run", run)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
    errors = ext._records()["errors"]
    assert errors["ilastik"] == errors["other"]
    assert "combined" in errors["other"]


@pytest.mark.parametrize("failure", [False, True])
def test_extension_record_write_failure_cannot_break_staging(extension_stage, tmp_path, monkeypatch, failure):
    source, candidate, ext = extension_stage
    run, _ = fake_uv(tmp_path, fail_extras=failure)
    monkeypatch.setattr(updates.subprocess, "run", run)
    def denied(*args, **kwargs):
        raise PermissionError("extension record is read-only")
    monkeypatch.setattr(ext, "record", denied)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
    assert (tmp_path / updates.PENDING_SLOT_NAME).read_text(encoding="utf-8").strip() == "b"


def test_extras_failure_is_discarded_before_state_writes(extension_stage, tmp_path, monkeypatch):
    source, candidate, ext = extension_stage
    run, _ = fake_uv(tmp_path, fail_extras=True)
    initial = (tmp_path / updates.STATE_NAME).read_bytes()
    def observe(command, **kwargs):
        if command[-1] == f"{source}[serve,mcp]":
            assert (tmp_path / updates.STATE_NAME).read_bytes() == initial
            assert not ext._records().get("errors")
        return run(command, **kwargs)
    monkeypatch.setattr(updates.subprocess, "run", observe)
    updates.stage_inactive_slot(tmp_path, source, candidate, uv_executable="uv.exe", now=10)
