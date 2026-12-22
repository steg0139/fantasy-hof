# Next season checklist

Do this once per year, before or soon after the NFL season starts. The weekly refresh runs without you; this list covers the parts that need a person.

## First, every August
- [ ] Open the repository's **Actions** tab and check that **Refresh data** is not disabled. GitHub disables scheduled workflows after 60 days without repository activity; if there is a "disabled" banner, click **Enable workflow**. Pushing a commit does not re-enable it. (The monthly `keepalive` workflow tries to prevent this but is best effort.)
## Automatic

- [x] The current season comes from the date: August or later is this year, January to July is last year. Nothing to edit in the workflow or `.env`.
- [x] The first scheduled run after August 1 that finds data on ESPN creates the new season and commits it. Until ESPN has data, runs skip cleanly and stay green.
- [x] Scoring changes show up in the **Scoring eras** panel on `/records` by themselves. The percent records use each season's own average, so no setup is needed for them.
- [x] Power rankings and predictions switch to the new season by themselves. `src/data/power_rankings_history.json` keeps every past season's weekly rankings and starts a new list for the new season with its first completed week; nothing is deleted. Until week 1 is complete the Power Rankings page says there are no rankings yet and the Trophy Room card is hidden. Do not delete or reset the history file: past weeks cannot be rebuilt.
- [x] Playoff power rankings and playoff lineup efficiency start by themselves after the first playoff week is complete. The regular-season ranking freezes at the last regular-season week. The playoff rank history (`playoff_seasons` in `power_rankings_history.json`) starts a new list for the new season, follows the same never-rewrite rule, and must not be deleted. These need a rule-based 12-team bracket (seeds 1-6 Winners, 7-12 Losers); if the league changes its playoff format, check `scripts/hof/playoffs.py` and `scripts/hof/playoff_power.py` first.
- [x] The schedule is Sunday 3:30 PM, 7:00 PM and 11:00 PM, Monday 11:00 PM, Thursday 11:00 PM and Tuesday 7:00 AM (stat corrections), all US Central, September to January. Daylight saving, late and dropped GitHub runs are handled by a catch-up check in the workflow that records each refreshed slot in `.github/last-refresh` (do not delete that file).

- [x] Luck index, weekly awards, head-to-head and manager profiles, the Draft Day page, lineup efficiency, the odds-over-time chart and the Constitution page need nothing from you. They rebuild from the data on every run. `predictions_history.json` starts a new list for the new season, like the power-ranking history, and must not be deleted. The Constitution reads the new season's pot from `legacy_overrides.json` (the entry you add below), so it shows the new row once that entry exists.
## Each year, by hand

- [ ] Add the new season to `src/data/legacy_overrides.json`: `teams`, `buy_in`, `pot`, `rules` (the payout rules) and `draft_order_next`. Without an entry the season still builds, with a buy-in of 0 and no payouts, so the money pages will be wrong until you add it.
- [ ] Confirm the draft choice order for next year in `draft_order_next`. It is shown only for 2024 and later. From the 2026 season, a playoff game not played for money gives its winner the better pick: with the 2026 payout rules the Winners 5th/6th place game winner picks 7th and the loser 8th. The computed order decides this from the season's payout `rules`/`payouts`, so check those first. 2024 and 2025 use the standard order.
- [ ] Add any new managers to `src/data/owners_map.json`, then open `src/data/unmapped_owners.json` and fix every entry (see "Owners and hand-edited files" in the README).
- [ ] Run the full script once locally and commit what changed in `src/data` and `owners_map.json`:
  `.venv/bin/python scripts/fetch_espn_history.py`
- [ ] Before committing, run: `.venv/bin/python -m pytest scripts/tests`, `npx vitest run`, `npx tsc --noEmit`, `npm run lint` and `env -i npm run build`.
- [ ] Optional, once: to fill in names and positions of players dropped before a season ended (draft board names, lineup efficiency completeness), run `.venv/bin/python scripts/fetch_espn_history.py --refresh` with your `.env`, then `--from-cache` twice and commit `src/data`. Nothing else is manual for the new pages.
- [ ] Refresh the ESPN cookies if the script reports HTTP 401: copy new `espn_s2` and `SWID` values from a logged-in browser into `.env`. If you use the optional GitHub secrets `ESPN_S2` and `SWID`, update them too (Settings, Secrets and variables, Actions). Never paste the values into a file that is committed.
- [ ] Check the Vercel deploy. The bot commit from the workflow triggers it. Open the Deployments tab and confirm it succeeded, then look at the live pages (Trophy Room, Power Rankings, Standings, Records, Draft & Waivers).

## Draft slot selection (after the playoffs)
- [ ] Check `/brackets` shows the final draft order for next year (12 managers), and `/draft-day` matches it. The slot pages only open once it is final.
- [ ] Confirm the Vercel env vars `COMMISSIONER_PASSWORD`, `SESSION_SECRET` and `GITHUB_CONTENTS_TOKEN` are set and that the token has not expired (see "Draft slot selection" in the [README](README.md#draft-slot-selection-draft-slots-and-commissioner)).
- [ ] Run a practice draft on `/commissioner` (Practice mode) to check login and the flow. Nothing is saved.
- [ ] Run the live draft on `/commissioner`; share `/draft-slots` with the league. The draft year comes from the data, so there is nothing to edit.
- [ ] Afterwards confirm `src/data/draft_selections.json` on `main` has 12 picks for the draft year. Keep the file; the bot never touches it.

## `.env` overrides

`CURRENT_YEAR` and `END_YEAR` in `.env` are optional. Set them only to force a different season; an explicit value wins over the date.

## When the scheduled run is red or nothing is updating
Check first that **Refresh data** is not disabled on the Actions tab (click **Enable workflow** if it is).

Nothing is committed and the site keeps the last good data. See "When the run is red" in the [README](README.md#when-the-run-is-red).
