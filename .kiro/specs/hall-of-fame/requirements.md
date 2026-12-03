# Requirements: Fantasy Football League Hall of Fame

Covers seasons 2016 to present (2026 is the current season). ESPN has no data for 2015 (it returns 'Not Found'), so 2015 is not covered. Next.js App Router, TypeScript, Tailwind CSS, static export deployed on Vercel.

## Glossary
- **Manager**: a person, stable across team names and ESPN accounts.
- **Team-season**: one manager's team in one season.
- **Playoff format**: the bracket structure a season used, detected from ESPN data. Seen so far: 8-team single bracket (2016 to 2022) and the dual 6/6 format (2023 onward).
- **Winners Bracket / Losers Bracket (dual 6/6 format only)**: Winners is the top 6 by regular-season rank, Losers is the bottom 6. Both give seeds 1 and 2 a first-round bye.
- **Median score**: each week, a team in the top half of that week's scores gets an extra 1-0, the bottom half gets an extra 0-1.

## R1. Data ingestion (`/scripts/fetch_espn_history.py`)
1. Reads `LEAGUE_ID`, `ESPN_S2`, `SWID`, `START_YEAR` (currently 2015 in `.env`), `END_YEAR=2026`, `CURRENT_YEAR=2026` from `.env`. `.env` is in `.gitignore`; a committed `.env.example` lists the keys with no values.
2. Fetches with direct requests, sending cookies as the header `Cookie: espn_s2=...; SWID=...`:
   - Seasons 2018 and later: `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{year}/segments/0/leagues/{leagueId}?view=...`.
   - Seasons 2017 and earlier: `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/leagueHistory/{leagueId}?seasonId={year}&view=...`. The response is an array; use element 0.
   - Past seasons need cookies. The current season (2026) also works unauthenticated.
   - `espn_api.football.League` may be used where it works, but the endpoints above are the verified path.
3. A season that cannot be fetched logs a warning and keeps its existing JSON data. The script does not abort and does not overwrite good data with empty data.
   - Years ESPN does not have (2015 returns 'Not Found') are skipped with a notice and do not fail the run, even though `START_YEAR` is 2015.
   - Optional: a hand-entered file for 2015 data is supported only if trivial to add; otherwise it is omitted.
4. Writes normalized JSON to `/src/data/`: `seasons.json`, `managers.json`, `records.json`, `draft_awards.json`, `waiver_gems.json`, `median_standings.json`, `brackets.json`.
5. Output is deterministic (sorted keys, stable ordering) so git diffs show real changes only.
6. Credentials are never written to output files, logs, specs, or the cache. Raw ESPN responses cached under `scripts/.cache/` (gitignored) are stored without request headers.

## R2. Owner normalization (`/src/data/owners_map.json`)
1. Maps ESPN owner IDs (SWIDs) to a manager profile with `id`, `display_name`, `aliases`, and `espn_owner_ids`.
2. Initial members, with placeholder owner IDs: Josh S (aliases Josh, Josh Stegman), Nick Stegman (Nick), Jacob Stegman (Jacob), Zach, Aidan, Kathleen, Nicole, Ryan B (Ryan), John I (Johnny, Johnny Ilkka), John B, Gabby, Bob, Elliut Fonseca (historical, active 2020 to 2021 only).
3. The script matches by owner ID first, then by alias against owner display name. Unmatched owners are written to `/src/data/unmapped_owners.json` and reported on stderr. They never get silently merged.
4. Career stats, brackets, and earnings aggregate by manager ID, not team name.

## R3. Legacy and payout config (`/src/data/legacy_overrides.json`)
1. Seasons 2016 to 2019: entry fee $0, no payouts.
2. Pre-populated confirmed payouts (amounts in USD):

| Season | Teams | Buy-in | Pot | Payouts |
|---|---|---|---|---|
| 2020 | 10 | 25 | 250 | John B 100 (1st), Aidan 50 (2nd), Ryan B 25 (3rd), Josh S 25 (Reg. Season 1st), Nick Stegman 25 (First Losers Bracket), Bob 25 (Highest Week, 229 pts) |
| 2021 | 10 | 25 | 250 | Rules only: 100 1st, 60 2nd, 50 Reg. Season 1st, 30 3rd, 10 Losers Bracket Winner |
| 2022 | 10 | 25 | 250 | Same rules as 2021 |
| 2023 | 10 | 30 | 300 | John I 120 (1st), Jacob Stegman 60 (2nd), Zach 90 (3rd 30 + Reg. Season 1st 60), Bob 30 (Highest Week, 300.8 pts) |
| 2024 | 12 | 30 | 360 | Nick Stegman 135 (1st), Zach 180 (2nd 75 + Reg. Season 1st 75 + Highest Week 30), Kathleen 45 (3rd) |
| 2025 | 12 | 30 | 360 | Aidan 135 (1st), Nick Stegman 150 (2nd 75 + Reg. Season 1st 75), Nicole 45 (3rd), Jacob Stegman 30 (Highest Week) |
| 2026 | 12 | 40 | 480 | Rules only: 175 1st, 125 2nd, 60 3rd, 80 Reg. Season 1st, 40 Highest Week |

3. Confirmed draft choice orders (stored as overrides that win over computed values):
   - 2025 draft: 1 Ryan B, 2 John B, 3 Josh S, 4 Jacob Stegman, 5 Nicole, 6 Aidan, 7 John I, 8 Gabby, 9 TBD, 10 Kathleen, 11 Zach, 12 Nick Stegman.
   - 2026 draft (partial): #1 John I (Losers Bracket Champion), #10 Nicole, #11 Nick Stegman, #12 Aidan. Remaining slots are computed or left unresolved.
4. For seasons with `rules` but no explicit `payouts` (2021, 2022, 2026), recipients are computed from standings, bracket finishes (including `losers_bracket_winner`), and weekly high scores. Explicit `payouts` always win over computed ones.
5. A validation step fails the build if a season's payouts do not sum to its pot. A season with partial or computed payouts is validated once resolved. A tie for highest week or any other tie that splits a prize is flagged for commissioner review rather than guessed.

## R4. Playoff brackets and draft choice order
1. Probed league facts (leagueId 649410, from `scripts/.cache/probe_<year>.json`). Playoff team count and regular-season weeks are read from ESPN per season, not hard-coded:
| Season | Teams | Playoff teams | Regular-season weeks |
|---|---|---|---|
| 2016 to 2019 | 12 | 8 | 13 |
| 2020 | 10 | 8 | 13 |
| 2021 to 2022 | 10 | 8 | 11 |
| 2023 | 10 | 6 | 11 |
| 2024 to 2025 | 12 | 6 | 14 |
| 2026 | 12 | 6 | 14 (in progress, currentMatchupPeriod 13) |
2. Only 2023 and later have 6-team playoffs. The bracket format is detected from ESPN data for each season (playoff team count, matchup periods, byes), never by year.
3. For each season, show the real bracket in its actual format: 8-team for 2016 to 2022, Winners and Losers 6-team brackets for 2023 onward. Each bracket has rounds, matchups, seeds, scores, winners, and final placements.
4. The dual 6/6 Winners/Losers view and the next-year draft choice order apply only to seasons that used that format. A Losers Bracket is reconstructed for an earlier season only if ESPN data supports it.
5. Next-season draft choice order (dual-format seasons only):
   - Choices 1 to 6: Losers Bracket 1st to 6th, in that order.
   - Choice 7 Winners 6th, 8 = 5th, 9 = 4th, 10 = 3rd, 11 = Runner-Up, 12 = Champion.
   - Exception from the 2026 season: a playoff game not played for money gives its winner the better pick. With the 2026 payout rules the Winners 5th/6th place game is not for money, so its winner gets choice 7 and its loser choice 8. Placements still show the game result. 2024 and 2025 use the standard order. For both 5th/6th place games ESPN plays the pair twice and only the first week counts.
6. Each season has a `format` field. A season without bracket data shows a "No bracket data" state in the UI.

## R5. Draft steals and busts
1. Steal: pick in round 8 or later, or auction price at most $5, finishing top 12 at the player's position by season fantasy points.
2. Bust: pick in rounds 1 to 3, or auction price at least $35, finishing lowest relative to draft capital. Ranking metric: positional finish minus expected positional finish for that pick slot (or price), documented in `design.md`.
3. Each entry carries an optional commissioner `lore` note, sourced from a hand-edited file so script runs do not erase notes.

## R6. Best waiver pickups
1. Players not drafted and acquired via ADD or WAIVER, ranked per season by points scored for the acquiring manager while on that manager's roster.
2. Top N per season (default 5) are stored.

## R7. Median scoring simulator
1. For every regular-season week 2016 to present (week count per season from ESPN), award the extra win or loss per the glossary. Ties at the median split as a half win and half loss for each tied team (odd team counts do not occur with 10 or 12 teams).
2. Output per season: actual and median W-L-T, rank, rank change, and playoff qualification change (made / missed the playoffs under each system, using that season's playoff team count).
3. Output an all-time median career leaderboard.

## R8. Mock data
1. Realistic mock data for 2016 to 2026 is committed in `/src/data/` so the site renders without running the script.
2. Mock data must satisfy every real constraint: payouts from R3 are exact, Bob's 300.8 in 2023 is the all-time high, 2026 is in progress with partial weeks.
3. Every JSON file has a top-level `meta.is_mock` flag. The script sets it to `false`. The UI shows a visible "Mock data" badge when true.

## R9. Frontend pages
1. **Home / Trophy Room** (`/`)
   - Current Season Weekly High-Score card: leader, team, week, opponent, score, $40 prize.
   - Reigning champion banner.
   - Year-by-year Championship trophy case, 2016 to present, plus Losers Bracket champions for seasons that had one.
   - Hall of Shame for overall last-place finishes (Losers Bracket 6th place where that format exists).
2. **Brackets and Draft Order** (`/brackets`): season selector, the bracket in each season's actual format, a "No bracket data" state, and the next-year draft choice table (#1 to #12) only for dual-format seasons.
3. **All-Time** (`/all-time`): sortable table with Gross Earnings, Net Profit (gross minus entry fees paid since 2020; $0 fees for 2016 to 2019), W-L, Win %, Rings, Playoff Berths, PF, PA. Plus an interactive Head-to-Head comparator for any two managers.
4. **Draft and Waivers** (`/draft-waivers`): filter by season or all-time; Steals, Busts, Best Waiver Pickups, with lore notes.
5. **Median Lab** (`/median`): season selector, actual vs median standings side by side, rank shifts, bracket swaps, all-time median leaderboard.
6. **Record Book** (`/records`): highest and lowest single week, biggest blowout, closest game, highest single-season PF.
7. Shared nav, usable at 360px width and up. Tables scroll or collapse to cards on mobile.

## R10. Design
1. Dark mode, sports broadcast and trophy room look. Gold/amber for champions and dollars, emerald and rose for median shifts, clean bracket connectors.
2. Text contrast meets WCAG AA. Color is never the only signal for rank shifts (arrows and signs are also used).
3. Sortable tables and selectors are keyboard operable.

## R11. Deployment
1. Fully static: pages read JSON at build time, no runtime API calls, no secrets in the client bundle.
2. `next build` succeeds on Vercel with no environment variables.

## Decisions (from review)
1. Bracket format per season is detected from ESPN data (playoff team count, matchup periods, byes) and stored in `brackets.json` as `format`. Nothing is hard-coded by year. Where ESPN has no playoff data, the UI shows "No bracket data". 2016 to 2022 are shown as 8-team brackets.
2. Regular Season 1st: best record, tiebreak by points for.
3. Highest Single Week counts all weeks, regular season and playoffs.
4. Unconfirmed draft slots (for example 2026 #2 to #9) are computed from brackets. Confirmed overrides win.
5. Hall of Shame "last place" is the Losers Bracket 6th-place finisher.
6. Elliut Fonseca appears in the all-time table.
7. The number of 2026 weeks played comes from ESPN (currentMatchupPeriod was 13 when probed). Committed mock data assumes a placeholder (through Week 10) until the first real script run replaces it.
8. ESPN data exists for 2016 to 2026 only. The script skips years ESPN lacks without failing.
