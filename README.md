# Fantasy Football League Hall of Fame

A static Next.js site for ESPN league 649410: Trophy Room (`/`), Brackets, All-Time, Draft & Waivers, Median standings and Records. Pages read JSON in `src/data/` at build time. A Python script pulls the league history from ESPN and regenerates that JSON; a scheduled GitHub Actions workflow runs it for the current season. The site itself needs no ESPN access and no environment variables.

## Setup

Requirements: Node 20 or later and Python 3.9 or later.

```bash
npm install
python3 -m venv .venv
.venv/bin/pip install -r scripts/requirements.txt
```

To run the ESPN script, copy `.env.example` to `.env` and fill it in. `.env` is gitignored; never commit it.

| Key | Meaning |
| --- | --- |
| `LEAGUE_ID` | ESPN league id (649410) |
| `ESPN_S2` | `espn_s2` cookie from a logged-in browser session on fantasy.espn.com |
| `SWID` | `SWID` cookie from the same session, including the braces |
| `START_YEAR` | First season to fetch (2015; ESPN has nothing for 2015, so it is skipped) |
| `END_YEAR` | Last season to fetch |
| `CURRENT_YEAR` | The season in progress; it is always refetched |

ESPN only serves past seasons with the two cookies, even for a public league. They expire after a while; if the script reports HTTP 401, copy fresh values from the browser.

## Pulling data from ESPN

```bash
.venv/bin/python scripts/fetch_espn_history.py --dry-run   # report what would change, write nothing
.venv/bin/python scripts/fetch_espn_history.py             # fetch and write src/data/*.json
```

The script loads `.env` itself. Options:

- `--year 2026` fetches one season; the other seasons are rebuilt from the cache.
- `--refresh` ignores the cache and refetches everything.
- `--dry-run` prints unmapped owners and discrepancies and writes nothing.
- `--current-only` refetches only `CURRENT_YEAR` and takes the other seasons from the committed JSON. This is what the weekly workflow runs (see Automatic updates). Do not combine it with `--year` or `--refresh`.

Responses are cached in `scripts/.cache/` (gitignored): `{year}.json` holds the season and `{year}_weekly.json` holds the per-week lineups and transactions used for waiver pickups (one request per NFL week). Past seasons never change, so normal reruns only refetch `CURRENT_YEAR`. Cookie values are redacted from responses before caching; ESPN returns the SWID as the cookie owner's member id.

During the season the GitHub workflow does this for you (see Automatic updates). To do it by hand, rerun the script and commit the changed `src/data/*.json` files. Files whose content did not change keep their `generated_at` timestamp, so a rerun with no new data leaves no git diff.

To check that no cookie value has leaked into the repository (prints file names only):

```bash
.venv/bin/python scripts/check_secrets.py
```

### Discrepancies

Payout sums that do not match the pot, ties, unresolved payout categories and unrecognized bracket shapes are printed and written to `.agents/tasks/hall-of-fame/discrepancies.md`. The script overwrites that file only if it still starts with its generated header; delete the file to let the script regenerate it.

## Automatic updates (GitHub Actions)

`.github/workflows/refresh-data.yml` refreshes the current season for you. It runs `scripts/fetch_espn_history.py --current-only`, and if `src/data/` changed it commits the files to `main` as `github-actions[bot]`. That push triggers the normal Vercel deploy. You do not need to run the script by hand during the season.

**Schedule:** Tuesday and Friday at 11:00 UTC (6:00 AM EST, 7:00 AM EDT). Tuesday picks up Sunday and Monday night results and the stat corrections that land overnight. Friday picks up Thursday night. GitHub may start scheduled runs a few minutes late. To change the days, edit the `cron` line in the workflow (cron times are always UTC).

**What `--current-only` does:** it refetches only `CURRENT_YEAR` (the season plus its per-week lineups and transactions) and takes every other season from the committed `src/data/*.json`. It then rebuilds all generated files, so the all-time files (managers, records, median all-time, draft awards, waiver gems) include the refreshed season. Past seasons stay byte-identical. `src/data/period_scores.json` holds the per-week points of two-week playoff games, so single-week records come out the same as in a full run; do not delete it. The mode never touches `owners_map.json` or the discrepancy report.

**Cookies are not needed.** ESPN serves the current season of this public league without `ESPN_S2` or `SWID`, so the workflow works without secrets. The cookies are only for past seasons, which the workflow never fetches.

**Each August,** change `CURRENT_YEAR` in the workflow's `env` block to the new season, and run the full script once locally for the new year. Until ESPN has data for the new year, runs skip cleanly.

**The run does nothing (exit 0, green) when** the current season is already final in `src/data`, ESPN has no data for it yet, or ESPN returns nothing new (no file changes, no commit).

### Run it manually

1. Open the repository on GitHub and go to the **Actions** tab.
2. Choose **Refresh data** in the left list.
3. Click **Run workflow**, pick `main`, and click **Run workflow** again.

A commit appears on `main` only if the data changed. Locally the same thing is `.venv/bin/python scripts/fetch_espn_history.py --current-only` (add `--dry-run` to write nothing).

### Optional secrets

Add these only if a run fails with `HTTP 401` (ESPN started requiring a login for the current season). In the repository go to **Settings, Secrets and variables, Actions, New repository secret** and create two secrets with exactly these names:

- `ESPN_S2`: the `espn_s2` cookie value
- `SWID`: the `SWID` cookie value, including the braces

The workflow passes them as environment variables, which are empty when the secrets do not exist. The script redacts them from logs and cached responses. They expire after a while; when 401 returns, replace them with fresh values from the browser.

### When the run is red

A red run means ESPN could not be read after 3 attempts (each with its own retries), or the data failed a check. Nothing is committed in that case and the site keeps the last good data. Open the failed run on the **Actions** tab and read the **Refresh current season** step:

- `HTTP 401`: add the optional secrets above, then rerun.
- `HTTP 5xx`, timeouts or `giving up after 4 attempts`: ESPN is having trouble. Use **Re-run failed jobs** later; the next scheduled run retries as well.
- `could not fetch weekly lineups or transactions`: same as above. The run fails on purpose rather than dropping the season's waiver pickups.
- `schema error` or `could not normalize`: ESPN's response changed shape. Run `.venv/bin/python scripts/fetch_espn_history.py --dry-run` locally and fix the script.
- `period_scores.json is missing`: run the full script locally once and commit the file.
- The push or rebase step failed: someone changed `main` during the run. Rerun the workflow.

## Owners and hand-edited files

Hand-edited inputs in `src/data/` (the script never rewrites them, except as noted):

- `owners_map.json`: manager slug -> `display_name`, `aliases`, `espn_owner_ids`, `active_years`. An ESPN owner matches by id first, then by alias against the ESPN display name, "first last" or first name. When an alias matches, the script appends that ESPN id to `espn_owner_ids`. An alias shared by two managers is never used for a guess.
- `legacy_overrides.json`: buy-in, pot, explicit payouts (used verbatim) or payout rules (computed from ESPN), and confirmed draft orders. Explicit payouts always win over computed ones.
- `lore.json`: free-text notes keyed like `steal:2024:Player`.

Owners that match nothing get a placeholder slug `unmapped-<id>` and a row in `src/data/unmapped_owners.json`. To fix one, add the ESPN id (from that file) to the right manager's `espn_owner_ids`, or add a new manager entry, then rerun the script. Replace any `{PLACEHOLDER-...}` id the same way. Josh S has no stored id on purpose: his ESPN member id is the SWID cookie value, so he matches by alias.

Draft steals and busts exclude K and D/ST unless the case is extreme. The thresholds are named constants in `scripts/hof/draft_awards.py` (`SPECIAL_*`) and are described in `.kiro/specs/hall-of-fame/design.md`. Current values: a K or D/ST is a steal if it was among the last 2 drafted at its position (`SPECIAL_LATE_RANK = 2`) and finished top 5 (`SPECIAL_STEAL_TOP = 5`). It is a bust if it was among the first 2 drafted (`SPECIAL_EARLY_RANK = 2`) and finished in the bottom 10 (`SPECIAL_BUST_BOTTOM = 10`).

Best Waiver Pickups include a K or D/ST only if it finished #1 at its position for the season by season points. Other positions are unchanged. While a season is in progress there is no final #1, so K and D/ST waiver entries are left out until the season is final (2026 shows none yet).

## Mock data vs real data

`src/data/*.json` currently holds real ESPN data (`meta.is_mock: false`, `meta.source: "espn"`). `python3 scripts/make_mock_data.py` writes seeded mock data instead (`is_mock: true`); the site then shows a "mock data" badge. Running it overwrites the real data, so only use it for UI work, and restore with `git checkout src/data` or by rerunning the ESPN script.

If a season fails to fetch, the script keeps that season's existing real data. Mock data is never mixed into a real run.

## Development and tests

```bash
npm run dev                                  # local dev server
npx tsc --noEmit && npm run lint && npx vitest run && npm run build
.venv/bin/python -m pytest scripts/tests
```

`npm run build` writes a static export to `out/`.

## Deploying to Vercel

Import the repository in Vercel with the Next.js preset. No environment variables are needed, because the build reads only the committed `src/data/*.json`. Do not add the ESPN cookies to Vercel. New results publish when `src/data` changes on `main`: the weekly workflow commits it, or you rerun the script locally, commit and push.
