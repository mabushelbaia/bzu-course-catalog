"""Asks a FlareSolverr-compatible solver for a few Ritaj pages and says whether each one came back for real.

Exit code 0 when every page is real, 1 when any is blocked or unavailable. Uses only the standard
library so it runs without installing the project.
"""

import json
import os
import re
import sys
import urllib.request

# TRAWL is FlareSolverr-compatible; accept either env var name.
FLARESOLVERR_URL = os.environ.get("TRAWL_URL") or os.environ.get("FLARESOLVERR_URL", "http://localhost:8191/v1")
PAGES = {
    # Small page: Ritaj's front door
    "home": ("https://ritaj.birzeit.edu/", None),
    # The page the scraper needs (~3 MB, only summarised here)
    "courses": ("https://ritaj.birzeit.edu/hemis/courses?term=1262&bu=182&mode=CB&lang=en", "Course Browser"),
}
BAD = ("temporarily unavailable", "Just a moment", "Access denied", "Attention Required")


def solve(url: str) -> dict:
    body = json.dumps({"cmd": "request.get", "url": url, "maxTimeout": 90000}).encode()
    req = urllib.request.Request(FLARESOLVERR_URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=150) as r:
        return json.load(r)


def main() -> int:
    ok = True
    for name, (url, marker) in PAGES.items():
        try:
            data = solve(url)
        except Exception as e:  # noqa: BLE001 - any failure is the answer here
            print(f"{name}: FlareSolverr failed: {e!r}")
            ok = False
            continue
        sol = data.get("solution") or {}
        html = sol.get("response") or ""
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        title = " ".join(m.group(1).split()) if m else ""
        text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
        bad = next((b for b in BAD if b.lower() in html.lower()), None)
        real = sol.get("status") == 200 and not bad and (marker is None or marker in html) and len(html) > 2000
        ok &= real
        print(f"{name}: {'OK' if real else 'BLOCKED'}  http={sol.get('status')} length={len(html)} "
              f"title={title!r} final_url={sol.get('url')!r} message={data.get('message')!r}")
        if not real:
            print(f"  page text: {text[:300]!r}")
    print("Ritaj answers this machine normally." if ok else "Ritaj is not serving its real pages to this machine.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
