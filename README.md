# Fantasy Football League Hall of Fame

A static Next.js site for ESPN league 649410. Pages are grouped into five sections (see Navigation): Trophy Room (`/`); Power Rankings, Standings, Brackets, Weekly Awards and Lineup Efficiency; Records, All-Time, Median Lab, Luck Index and all-time Lineup Efficiency; Draft Day and the Draft & Waiver Hall of Fame; Managers (profiles) and the League Constitution. Pages read JSON in `src/data/` at build time. A Python script pulls the league history from ESPN and regenerates that JSON; a scheduled GitHub Actions workflow runs it for the current season. The site itself needs no ESPN access and no environment variables. Once a year there are a few manual steps: see [NEXT_SEASON.md](NEXT_SEASON.md).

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
| `END_YEAR` | Optional. Last season to fetch. Defaults to the current NFL season from the date |
| `CURRENT_YEAR` | Optional. The season in progress; it is always refetched. Defaults to the current NFL season from the date (August or later: this year, otherwise last year) |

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
- `--from-cache` rebuilds every file from `scripts/.cache` with no network calls. Do not combine it with `--year`, `--refresh` or `--current-only`.
- `--current-only` refetches only `CURRENT_YEAR` and takes the other seasons from the committed JSON. This is what the weekly workflow runs (see Automatic updates). Do not combine it with `--year` or `--refresh`.

Responses are cached in `scripts/.cache/` (gitignored): `{year}.json` holds the season and `{year}_weekly.json` holds the per-week lineups and transactions used for waiver pickups (one request per NFL week). Past seasons never change, so normal reruns only refetch `CURRENT_YEAR`. Cookie values are redacted from responses before caching; ESPN returns the SWID as the cookie owner's member id.

During the season the GitHub workflow does this for you (see Automatic updates). To do it by hand, rerun the script and commit the changed `src/data/*.json` files. Files whose content did not change keep their `generated_at` timestamp, so a rerun with no new data leaves no git diff. The one exception is `src/data/last_refresh.json` (see Update time below), which every live fetch rewrites.

To check that no cookie value has leaked into the repository (prints file names only):

```bash
.venv/bin/python scripts/check_secrets.py
```

### Discrepancies

Payout sums that do not match the pot, ties, unresolved payout categories and unrecognized bracket shapes are printed and written to `.agents/tasks/hall-of-fame/discrepancies.md`. The script overwrites that file only if it still starts with its generated header; delete the file to let the script regenerate it.

### Brackets from 2024 on
From the 2024 season the Brackets page follows the league's rules, not ESPN's ladder (`scripts/hof/brackets.py`). Earlier seasons are unchanged.
- Winners Bracket (seeds 1-6, seeds 1 and 2 on a bye): ESPN's bracket plus the 5th place game between the two round 1 losers (5th and 6th overall). ESPN schedules that pair for two weeks; only the first week counts (week 16 in 2024 and 2025), the second week is ignored. Until the final is decided, ESPN only schedules the rounds reached so far, so the Winners Bracket is built from the seeds like the Losers Bracket: round 1 (3 v 6 and 4 v 5, bye cards for seeds 1 and 2), semifinals (seed 1 v the lowest remaining seed), final, 3rd place game and 5th place game. Teams not known yet show as TBD; games in progress show ESPN's live score.
- Losers Bracket (seeds 7-12 by regular-season rank) is a 6-team single-elimination bracket. Seeds 7 and 8 have a bye. Round 1: 9 v 12 and 10 v 11. Round 2: seed 7 plays the lowest remaining seed (highest seed number), seed 8 plays the other winner. Round 3: the final (Losers 1st and 2nd, 7th and 8th overall), the 3rd place game between the round 2 losers (9th and 10th overall) and the 5th place game between the round 1 losers (11th and 12th overall). The 5th place game is played in the round 2 week and the first meeting counts; ESPN's following week is ignored.
- Every game is read from the real ESPN matchup between those two teams in that round's week (round 1 is the first playoff week). If ESPN has no such matchup, the game is marked `no_espn_game`, shows "No matching ESPN game", is listed in the discrepancies output, and no score is invented. The pair is then ordered by ESPN's own final rank.
- Draft order: Losers 1st-6th get choices 1-6, Winners 6th-1st get 7-12, with confirmed overrides in `legacy_overrides.json` winning. 2024 and 2025 use this standard mapping (Winners 6th = choice 7, 5th = choice 8). From the 2026 season (2027 draft) a playoff game not played for money gives its winner the better pick. A game is for money when a payout category in that season's `payouts` or `rules` pays one of its places (`PAID_WINNERS_PLACES` in `scripts/hof/brackets.py`). With the 2026 rules the Winners 5th/6th game is not for money, so its winner gets choice 7 and its loser choice 8 (the bracket and standings still show 5th and 6th). The Losers Bracket already gives winners the better pick.

## Automatic updates (GitHub Actions)

`.github/workflows/refresh-data.yml` refreshes the current season for you. It runs `scripts/fetch_espn_history.py --current-only`, and if `src/data/` changed it commits the files to `main` as `github-actions[bot]`. That push triggers the normal Vercel deploy. You do not need to run the script by hand during the season.

**Schedule (US Central, September to January):**

| Local time | What it picks up | Cron (UTC) |
| --- | --- | --- |
| Sunday 3:30 PM | Early games | `37 20,21 * 9-12,1 0` and `7 21,22,23 * 9-12,1 0` |
| Sunday 7:00 PM | Afternoon games | `7 0,1 * 9-12,1 1` and `37 0,1,2 * 9-12,1 1` |
| Sunday 11:00 PM | Sunday night game | `7 4,5 * 9-12,1 1,2,5` and `37 4,5,6 * 9-12,1 1,2,5` |
| Monday 11:00 PM | Monday night game | (same lines) |
| Thursday 11:00 PM | Thursday night game | (same lines) |
| Tuesday 7:00 AM | Overnight stat corrections | `7 12,13 * 9-12,1 2` and `37 12,13,14 * 9-12,1 2` |
| Every hour | Fallback when GitHub drops the lines above | `17 * * 9-12,1 *` |

GitHub starts scheduled runs late (sometimes hours late) or drops them, most often at the top of the hour. So the crons fire at :07 and :37, and every slot gets firings 7, 37 and 97 minutes after it in both CDT (UTC-5) and CST (UTC-6); cron is UTC and ignores daylight saving. The hourly fallback (`17 * * 9-12,1 *`, 24 firings a day in season) covers the case where GitHub drops all of those: the first hourly run after a missed slot refreshes it, and later ones skip. In December 2026 GitHub created no scheduled run at all for most of a day. Skipped runs end in seconds because the time check runs before Python and pip are set up; that is roughly 730 billed minutes a month, free for a public repository. Most firings find nothing to do. The first step, **Check Central time** (`scripts/schedule_window.py`), uses a catch-up rule: it finds the most recent slot at or before now (America/Chicago) and continues only if that slot is later than the one recorded in `.github/last-refresh`. After a refresh the commit step writes the slot into `.github/last-refresh`, also when ESPN data did not change (that commit is `chore: record refresh slot ... [skip ci]`). The "as of" time on the site is the `meta.generated_at` of each data file: the last time ESPN data in that file actually changed (an unchanged file keeps its old time, so reruns give no diff). The file changes once per slot, so there is no commit loop. Later firings for the same slot, including the other DST hour, see the slot covered and exit green. A run GitHub starts hours late still refreshes, unless a newer slot was already covered. Scheduled runs skip when the latest slot is outside September to January. **Run workflow** (`workflow_dispatch`) always runs and also records the latest slot. Do not delete or hand-edit `.github/last-refresh` (if it is missing or unreadable, the next firing refreshes). To change a time, edit both the cron lines and `SLOTS` in `scripts/schedule_window.py` (a test checks they agree for CDT and CST).


**Optional: external trigger.** If GitHub's scheduler keeps dropping runs even with the hourly fallback, a free external cron service such as cron-job.org can start the workflow instead. The guard still decides: a `workflow_dispatch` run always refreshes, so schedule the service at the slot times only (for example 11:10 PM Central Sunday, Monday and Thursday, 7:10 AM Central Tuesday), not hourly.
1. On GitHub open Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token. Set Repository access to **Only select repositories** and choose `steg0139/fantasy-hof`. Under Repository permissions set **Actions: Read and write** (Metadata read-only is added automatically). Choose an expiration of a few months and put a reminder to renew it.
2. In the service create a job with:
   - URL: `https://api.github.com/repos/steg0139/fantasy-hof/actions/workflows/refresh-data.yml/dispatches`
   - Method: `POST`
   - Headers: `Accept: application/vnd.github+json`, `Authorization: Bearer <TOKEN>`, `X-GitHub-Api-Version: 2022-11-28`, `Content-Type: application/json`
   - Body: `{"ref":"main"}`
   - A successful call returns `204 No Content`.
3. Keep the token only in that service. Never put it in this repository, in `.env`, in a workflow file or in a chat. If it leaks, delete it on GitHub right away. It can only run workflows and read Actions data for this one repository.

**What `--current-only` does:** it refetches only `CURRENT_YEAR` (the season plus its per-week lineups and transactions) and takes every other season from the committed `src/data/*.json`. It then rebuilds all generated files, so the all-time files (managers, records, median all-time, draft awards, waiver gems) include the refreshed season. Past seasons stay byte-identical. `src/data/period_scores.json` holds the per-week points of two-week playoff games, so single-week records come out the same as in a full run; do not delete it. The mode never touches `owners_map.json` or the discrepancy report.

**This week's matchups.** Every run (and the full script) also writes `src/data/scoreboard.json`: the current matchup week with both teams' scores and a status of final, in progress or not started. While a matchup is undecided ESPN keeps `totalPoints` at 0 and sends the running score in `totalPointsLive`, so undecided games use the live score and decided games use `totalPoints`. Every stat page counts only decided games, so a week in progress is never treated as completed. The Trophy Room card "This week's matchups" shows it with an "Updated" time in US Central taken from `last_refresh.json`. The file is empty (and the card hidden) when the season is final or ESPN reports no current week. Scores change during games, so a run on game days commits a new file; with unchanged ESPN data there is no diff. The weekly high-score card reads the same run's `seasons.json`.

**Cookies are not needed.** ESPN serves the current season of this public league without `ESPN_S2` or `SWID`, so the workflow works without secrets. The cookies are only for past seasons, which the workflow never fetches.

**Each August** the current season comes from the date, so there is nothing to change in the workflow. The first run after August 1 that finds data on ESPN adds the new season; until then runs skip cleanly. The yearly manual steps are in [NEXT_SEASON.md](NEXT_SEASON.md).

**Keep the schedule enabled.** GitHub disables scheduled workflows in a public repository after 60 days without repository activity, and the refresh is silent from February to August. Before each season check the Actions tab: if **Refresh data** shows "This scheduled workflow is disabled", open it and click **Enable workflow**. Pushing a commit does not re-enable a disabled workflow. As a best-effort guard, `.github/workflows/keepalive.yml` runs monthly all year and commits a one-line `.github/keepalive` heartbeat (message `chore: monthly keepalive heartbeat [skip ci]`). GitHub does not guarantee what counts as activity, so treat this as a help, not a promise; it is also a scheduled workflow itself.

**The run does nothing (exit 0, green) when** the current season is already final in `src/data`, ESPN has no data for it yet, or ESPN returns nothing new (no file changes, no commit).

### Run it manually (and the first live test)

1. Open the repository on GitHub and go to the **Actions** tab.
2. Choose **Refresh data** in the left list.
3. Click **Run workflow**, pick `main`, and click **Run workflow** again.

A commit appears on `main` only if the data changed. Manual runs skip the time check. After pushing this setup, run it once this way and open the run: **Check Central time** should print `event=workflow_dispatch ... run=true`, and **Refresh current season** should end green (it may report no changes). Locally the same thing is `.venv/bin/python scripts/fetch_espn_history.py --current-only` (add `--dry-run` to write nothing).

### Optional secrets

Add these only if a run fails with `HTTP 401` (ESPN started requiring a login for the current season). In the repository go to **Settings, Secrets and variables, Actions, New repository secret** and create two secrets with exactly these names:

- `ESPN_S2`: the `espn_s2` cookie value
- `SWID`: the `SWID` cookie value, including the braces

The workflow passes them as environment variables, which are empty when the secrets do not exist. The script redacts them from logs and cached responses. They expire after a while; when 401 returns, replace them with fresh values from the browser.

### When the run is red or nothing is updating

First check the Actions tab: if **Refresh data** is disabled (a banner says the scheduled workflow was disabled), click **Enable workflow**. Scheduled runs also happen only from September to January. A green run whose **Check Central time** step prints `run=False` found its slot already covered in `.github/last-refresh`; that is normal for the retry firings.


A red run means ESPN could not be read after 3 attempts (each with its own retries), or the data failed a check. Nothing is committed in that case and the site keeps the last good data. Open the failed run on the **Actions** tab and read the **Refresh current season** step:

- `HTTP 401`: add the optional secrets above, then rerun.
- `HTTP 5xx`, timeouts or `giving up after 4 attempts`: ESPN is having trouble. Use **Re-run failed jobs** later; the next scheduled run retries as well.
- `could not fetch weekly lineups or transactions`: same as above. The run fails on purpose rather than dropping the season's waiver pickups.
- `schema error` or `could not normalize`: ESPN's response changed shape. Run `.venv/bin/python scripts/fetch_espn_history.py --dry-run` locally and fix the script.
- `period_scores.json is missing`: run the full script locally once and commit the file.
- The push or rebase step failed: someone changed `main` during the run. Rerun the workflow.

## Waiver wire activity
The Draft & Waivers page has a "Waiver wire activity" section: a season selector with every manager's waiver claims, free-agent adds and total (leader highlighted, ties shown), the leader of each season, and an all-time tally (sortable, with seasons led and best single season). The data is `src/data/waiver_activity.json`, built by `scripts/hof/waiver_activity.py` from the per-week transactions in `scripts/.cache/{year}_weekly.json`, so `--from-cache` regenerates it with no network calls.
- A move is a successful pickup: an executed waiver claim or free-agent add. The drop in the same add is not counted separately. Standalone drops, trades, lineup changes and failed, cancelled or pending claims do not count. A player dropped and re-added is counted each time.
- Managers use `owners_map.json`, so merged owners count as one manager.
- A season is shown as "not available" (not zeros) when ESPN returned no transaction record for one or more weeks. 2016 and 2017 are not available. The detection rule is in `design.md` (Waiver wire activity).
- `--current-only` refetches the current season's weeks and recounts it, takes past seasons from the committed `waiver_activity.json` and recomputes the all-time tally. The current season is a running total with an "updated" time (`last_refresh.json`). It adds to the all-time totals but does not count toward seasons led or the best-season record until it is final.

## Who counts in all-time stats
A manager counts in all-time and rivalry stats only with at least `MIN_SEASONS_ALL_TIME = 3` seasons (`scripts/hof/eligibility.py`, exported as `all_time.min_seasons` in `rules.json`). A season counts when the manager had a team in it, the season in progress included. Merged accounts are one manager, so Kathleen's count includes the merged Thomas George seasons.

Managers below the threshold are left out of: the All-Time table and its head-to-head comparator, nemesis and favorite victim (nobody's nemesis or victim can be one of them, and their own profiles have no such section; a rivalry also needs at least `MIN_GAMES_RIVALRY = 5` meetings, regular season and playoffs combined, in `scripts/hof/head_to_head.py`, exported as `head_to_head.min_games` in `rules.json`; a manager with a team in `CURRENT_YEAR` only gets a nemesis and favorite victim from opponents who also have a team in `CURRENT_YEAR`, see Manager profiles), the opponent lists in `head_to_head.json`, the all-time luck, lineup efficiency, waiver move and median tables, the draft tendencies table on Draft Day, and the ranking on the Managers page. They stay in every single-season view (seasons, standings, brackets, trophy case, Hall of Shame, weekly awards, the record book, per-season luck, lineup efficiency, waiver activity, draft boards, steals, busts and waiver gems), keep a profile page with their own career totals, and are listed under "Former members" on the Managers page. `managers.json` carries `all_time_eligible` for each manager. Games between two qualifying managers still count in seasons where a non-qualifying manager played. The Constitution and each affected page say "Managers with fewer than 3 seasons are not included." The rule is applied when the files are generated, so `--from-cache` and `--current-only` runs agree.

## Power rankings and predictions
The **Power Rankings** page (`/power-rankings`) and a top-3 card on the Trophy Room cover the current season only. Files: `src/data/power_rankings.json`, `power_rankings_history.json` and `predictions.json`, built by `scripts/hof/power_rankings.py` and `scripts/hof/predictions.py` on every run (`--from-cache` too), with no extra ESPN calls.
- **Score** (0-100) = 40% season points for + 30% all-play record (the record if a team had played everyone every week) + 20% average of the last 3 completed weeks + 10% actual win %. Each part is min-max scaled across the teams that week (best 1, worst 0) before weighting. Only completed regular-season weeks count.
- **History.** Each run appends the latest completed week to `power_rankings_history.json` if that season and week are not stored yet. Stored weeks are never changed or removed, so do not delete or hand-edit the file: weeks before it existed cannot be rebuilt. The 2026 history starts at week 12. The change arrow compares with the previous stored week.
- **Predictions.** 10,000 simulated seasons. Scores are drawn per team from a normal distribution with a recency-weighted average and spread (half-life 4 weeks); ESPN's projection for the current week is blended in at 25% when ESPN sends one (it only projects the current week). Remaining games come from the ESPN schedule, final games use real results, and the playoffs follow the league rules (byes, reseeding, placement games, the draft mapping with the 2026 non-money rule). The random seed comes from the input data, so a rerun on the same data gives no diff. Takes about a second. Once the season is final the page shows the final results instead of odds. The model knows nothing about injuries or player news.
- **Playoffs.** The regular-season ranking stops at the last regular-season week and stays on the page, labelled "Final regular-season power rankings" and frozen. After each completed playoff week a separate **Playoff power rankings** section ranks only the teams still playing; eliminated teams are listed with their finish (overall place 1-12). Same 40/30/20/10 weights, with playoff games included: points per game (so a first-round bye does not count against seeds 1, 2, 7 and 8), all-play among the teams that played each week, the last 3 weeks the team played, and win %. Each part is scaled across the teams still playing. Only games that count in the brackets are used (no byes; ESPN's second week of a 5th/6th place pair is ignored). The playoff rank history is stored in `power_rankings_history.json` under `playoff_seasons`, with the same append-only rules as the regular-season history and its own series per season. The Trophy Room card shows the playoff top 3 during the playoffs. The Predictions section is labelled "Playoff predictions" once the regular season is over: it is a bracket simulation with real results for finished games, separate from the playoff power rankings.
- Mock data (`make_mock_data.py`) leaves these files empty, which hides the sections.
Details: `design.md` (Power rankings, Playoff power rankings, Counting playoff games, Ranking history, Predictions).
## Standings, percent records and scoring eras
**Standings** (`/standings`) shows the final regular season standings for every season, with a season selector (`?season=`), the playoff cutoff, each team's playoff result and its final finish.

**Percent records.** The league changed its scoring several times, so a 200-point week in 2016 is not the same as one in 2023. On `/records`, the **Percent** view (the default) expresses each score as a percent of that season's average weekly team score. A week of 173.4 in a season that averaged 100 is 173.4%. Blowout margins use the same base. Season PF is the team's average points per played week divided by the season average. The **Raw** view shows the original numbers, and Bob's 300.8 (2023, week 3) stays the top raw week. Closest game is a raw margin in both views. Every season is kept; none are dropped. The in-progress season counts in the week and blowout lists but not in season PF, which uses final seasons only.

**Scoring eras.** The Scoring eras panel on `/records` lists each stat whose points changed, with the span of years for each value, plus the average weekly score per season. `seasons.json` stores each season's non-zero scoring values (`scoring`), read from ESPN's league settings, so new changes appear without any edits. The current-season weekly-high payout card and its $40 prize stay raw.

Average weekly team score by season: 2016 99.9, 2017 119.4, 2018 136.6, 2019 149.6, 2020 172.2, 2021 179.5, 2022 176.5, 2023 199.0, 2024 181.1, 2025 164.9, 2026 155.3 (in progress).

Scoring differences between seasons (points per stat, ESPN stat ids; only stats that changed):

| Stat (id) | Change |
| --- | --- |
| Passing TD (4) | 4 in 2016, 5 in 2017 to 2018, 6 from 2019 |
| Reception (53) | 0 in 2016, 1 from 2017 |
| Bonus stats (15, 16, 35, 36, 45, 46, 23, 58) | added in 2019 |
| 18 | 3 from 2017 |
| 37, 56 | 2, then 3 from 2023 |
| 38, 57 | 3 in 2017 to 2022, 5 from 2023 |
| 63 | 6 in 2016 to 2018, 0 after |
| 74 | 5 in 2016 to 2018, 7 in 2019, 0 from 2020 |
| 77 | 4 through 2018, 5 in 2019 to 2025, 0 in 2026 |
| 80 | 3 through 2018, 4 in 2019 to 2025, 0 in 2026 |
| 79 | -1 in 2016, -0.5 in 2017 to 2025, -1 in 2026 |
| 82 | -2 in 2016, -1 in 2017 to 2025, -2 in 2026 |
| 88 | -1 from 2017 |
| 93, 103, 104 | 6 through 2024, 0 in 2025 and 2026 |
| 114, 115 | 0.1 from 2019, 0.05 in 2026 |
| 198 | 7 (2020 to 2023), 6 (2024 to 2025), 1 (2026) |
| 199 | 1 (2019 to 2023), 0.5 (2024 to 2026) |
| 201 | 10 (2020 to 2023), 8 (2024 to 2025), 2 (2026) |
| 202 | 2 (2020 to 2021), 1 (2022 to 2026) |
| 206, 209 | 2 and 1 through 2024, 0 in 2025 and 2026 |
| 212, 213 | 1 in 2023 to 2025, 0.5 in 2026 |
| 214 | 0.1 in 2026 only |

One-year differences (stats 54, 76, 117, 118) are shown in the panel too. The panel uses readable stat names; this table uses ESPN ids.

## Owners and hand-edited files

Hand-edited inputs in `src/data/` (the script never rewrites them, except as noted):

- `owners_map.json`: manager slug -> `display_name`, `aliases`, `espn_owner_ids`, `active_years`. An ESPN owner matches by id first, then by alias against the ESPN display name, "first last" or first name. When an alias matches, the script appends that ESPN id to `espn_owner_ids`. An alias shared by two managers is never used for a guess.
- `legacy_overrides.json`: buy-in, pot, explicit payouts (used verbatim) or payout rules (computed from ESPN), and confirmed draft orders. Explicit payouts always win over computed ones.
- `lore.json`: free-text notes keyed like `steal:2024:Player`.

Owners that match nothing get a placeholder slug `unmapped-<id>` and a row in `src/data/unmapped_owners.json`. To fix one, add the ESPN id (from that file) to the right manager's `espn_owner_ids`, or add a new manager entry, then rerun the script. Replace any `{PLACEHOLDER-...}` id the same way. Josh S has no stored id on purpose: his ESPN member id is the SWID cookie value, so he matches by alias.

Draft steals and busts exclude K and D/ST unless the case is extreme. The thresholds are named constants in `scripts/hof/draft_awards.py` (`SPECIAL_*`) and are described in `.kiro/specs/hall-of-fame/design.md`. Current values: a K or D/ST is a steal if it was among the last 2 drafted at its position (`SPECIAL_LATE_RANK = 2`) and finished top 5 (`SPECIAL_STEAL_TOP = 5`). It is a bust if it was among the first 2 drafted (`SPECIAL_EARLY_RANK = 2`) and finished in the bottom 10 (`SPECIAL_BUST_BOTTOM = 10`).

Best Waiver Pickups include a K or D/ST only if it finished #1 at its position for the season by season points. Other positions are unchanged. While a season is in progress there is no final #1, so K and D/ST waiver entries are left out until the season is final (2026 shows none yet).

## Navigation
Five top-level sections, each with sub-tabs. Existing routes did not change and `?season=` and `?week=` links keep working. The config is `NAV_SECTIONS` in `src/components/Nav.tsx`; add a new page there.
| Section | Sub-tabs |
| --- | --- |
| Home | Trophy Room (`/`) |
| This Season | Power Rankings (`/power-rankings`), Standings (`/standings`), Brackets (`/brackets`), Weekly Awards (`/awards`), Lineup Efficiency (`/lineup-efficiency`) |
| History | Records (`/records`), All-Time (`/all-time`), Median Lab (`/median`), Luck Index (`/luck`), Lineup (All-Time) (`/lineup-efficiency/all-time`) |
| Draft & Waivers | Draft Day (`/draft-day`), Draft Slots (`/draft-slots`), Hall of Fame (`/draft-waivers`) |
| League | Managers (`/managers`, profiles at `/managers/<slug>`), Constitution (`/constitution`) |
On a phone the five sections are a fixed bottom bar (tap targets of at least 44px) and the sub-tabs are a swipeable pill row under the header with the active pill scrolled into view. From the `sm` breakpoint up the sections and sub-tabs are two rows in the header. The active section and sub-tab carry `aria-current="page"`. The footer links to the Constitution and the Commissioner page (`/commissioner`, not in the nav).
## Features built from the data
Every file below lives in `src/data/`, is written by `scripts/fetch_espn_history.py` (also `--from-cache`, with no network), has a JSON Schema in `scripts/schemas/`, and is listed in `writer.GENERATED`. `make_mock_data.py` writes a mock version of each. Two `--from-cache` runs in a row leave no git diff. `last_refresh.json` is not in that list: it is written only by a live fetch.
| File | Page | Built by | What `--current-only` does |
| --- | --- | --- | --- |
| `luck.json` | `/luck`, profiles | `scripts/hof/luck.py` | Recomputed for every season from the games, so all-time stays current |
| `weekly_awards.json` | `/awards`, Trophy Room card | `scripts/hof/weekly_awards.py` | Recomputed for every season from the games and `period_scores.json` |
| `lineup_efficiency.json` | `/lineup-efficiency`, `/lineup-efficiency/all-time`, profiles | `scripts/hof/lineup.py`, `scripts/hof/playoffs.py` | Current season recomputed (regular season and playoff section), past seasons carried from the committed file, all-time and all-time playoff tables recomputed |
| `draft_board.json` | `/draft-day` | `scripts/hof/draft_board.py` | Current season recomputed, past seasons carried, tendencies recomputed |
| `head_to_head.json` | `/managers/<slug>` | `scripts/hof/head_to_head.py` | Recomputed for every season from the games |
| `predictions_history.json` | `/power-rankings` odds chart | `scripts/hof/predictions.py` | Preserved and appended, like `power_rankings_history.json` |
| `rules.json` | `/constitution` | `scripts/hof/rules.py` | Rewritten from the Python constants (never carried) |
- **Luck index.** Each regular-season week a team's expected wins are its all-play record that week (wins plus half of ties, divided by the number of opponents). Luck is actual wins minus the sum of expected wins, per team-season and all-time per manager. The page shows the luckiest and unluckiest season, a per-season table and the all-time table.
- **Weekly awards.** For every week of every season (regular season and playoffs): high score, low score, biggest blowout, closest game, most points in a loss and fewest points in a win. Ties return every tied entry, and two-week playoff games follow the same period logic as the record book.
- **Lineup efficiency.** For each team and regular-season week: the lineup started, the best lineup the roster allowed under that season's slot rules (FLEX, RB/WR, WR/TE and OP slots; bench and IR are not starting slots and IR players are not in the pool) found with an exact assignment, points left on the bench and efficiency percent. It also lists the weekly biggest bench blunder and the best and worst setters per season and all-time. **Playoffs** are a separate section of each season (and a separate all-time table with the worst playoff bench blunder ever, and a separate line on manager profiles), never mixed into the regular-season numbers: one team-week per scoring period for each playoff game that counts in `brackets.json`, so teams on a bye have no playoff week and ESPN's second week of a 5th/6th place pair is left out. 2018-2025 have playoff lineup data; the current season's playoff section is filled by the scheduled refresh. 2016 and 2017 are shown as not available because the cache holds starters only. ESPN gives no name or position for players dropped before season end, so those players are left out of the best lineup and counted per team-week: the best lineup is a lower bound there.
- **Draft Day.** The next draft order (confirmed or computed), a draft board per past season, per-manager tendencies (positions taken in rounds 1 and 2, average pick of the first QB, TE, K and D/ST) and links to that season's steals and busts. About a quarter of picks have no player name in the cache and show as "Unknown player (ESPN id N)".
- **Odds over time.** `predictions_history.json` holds the playoff and title odds per team for each completed week of the current season. Same rules as the power-ranking history: weeks are deduped by season and week, stored weeks are never changed, a new season starts a new list and nothing is back-filled, so do not delete the file. The Power Rankings page draws an accessible chart with a data table.
- **Manager profiles.** `/managers` lists every manager and `/managers/<slug>` is generated for each of them (`generateStaticParams`): seasons with team names, titles and Losers Bracket titles, finish by year, payouts and net profit, best and worst season, best draft steal and worst bust, best waiver gem, waiver move totals, luck, lineup efficiency, head-to-head with nemesis and favorite victim (worst and best record against an opponent met at least 5 times who also has 3 or more seasons; for an active manager, one with a team in `CURRENT_YEAR`, only opponents who also have a team in `CURRENT_YEAR` count and the cards read "Nemesis (among current members)" and "Favorite victim (among current members)", while a former manager picks from every qualifying opponent; the full opponent table always lists everyone; `head_to_head.json` marks each manager with `rival_pool` `"current_members"` or `"all"`, `rules.json` carries `head_to_head.active_managers_use_current_members`, and the active set is recomputed from the current season on every run, so it follows season rollover and `--current-only`) and the current power ranking for active managers.
- **Constitution.** `/constitution` reads `legacy_overrides.json`, `seasons.json`, `brackets.json` and `rules.json`. The numbers it quotes (steal and bust thresholds, simulation count, half-life, weights, minimum head-to-head games) come from the Python constants through `rules.json`, and `scripts/tests/test_rules.py` checks them, so the page cannot drift from the code.
**Names and positions for dropped players.** The cache fills the name and position of each lineup row only for rows fetched since that field was added. To fill them for past seasons (draft board names, lineup efficiency completeness) run once, with your own `.env`:
```bash
.venv/bin/python scripts/fetch_espn_history.py --refresh
.venv/bin/python scripts/fetch_espn_history.py --from-cache   # run twice; the second run changes nothing
```
Then commit `src/data`. The site works without it.
## Mock data vs real data

`src/data/*.json` currently holds real ESPN data (`meta.is_mock: false`, `meta.source: "espn"`). `python3 scripts/make_mock_data.py` writes seeded mock data instead (`is_mock: true`); the site then shows a "mock data" badge. Running it overwrites the real data, so only use it for UI work, and restore with `git checkout src/data` or by rerunning the ESPN script.

If a season fails to fetch, the script keeps that season's existing real data. Mock data is never mixed into a real run.

## Development and tests

```bash
npm run dev                                  # local dev server
npx tsc --noEmit && npm run lint && npx vitest run && npm run build
.venv/bin/python -m pytest scripts/tests
```

`npm run build` makes a normal Next.js build (no static export). Pages are prerendered static (○) and `/api/draft-slots*` are serverless functions (ƒ), so the site needs a host that runs them, such as Vercel.

## Deploying to Vercel
Import the repository in Vercel with the Next.js preset. The site reads the committed `src/data/*.json`, so the stats pages need no environment variables. Do not add the ESPN cookies to Vercel. New results publish when `src/data` changes on `main`: the weekly workflow commits it, or you rerun the script locally, commit and push.

### Draft slot selection (`/draft-slots` and `/commissioner`)
After the playoffs, managers choose their draft position (slot 1 to 12) in the order set by the bracket finish (Losers Bracket champion first, through the Winners Bracket champion last). Everyone watches `/draft-slots`, which refreshes every 5 seconds and pauses while the tab is hidden. The commissioner enters each pick on `/commissioner` after the manager texts it.

Each pick is saved by committing `src/data/draft_selections.json` to `main` through the GitHub Contents API, so the record lives in git and every pick redeploys the site. "Undo" is a commit that removes the last pick. The draft year is the latest bracket season plus one, and the page only opens once that season's 12-entry draft order is final.

Vercel environment variables (Project, Settings, Environment Variables, Production; redeploy afterwards because variables apply to new deployments only):

| Name | Value |
| --- | --- |
| `COMMISSIONER_PASSWORD` | The password you type on `/commissioner` |
| `SESSION_SECRET` | A random string from `openssl rand -base64 32`; signs the login cookie |
| `GITHUB_CONTENTS_TOKEN` | Fine-grained GitHub token, below |
| `GITHUB_REPO`, `GITHUB_BRANCH` | Optional. Default `steg0139/fantasy-hof` and `main` |

Create the token: GitHub, Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token. Name it `hof-draft-slots`, set an expiry (and a calendar reminder), Resource owner is the account that owns the repo, Repository access is "Only select repositories" and pick `steg0139/fantasy-hof`. Under Repository permissions set **Contents** to Read and write and leave everything else at No access. Generate and paste the value into Vercel. Without the token, `/draft-slots` shows the data from the last build and picks cannot be saved. Without the password and secret, `/commissioner` says it is not configured.

The login cookie lasts 12 hours. After 5 wrong passwords from one IP in 15 minutes the login returns 429; this counter is per serverless instance, so it is best effort.

**Practice draft.** Open `/commissioner` and tap "Practice mode". It runs a made-up 12-manager draft with the same rules entirely in your browser: nothing is sent or saved, and reloading starts over. It works even when login is not configured.

## Update time

Every "Updated Dec 8, 8:43 AM CST" label on the site (Trophy Room matchups card and power rankings snippet, the Power Rankings page and its Predictions section, the waiver "running total") shows when a real refresh last fetched ESPN, in US Central. The time comes from `src/data/last_refresh.json` (`{"fetched_at": "<UTC ISO>"}`), read by `getLastRefresh()` in `src/lib/data.ts` and formatted by `formatUpdated()`. Power rankings and predictions keep "after week N" next to it.

- Written only by a live ESPN fetch: `--current-only`, or the full script without `--from-cache`. Never by `--from-cache` or `--dry-run`, so two `--from-cache` runs still leave no diff.
- Each file's `meta.generated_at` is kept only so unchanged files stay byte-identical. It is the time that file's content last changed, not the time of the last fetch, and no page shows it. A refresh that finds the same ESPN data leaves it alone, which is why it cannot drive the labels.
- Because the file changes on every real run, each refresh makes one small commit (`chore(data): record refresh time` when nothing else changed) and a Vercel deploy. Runs skipped by the hourly guard do not fetch, write nothing and commit nothing.
