# bzu-course-catalog

Birzeit University's course schedules as JSON: every course, section, instructor, room and weekly meeting, scraped once a day from Ritaj's public [Course Browser](https://ritaj.birzeit.edu/hemis/courses?bu=182&mode=CB&lang=en). No login is used.

It feeds the ECE schedule view on [birzeit.me](https://birzeit.me) and the all-departments schedule browser.

## The data

| Path | Contents |
|:--|:--|
| `data/<term>/rooms.json` | Every department's meetings grouped by room, as `[code, section, instructor, day, start, end]`. Rooms are shared across departments, so one department's files alone would show a busy room as free |
| `data/index.json` | The semesters Ritaj offers (`available_terms`), the ones scraped (`published_terms`), when Ritaj was last checked (`checked_at`), for each semester: name, counts, prefixes, when its data last changed (`updated_at`) and its teaching and exam dates from Ritaj's academic calendar (`calendar`: `teaching_starts`, `teaching_ends`, `exams_start`, `exams_end`); and the semester in progress (`current`) |
| `data/calendar.json` | Every event on Ritaj's [academic calendar](https://ritaj.birzeit.edu/be1/en/academic/academic-calendar/public-academic-calendar) for the academic years scraped, newest first: `years["2026/2027"]` has its `source` and `events`. Each event has a `date` (and an `end` for a holiday over several days), a `kind` (`term`, `exams`, `deadline`, `holiday`, `swap` for a day that follows another weekday's timetable, `remote` for teaching online, `staff`, `ceremony` or `other`), an English `title`, Ritaj's Arabic text as `ar`, the semester's `term` code when the event names one, and `expected: true` for dates Ritaj gives as expected. An event the parser doesn't recognise has `title: null`. A year Ritaj can't serve keeps its last events; the file is rewritten only when they change |
| `data/departments.json` | Ritaj's faculties and departments, from its [unit tree](https://ritaj.birzeit.edu/hemis/bu/hierarchy?mode=CB&lang=en): each department's programs (`level`, `name`) and their course `prefix`. Programs that sit straight under a faculty are in the faculty's `programs`; general university courses (UNIV) in the top-level `programs`. Rewritten only when the tree changes |
| `data/<term>.json` | One semester, e.g. `data/1261.json`: every course with its sections and meetings |
| `data/<term>/<PREFIX>.json` | The same, one file per course prefix, e.g. `data/1261/ENCS.json` for a small static site |

Read them straight from GitHub, for example:

```
https://raw.githubusercontent.com/mabushelbaia/bzu-course-catalog/main/data/index.json
https://raw.githubusercontent.com/mabushelbaia/bzu-course-catalog/main/data/1261/ENCS.json
```

A course looks like this (`capacity` is `null` when Ritaj shows enrolment only):

```json
{
 "code": "ENCS3320", "prefix": "ENCS", "name": "COMPUTER NETWORKS",
 "sections": [
  {
   "type": "Lecture", "number": "1", "instructor": "…", "instructors": ["…"], "enrolled": 19, "capacity": null,
   "meetings": [{ "day": "M", "start": "10:00", "end": "10:50", "room": "Masri109", "building": "Masri" }]
  }
 ]
}
```

`instructor` is Ritaj's cell as shown; co-taught sections list several people in it, split by commas. `instructors` has them one per entry, and the `instructors` counts in `index.json` count people, not pairings.

Days use Ritaj's letters: `S` Sat, `U` Sun, `M` Mon, `T` Tue, `W` Wed, `R` Thu. Times are 24-hour.

## How it works

- `bzu_catalog/fetch.py` asks a [Byparr](https://github.com/ThePhaseless/Byparr) solver (same `POST /v1` API as FlareSolverr) for the page, since Ritaj is behind a Cloudflare Turnstile check. Upstream FlareSolverr's Selenium/undetected-chromedriver no longer passes it; Byparr's Camoufox does. `bu=182` returns the whole university in one page per semester.
- `bzu_catalog/parse.py` reads the page, and Ritaj's unit tree for `departments.json` (`python -m bzu_catalog departments saved-tree.html` parses a saved copy). It is ported from dept-ops' catalog importer.
- Ritaj lists semesters that aren't published yet; asking for one shows the current semester instead. The scraper notices and skips them, so "newest 3" means the newest 3 published semesters.
- A semester's files are rewritten only when its data changed. Every run stamps `checked_at` in `data/index.json`, so there is one small commit a day even when nothing changed: it shows the data is current, and it keeps GitHub from pausing the schedule (it pauses scheduled workflows in repos with 60 days of no activity). Before a semester replaces its published files, `bzu_catalog/check.py` looks for the shapes a broken parse takes: no courses where there were some, courses or sections down by half since the last run, or a column gone missing across the board (meeting times, rooms, instructors, enrolment, well-formed course codes). If any turn up, that semester keeps its last good files and the run fails, so GitHub emails the repo owner instead of the site showing a broken schedule.

`.github/workflows/scrape.yml` runs once a day between 08:00 and 10:00 Palestine time (triggered at 06:00 UTC with a random 0–20 minute delay, and on demand with optional semester codes): it starts Byparr as a service container, runs the parser tests, scrapes, and commits `data/` if anything changed. GitHub-hosted runner IPs can still be blocked by Cloudflare even with a modern browser solver; if that happens, set `PROXY_SERVER` (and optionally `PROXY_USERNAME` / `PROXY_PASSWORD`) repository secrets to give Byparr a residential or WARP proxy, or run the daily scrape from your own machine as below.

## Run it locally

You need [uv](https://docs.astral.sh/uv/) and Docker.

```sh
docker run -d --name byparr -p 8191:8191 ghcr.io/thephaseless/byparr:latest
uv run python -m bzu_catalog scrape --newest 3 --out data   # or --terms 1252 1251
uv run python -m bzu_catalog parse saved-page.html --out data  # no network
uv run --group dev pytest
```

`SOLVER_URL` (or `FLARESOLVERR_URL`, still accepted) points to the solver's `/v1` endpoint, default `http://localhost:8191/v1`. Other FlareSolverr-compatible drop-ins that work with this client: [Reclassified/FlareSolverr](https://github.com/Reclassified/FlareSolverr) (nodriver + real Chrome, optional paid CAPTCHA fallback), [Solverr](https://github.com/unseensnick/Solverr) (FlareSolverr + Camoufox engines), [NoFlare](https://github.com/bitbytelab/noflare) (nodriver). Upstream `flaresolverr/flaresolverr:latest` (v3.5.2) cannot pass Ritaj's Turnstile challenge.

### Daily run from your machine

If GitHub Actions' datacenter IP is blocked, `scripts/daily-scrape.sh` runs the scrape against your local Byparr and commits/pushes `data/`:

```sh
docker run -d --name byparr -p 8191:8191 --restart unless-stopped ghcr.io/thephaseless/byparr:latest
crontab -e
# 17 3 * * * /path/to/bzu-course-catalog/scripts/daily-scrape.sh >> /path/to/bzu-course-catalog/daily-scrape.log 2>&1
```

Make sure `uv` is on cron's `PATH` (on macOS add `PATH=/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin` at the top of the crontab). Remove the `schedule:` block from `.github/workflows/scrape.yml` if you use the local cron instead, so you don't get daily failure emails from GitHub; `workflow_dispatch` still works for manual runs.

## License

[MIT](LICENSE) © Mohammad Abu-Shelbaia. The schedule data belongs to Birzeit University.
