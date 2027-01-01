"""Fetches Ritaj's public Course Browser through a FlareSolverr-compatible solver (no login).

Ritaj sits behind a Cloudflare Turnstile check, so plain HTTP requests are blocked. Upstream
FlareSolverr no longer passes it; Byparr (ghcr.io/thephaseless/byparr) is a drop-in replacement
on the same POST /v1 API that runs Camoufox and does pass it.
"""

import os
import re
import time

import httpx

SOLVER_URL = os.environ.get("SOLVER_URL") or os.environ.get("FLARESOLVERR_URL", "http://localhost:8191/v1")
FLARESOLVERR_URL = SOLVER_URL  # backwards-compatible name
# bu=182 returns every course in the university (all faculties and departments).
COURSES_URL = "https://ritaj.birzeit.edu/hemis/courses?term={term}&bu=182&mode=CB&lang=en"


class FetchError(Exception):
    pass


def solver_ready() -> bool:
    """Byparr exposes GET /health; older FlareSolverr answers GET / or POST /v1 sessions.list."""
    base = SOLVER_URL.rsplit("/v1", 1)[0]
    for path in ("/health", "/"):
        try:
            r = httpx.get(base + path, timeout=10)
            if r.status_code == 200 and "msg" in r.json():
                return True
        except (httpx.HTTPError, ValueError):
            pass
    try:
        r = httpx.post(SOLVER_URL, json={"cmd": "sessions.list"}, timeout=10)
        return r.json().get("status") == "ok"
    except (httpx.HTTPError, ValueError):
        return False


def wait_for_flaresolverr(retries: int = 30, delay: float = 2.0) -> None:
    for attempt in range(retries):
        if solver_ready():
            return
        time.sleep(delay)
    raise FetchError(f"No FlareSolverr-compatible solver (Byparr recommended) answered at {SOLVER_URL}")


def page_title(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.S | re.I)
    return " ".join(m.group(1).split())[:80] if m else ""


# Ritaj sometimes serves a short-lived error or maintenance page with HTTP 200, so a miss is retried
# with a growing wait (about 5 minutes in all) before the run gives up.
BACKOFF = (10, 20, 40, 60, 90)


def fetch(url: str, attempts: int = len(BACKOFF) + 1, marker: str = "Course Browser") -> str:
    last = None
    for i in range(attempts):
        try:
            r = httpx.post(SOLVER_URL, json={"cmd": "request.get", "url": url, "maxTimeout": 90000}, timeout=150)
            data = r.json()
            sol = data.get("solution") or {}
            body = sol.get("response") or ""
            if data.get("status") == "ok" and sol.get("status") == 200 and marker in body:
                return body
            last = (f"status={data.get('status')} http={sol.get('status')} message={data.get('message')} "
                    f"title={page_title(body)!r} length={len(body)}"
                    # A short page is an error stub, not a catalog: show its start so a failure says why
                    + (f" body={' '.join(body.split())[:200]!r}" if len(body) < 2000 else ""))
        except (httpx.HTTPError, ValueError) as e:
            last = repr(e)
        if i < attempts - 1:
            wait = BACKOFF[min(i, len(BACKOFF) - 1)]
            print(f"  fetch attempt {i + 1}/{attempts} missed ({last}); retrying in {wait}s", flush=True)
            time.sleep(wait)
    raise FetchError(f"Could not fetch {url} after {attempts} attempts: {last}")


def fetch_term(term: str, attempts: int | None = None) -> tuple[str, str]:
    url = COURSES_URL.format(term=term)
    return url, fetch(url, **({"attempts": attempts} if attempts else {}))


def fetch_hierarchy() -> tuple[str, str]:
    """Ritaj's tree of faculties, departments and their programs."""
    from .parse import HIERARCHY_URL
    return HIERARCHY_URL, fetch(HIERARCHY_URL, marker="treeview_div")


def fetch_calendar(start: int, end: int) -> tuple[str, str]:
    """Ritaj's public academic calendar for one academic year, e.g. 2026/2027."""
    from .parse import CALENDAR_URL
    url = CALENDAR_URL.format(start=start, end=end)
    return url, fetch(url, marker=f"{start}/{end}")
