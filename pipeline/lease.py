"""Who runs the loop: GitHub Actions or the Oracle server. Built 30 Nov 2026; roles made switchable 9 Dec 2026.

config `server.primary` names the main host ('github' by default since 9 Dec: SBP, Business Recorder and The News
answer the Oracle server with 403, so it only covers while GitHub is stopped). The PRIMARY renews a lease (file
lease.json on the branch 'lease': {"host": <primary>, "t": epoch}) every 2 minutes. The STANDBY checks it before
every pass (the text below was written for primary = oracle; with primary = github read the roles the other way):
  - lease fresh (renewed within LEASE_SECONDS) -> STANDBY: no passes, no Telegram polling, no posts; it only
    watches, so the chain of GitHub jobs stays ready.
  - lease stale -> TAKEOVER: GitHub restores the newest state from the 'state' branch (the server backs it up every
    5 minutes), tells the owner, and runs the normal loop.
  - server back while GitHub runs -> GitHub saves, pushes its state with a '_yield' stamp and returns to standby.
The server, when it starts while GitHub has been running (state branch saved by 'github' within 15 minutes),
renews the lease first and waits until that '_yield' stamp appears (at most 12 minutes), then takes GitHub's
state and starts. So the two never post at the same time, and neither loses what the other already sent.
Without a lease branch (server never set up) GitHub simply runs as before.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import time

from .common import ROOT, http, log

LEASE_SECONDS = 600
BRANCH = "lease"
_PRIMARY = {"host": "github"}


def host() -> str:
    return os.environ.get("PIPELINE_HOST", "github").strip() or "github"


def set_primary(cfg: dict | None) -> str:
    p = str(((cfg or {}).get("server") or {}).get("primary") or "github").strip().lower()
    _PRIMARY["host"] = p if p in ("github", "oracle") else "github"
    return _PRIMARY["host"]


def primary() -> str:
    return _PRIMARY["host"]


def is_primary() -> bool:
    return host() == primary()


def _api() -> tuple[str, str] | None:
    token, repo = os.environ.get("GITHUB_TOKEN", "").strip(), os.environ.get("GITHUB_REPOSITORY", "").strip()
    return (token, repo) if token and repo else None


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"}


def read() -> dict | None:
    """The current lease, or None (no lease branch, no token, or GitHub not reachable)."""
    a = _api()
    if not a:
        return None
    token, repo = a
    try:
        r = http().get(f"https://api.github.com/repos/{repo}/contents/lease.json", params={"ref": BRANCH},
                       headers=_headers(token), timeout=(5, 10))
        if r.status_code != 200:
            return None
        return json.loads(base64.b64decode(r.json()["content"]))
    except Exception as e:  # noqa: BLE001
        log.warning("lease could not be read: %s", str(e)[:120])
        return None


def alive(lease: dict | None, who: str) -> bool:
    """True when `who` renewed the lease within LEASE_SECONDS."""
    return bool(lease and lease.get("host") == who and time.time() - float(lease.get("t", 0)) < LEASE_SECONDS)


def primary_alive(lease: dict | None = None) -> bool:
    return alive(lease if lease is not None else read(), primary())


def server_alive(lease: dict | None = None) -> bool:
    return alive(lease if lease is not None else read(), "oracle")


_LAST = {"t": 0.0}


def renew(force: bool = False) -> bool:
    """Primary host only: write {"host": <me>, "t": now} to the lease branch (at most every 2 minutes)."""
    if not is_primary() or (not force and time.time() - _LAST["t"] < 120):
        return False
    a = _api()
    if not a:
        return False
    token, repo = a
    url = f"https://api.github.com/repos/{repo}/contents/lease.json"
    body = {"message": "lease", "branch": BRANCH,
            "content": base64.b64encode(json.dumps({"host": host(), "t": int(time.time())}).encode()).decode()}
    try:
        cur = http().get(url, params={"ref": BRANCH}, headers=_headers(token), timeout=(5, 10))
        if cur.status_code == 200:
            body["sha"] = cur.json()["sha"]
        elif cur.status_code == 404 and not _branch_exists(token, repo):
            _create_branch(token, repo)
        r = http().put(url, json=body, headers=_headers(token), timeout=(5, 15))
        ok = r.status_code in (200, 201)
        if ok:
            _LAST["t"] = time.time()
        else:
            log.warning("lease not renewed: HTTP %s", r.status_code)
        return ok
    except Exception as e:  # noqa: BLE001
        log.warning("lease not renewed: %s", str(e)[:120])
        return False


def _branch_exists(token: str, repo: str) -> bool:
    r = http().get(f"https://api.github.com/repos/{repo}/branches/{BRANCH}", headers=_headers(token), timeout=(5, 10))
    return r.status_code == 200


def _create_branch(token: str, repo: str) -> None:
    """The lease branch starts from main's latest commit (only lease.json is ever written to it)."""
    h = _headers(token)
    sha = http().get(f"https://api.github.com/repos/{repo}/git/ref/heads/main", headers=h, timeout=(5, 10)).json()["object"]["sha"]
    http().post(f"https://api.github.com/repos/{repo}/git/refs", json={"ref": f"refs/heads/{BRANCH}", "sha": sha},
                headers=h, timeout=(5, 10))


# ---------------------------------------------------------------- the state branch
def branch_state() -> dict | None:
    """The 'state' branch copy (as backed up by whichever host ran last)."""
    a = _api()
    if not a:
        return None
    token, repo = a
    try:
        r = http().get(f"https://api.github.com/repos/{repo}/contents/state.json", params={"ref": "state"},
                       headers={**_headers(token), "Accept": "application/vnd.github.raw"}, timeout=(5, 60))
        return r.json() if r.status_code == 200 else None
    except Exception as e:  # noqa: BLE001
        log.warning("state branch could not be read: %s", str(e)[:120])
        return None


def take_newer_state() -> bool:
    """Replace the local state with the branch copy when the branch is newer. True if replaced."""
    b = branch_state()
    p = ROOT / "state" / "state.json"
    try:
        local = json.loads(p.read_text(encoding="utf-8")).get("_saved", 0) if p.exists() else -1
    except (OSError, ValueError):
        local = -1
    if not b or b.get("_saved", 0) <= local:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(b, separators=(",", ":")), encoding="utf-8")
    tmp.replace(p)
    log.info("state: took the newer copy from the state branch (saved by %s)", b.get("_host", "github"))
    return True


def push_state() -> None:
    a = _api()
    if not a:
        return
    try:
        subprocess.run(["bash", str(ROOT / ".github" / "backup_state.sh"), a[1], a[0]], cwd=ROOT, timeout=120,
                       check=False, capture_output=True)
    except Exception as e:  # noqa: BLE001
        log.warning("state push failed: %s", str(e)[:120])


def wait_for_standby(max_wait: int = 720) -> None:
    """Primary start: if the standby host has been running (it took over while the primary was away), claim the
    lease, wait for it to yield, then continue from its state."""
    b = branch_state() or {}
    if b.get("_host", "github") == host() or time.time() - b.get("_saved", 0) > 900:
        take_newer_state()
        return
    renew(force=True)
    claimed = time.time()
    log.info("%s: %s is running; lease claimed, waiting for it to hand back", host(), b.get("_host"))
    from .common import heartbeat
    while time.time() - claimed < max_wait:
        heartbeat()
        time.sleep(30)
        renew()
        b = branch_state() or {}
        if b.get("_yield", 0) >= claimed - 60:
            break
    take_newer_state()


server_wait_for_github = wait_for_standby  # old name


# ---------------------------------------------------------------- standby check-in (proof the backup is alive)
_PING = {"t": 0.0}
PING_EVERY = 1800  # the standby writes standby.json every 30 minutes


def standby_ping(force: bool = False) -> bool:
    """Standby host only: write {"host", "t"} to standby.json on the lease branch, so the primary (and the owner)
    can see the backup is alive while it does nothing else. Never the primary; at most every 30 minutes."""
    if is_primary() or (not force and time.time() - _PING["t"] < PING_EVERY):
        return False
    a = _api()
    if not a:
        return False
    token, repo = a
    url = f"https://api.github.com/repos/{repo}/contents/standby.json"
    body = {"message": "standby", "branch": BRANCH,
            "content": base64.b64encode(json.dumps({"host": host(), "t": int(time.time())}).encode()).decode()}
    try:
        cur = http().get(url, params={"ref": BRANCH}, headers=_headers(token), timeout=(5, 10))
        if cur.status_code == 200:
            body["sha"] = cur.json()["sha"]
        r = http().put(url, json=body, headers=_headers(token), timeout=(5, 15))
        ok = r.status_code in (200, 201)
        _PING["t"] = time.time()  # also after a failure: try again in 30 minutes, not every pass
        if not ok:
            log.warning("standby check-in not written: HTTP %s", r.status_code)
        return ok
    except Exception as e:  # noqa: BLE001
        _PING["t"] = time.time()
        log.warning("standby check-in not written: %s", str(e)[:120])
        return False


def standby_seen() -> dict | None:
    """The standby's last check-in {"host", "t"} (None: never checked in, no token, or GitHub not reachable)."""
    a = _api()
    if not a:
        return None
    token, repo = a
    try:
        r = http().get(f"https://api.github.com/repos/{repo}/contents/standby.json", params={"ref": BRANCH},
                       headers=_headers(token), timeout=(5, 10))
        if r.status_code != 200:
            return {"missing": True} if r.status_code == 404 else None
        return json.loads(base64.b64decode(r.json()["content"]))
    except Exception:  # noqa: BLE001
        return None


def backup_line(now_ts: float | None = None) -> str | None:
    """One plain line about the backup server for the owner, or None when there is nothing to say / no data."""
    seen = standby_seen()
    if seen is None:
        return None
    if seen.get("missing"):
        return "Backup server (Oracle): has never checked in. Either it is off, or it has not loaded the new code yet."
    age = ((now_ts or time.time()) - float(seen.get("t") or 0)) / 3600
    name = {"oracle": "Oracle"}.get(seen.get("host"), seen.get("host") or "?")
    if age <= 1.5:
        return f"Backup server ({name}): alive, standing by (checked in {int(age * 60)} min ago)."
    return f"Backup server ({name}): SILENT for {age:.1f} hours. If GitHub stops, nothing takes over."
