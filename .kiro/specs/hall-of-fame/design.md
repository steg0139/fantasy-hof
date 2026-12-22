# Design: Fantasy Football League Hall of Fame

## 1. Architecture

```
.env ──> scripts/fetch_espn_history.py ──> src/data/*.json ──> Next.js (static, build-time reads) ──> Vercel
              ▲                                  ▲
   owners_map.json, legacy_overrides.json,   committed mock data
   lore.json (hand-edited inputs)
```

- Script and site are decoupled by JSON files. The site never calls ESPN.
- Hand-edited inputs (never overwritten by the script): `owners_map.json` (script may append only `espn_owner_ids` on a match), `legacy_overrides.json`, `lore.json`.
- Generated outputs (overwritten each run): `seasons.json`, `managers.json`, `records.json`, `draft_awards.json`, `waiver_gems.json`, `waiver_activity.json`, `median_standings.json`, `brackets.json`, `unmapped_owners.json`.

## 2. Repository layout

```
.kiro/specs/hall-of-fame/{requirements,design,tasks}.md
scripts/
  fetch_espn_history.py      # CLI entry, orchestration
  hof/ fetch.py normalize.py brackets.py payouts.py draft_awards.py waivers.py waiver_activity.py median.py records.py
       luck.py weekly_awards.py lineup.py draft_board.py head_to_head.py predictions.py power_rankings.py rules.py
  requirements.txt  tests/
src/
  app/ layout.tsx page.tsx brackets/ standings/ all-time/ draft-waivers/ median/ records/ power-rankings/
       luck/ awards/ lineup-efficiency/ draft-day/ managers/[slug]/ constitution/
  components/ (BracketTree, StandingsTable, PayoutCard, Badge, SeasonSelect, ...)
  data/ *.json
  lib/ data.ts types.ts selectors.ts format.ts
.env.example  .gitignore
```

## 3. Data schemas (TypeScript types in `src/lib/types.ts`, mirrored by JSON Schema in `scripts/schemas/` for validation)

All generated files share `{ "meta": { "generated_at", "is_mock", "current_year", "source" }, ... }`. Monetary values are integer dollars. Scores are numbers with one decimal. `ManagerId` is a slug like `josh-s`.

### owners_map.json
```json
{ "managers": {
  "josh-s": { "display_name": "Josh S", "aliases": ["Josh","Josh Stegman"],
              "espn_owner_ids": ["{PLACEHOLDER-JOSH-S}"], "active_years": null },
  "elliut-fonseca": { "display_name": "Elliut Fonseca", "aliases": [],
              "espn_owner_ids": ["{PLACEHOLDER-ELLIUT}"], "active_years": [2020,2021] } } }
```
Slugs: josh-s, nick-stegman, jacob-stegman, zach, aidan, kathleen, nicole, ryan-b, john-i, john-b, gabby, bob, elliut-fonseca.

### legacy_overrides.json
```json
{ "seasons": { "2023": {
    "teams": 10, "buy_in": 30, "pot": 300,
    "rules": { "first": 120, "second": 60, "third": 30, "regular_season_first": 60, "highest_week": 30 },
    "payouts": [ { "manager": "john-i", "category": "first", "amount": 120 }, ... ],
    "highest_week": { "manager": "bob", "week": null, "score": 300.8 },
    "draft_order_next": null } } }
```
- `category` enum: `first, second, third, regular_season_first, losers_bracket_winner, first_losers_bracket, highest_week`.
- `payouts` present: used verbatim. Absent: computed from `rules` (2021, 2022, 2026).
- `draft_order_next` (order for the following year's draft, array of `{choice, manager|null, note}`) overrides the computed order. 2024 holds the confirmed 2025 order (slot 9 is `null`, "TBD"). 2025 holds the partial 2026 order (#1, #7 Josh S, #8 Gabby, #10, #11, #12; these match the computed order).
- 2016 to 2019: `buy_in: 0, pot: 0, payouts: []`.
- Rules for 2021/2022: `{first:100, second:60, regular_season_first:50, third:30, losers_bracket_winner:10}`. 2026: `{first:175, second:125, third:60, regular_season_first:80, highest_week:40}`.
- The 2020 "First Losers Bracket" prize is categorized `first_losers_bracket` since it is the explicit label in the source. Treated like `losers_bracket_winner` for display.

### seasons.json
```json
{ "meta": {...}, "seasons": [ {
  "year": 2024, "status": "final|in_progress", "weeks_played": 17, "regular_season_weeks": 14,
  "teams": [ { "team_id": 3, "manager": "nick-stegman", "team_name": "...",
     "wins": 10, "losses": 4, "ties": 0, "pf": 1620.4, "pa": 1500.2,
     "regular_season_rank": 2, "final_rank": 1, "losers_bracket_rank": null,
     "made_winners_bracket": true } ],
  "weeks": [ { "week": 1, "games": [ { "home": 3, "away": 7, "home_score": 120.1, "away_score": 98.3 } ] } ],
  "champion": "nick-stegman", "last_place": "gabby",
  "finances": { "buy_in": 30, "pot": 360, "payouts": [ {"manager","category","amount","computed": false} ] },
  "scoring": { "4": 6, "53": 1 }
} ] }
```
`scoring` maps each ESPN stat id to its points for that season (non-zero values only, sorted by id), read from the league settings. The Scoring eras panel diffs it across seasons.
`final_rank` is 1 to N across the whole league (dual6: Winners 1 to 6, Losers placements map to 7 to 12 in reverse order only for Hall of Shame: last place is the Losers Bracket 6th place, i.e. worst finisher). Last place is the Losers Bracket 6th-place finisher.

### brackets.json
```json
{ "meta":{}, "brackets": { "2024": {
  "format": "single8|dual6|none",
  "winners": { "seeds": [{"seed":1,"team_id":3}], "rounds": [
     { "round": 1, "name": "Quarterfinal", "matchups": [
        { "id": "W-R1-M1", "top": {"seed":3,"team_id":..,"score":..}, "bottom": {...}, "winner_team_id": .. } ] },
     { "round": 2, "name": "Semifinal", ... }, { "round": 3, "name": "Final", ... } ],
    "placements": [ {"place":1,"team_id":3,"manager":"nick-stegman"}, ... ] },
  "losers": { same shape },
  "draft_order_next": [ {"choice":1,"manager":"..","source":"losers_1st|override|...","confirmed":true} ] } } }
```
From 2024 on, `dual6` trees (see README "Brackets from 2024 on") add optional fields (ESPN plays each 5th/6th place pair for two weeks; only the first week counts): `seeds[].bye`; matchups with `bye: true` (only `top`), `week`, `no_espn_game`; `placement_games[]` (matchups with `label` such as "5th place game" and `overall_places`); `placements[].overall_place` (Losers 1st is 7th overall); and `notes[]` for games ESPN never played. Losers seeds are 7 to 12. Earlier seasons omit these fields. The BracketTree draws bye cards in round 1, placement games below the tree, and a muted note when a game has no ESPN match.

In the `dual6` format, seeds 1 and 2 are byes (they appear only from round 2). `single8` seasons (2016 to 2022) have one `winners` bracket of 8 seeds, no `losers` bracket (unless ESPN data supports reconstructing one), and no computed `draft_order_next`. `none` means no bracket data and the UI shows "No bracket data". Round 2: 1 vs lowest remaining seed, 2 vs the other. The bracket is reseeded or fixed per ESPN's setting. `format` is detected from ESPN data (playoff team count in settings, playoff matchup periods, byes), not by year. The script records matchups as ESPN returns them and does not assume.
Placements 3rd to 6th use ESPN's consolation or placement games where they exist, otherwise round of elimination then seed.

### managers.json
```json
{ "meta":{}, "managers": [ { "id","display_name","seasons_played":[2020,...], "all_time_eligible":true,
   "career": { "wins","losses","ties","win_pct","pf","pa","rings","losers_bracket_titles",
               "playoff_berths","gross_earnings","entry_fees_paid","net_profit",
               "median_wins","median_losses" },
   "by_season": [ {"year","team_name","wins","losses","pf","pa","final_rank","earnings","fee"} ],
   "h2h": { "<opponentId>": { "wins","losses","ties","pf","pa","games": [{"year","week","score","opp_score","playoff":false}] } } } ] }
```
Win % = (W + 0.5 T) / games. Net profit = gross earnings minus `buy_in` for each season the manager played with `year >= 2020`. Rings = championships. Playoff berths = seasons in Winners Bracket. H2H includes regular season and playoff games, flagged.

### records.json
```json
{ "meta":{}, "records": {
  "highest_week": { "score","manager","team_name","year","week","opponent" },
  "lowest_week": {...}, "biggest_blowout": { "margin", "winner", "loser", "scores", "year","week" },
  "closest_game": {...}, "highest_season_pf": { "pf","manager","year" },
  "current_season_high": { "year":2026,"score","manager","team_name","week","opponent","prize":40 } } }
```
```json
{ "percent": { "highest_week": [ { "...raw fields": "", "pct": 173.4, "season_avg": 155.27 } ],
               "lowest_week": [], "biggest_blowout": [], "highest_season_pf": [] },
  "season_levels": [ { "year": 2016, "avg_weekly_score": 99.92 } ] }
```
`percent` holds top-5 lists of the raw rows plus `pct` (1 decimal) and `season_avg` (2 decimals). `pct` = value / the season's average weekly team score x 100. Week and blowout (margin) rows include the in-progress season and playoffs, like the raw lists. Season PF uses final seasons only and divides PF per played week by the season average. `season_levels` has the average for every season. The raw lists are unchanged, so Bob's 300.8 stays `highest_week[0]`. The `/records` page toggles Percent (default) and Raw; closest game is raw in both.

Each record also keeps a top-5 list. Highest week and all single-game records include playoff weeks. Each record carries an `is_playoff` flag.

### draft_awards.json
```json
{ "meta":{}, "seasons": { "2024": {
  "draft_type": "snake|auction",
  "steals": [ { "player","position","manager","round":10,"pick":112,"price":null,
                "pos_finish":6,"points":212.3,"score":..,"lore":"..." } ],
  "busts":  [ ... ] } } }
```

### waiver_gems.json
```json
{ "seasons": { "2024": [ { "player","position","manager","acquired_week":3,"acquisition":"WAIVER|FA",
   "points_for_team":187.4,"lore":"..." } ] } }
```

### waiver_activity.json
`{meta, seasons: {"<year>": {status, available, reason, periods_checked, periods_with_records, teams: [{manager, claims, free_agent_adds, total}], leaders: [manager], leader_total, total_moves}}, all_time: [{manager, claims, free_agent_adds, total, seasons_counted, seasons_led, best_total, best_year}]}`. Teams are sorted by total (then slug) and include managers with zero moves. `leaders` lists every tied leader. Not available seasons have `available: false`, a `reason`, no teams, no leaders and null totals. `all_time` sums available seasons (the in-progress season as a running total); `seasons_led` and the single-season record (`best_total`, `best_year`, earliest year on ties) use finished seasons only. Schema: `scripts/schemas/waiver_activity.schema.json`.

### power_rankings.json, power_rankings_history.json, predictions.json
Generated for the current season only (`scripts/hof/power_rankings.py`, `scripts/hof/predictions.py`, wired in `pipeline.build_power_files`).
- `power_rankings.json`: `{meta, season, week, formula: {weights, form_weeks, normalization}, rankings: [{team_id, manager, team_name, rank, previous_rank, change, score, record, points_for, all_play: {wins, losses, ties, pct}, recent_form: {average, scores}, win_pct, normalized: {points_for, all_play, recent_form, win_pct}, reason}]}`. `week` is the latest completed regular-season week. `change = previous_rank - rank` (positive = moved up), null without an earlier stored week. Empty (`week: null`, no rankings) before week 1 is complete.
- `power_rankings.json` also has `regular_season_final` (true once `week` is the last regular-season week; the ranking is then frozen) and `playoffs: {started, complete, week, round, next_week, formula, rankings: [... same row fields plus points_per_game, games], eliminated: [{team_id, manager, team_name, finish, eliminated_week, record, points_for, points_per_game}]}` (`scripts/hof/playoff_power.py`). `started` is false until the first playoff week is complete; `complete` is true after the last one (no rankings, everyone in `eliminated` by finish).
- `power_rankings_history.json`: `{meta, seasons: {"<year>": [{week, teams: [{team_id, manager, rank, score}]}]}, playoff_seasons: {"<year>": [...same entries...]}}`. Both series are append-only, see Algorithms. `playoff_seasons` holds one entry per completed playoff week with only the teams still playing.
- `predictions.json`: `{meta, season, status: none|in_progress|final, week, simulations, seed, model, regular_season_weeks, remaining_games, teams: [{..., projected_wins, projected_record, seed_odds[12], winners_bracket_odds, bye_odds, champion_odds, losers_champion_odds, draft_odds[12]}], most_likely: {seeds, games, winners_places, losers_places, draft_order}, final: [{team_id, manager, final_rank, draft_choice, ...}]}`. Arrays index 0 = seed 1 / draft choice 1. `final` is filled (and `teams` empty) once the season is final.
### luck.json, weekly_awards.json
- `luck.json`: `{meta, seasons: {"<year>": {teams: [{team_id, manager, team_name, games, actual_wins, expected_wins, luck}]}}, all_time: [{manager, seasons, games, actual_wins, expected_wins, luck}], luckiest, unluckiest}`. Luckiest and unluckiest consider finished seasons only.
- `weekly_awards.json`: `{meta, seasons: {"<year>": {weeks: [{week, is_playoff, awards: {high_score, low_score, biggest_blowout, closest_game, most_points_in_loss, fewest_points_in_win: [entry]}}]}}}`. An entry holds manager, team name, opponent, both scores. Ties list every tied entry.
Both are derived from games only and recomputed for every season on every run, including `--current-only`.
### lineup_efficiency.json
`{meta, seasons: {"<year>": {status, available, reason, weeks, score_mismatch_weeks, teams, rows[team-week], weekly_blunders, best_setters, worst_setters, playoffs: {available, reason, weeks, score_mismatch_weeks, teams, rows, weekly_blunders, best_setters, worst_setters}}}, all_time: [{manager, ...}], biggest_blunder, all_time_playoffs: [{manager, ...}], biggest_playoff_blunder}`. The top-level season fields are the regular season only; `playoffs` holds the counting playoff team-weeks and is never mixed in. Playoff `weeks` and row `week` are ESPN scoring periods, so a two-week round (2021-2023) has two rows per team. A carried season written before playoff sections existed gets an unavailable `playoffs` with a "added by the next data refresh" reason. A row has actual, optimal, bench_left, efficiency percent and `unknown_players`. Past seasons are carried under `--current-only` (the model has no lineups for them); the current season and all-time are recomputed.
### draft_board.json
`{meta, seasons: {"<year>": {available, reason, draft_type, pick_count, missing_names, unknown_positions, picks: [{round, pick, overall, manager, player, position, price}]}}, tendencies: [{manager, seasons, unknown_positions, rounds_1_2: {overall, by_year}, first_pick: {QB, TE, K, D/ST: {seasons, average}}}]}`. Past seasons are carried under `--current-only`, tendencies are recomputed.
### predictions_history.json
`{meta, seasons: {"<year>": [{week, teams: [{team_id, manager, playoff_odds, title_odds}]}]}}`. Same append-only rules as `power_rankings_history.json`; only in-progress predictions are recorded.
### head_to_head.json
`{meta, min_games, managers: {"<slug>": {opponents: [{opponent, games, wins, losses, ties, win_pct, pf, pa}], nemesis, favorite_victim, rival_pool}}}`, where `rival_pool` is `"current_members"` for a manager with a team in the current season and `"all"` otherwise. Recomputed for all seasons on every run.
### rules.json
`{meta, draft_awards, predictions, power_rankings, all_time, head_to_head, records, draft_order}`: the numeric constants behind steals and busts, predictions, power-ranking weights, the all-time minimum (`all_time.min_seasons`, from `MIN_SEASONS_ALL_TIME`), the head-to-head rivalry minimum (`MIN_GAMES_RIVALRY`) and `head_to_head.active_managers_use_current_members`, record-book size and fee start year, and the draft-order years. Written by `scripts/hof/rules.py` and never carried. `scripts/tests/test_rules.py` pins the values. The Constitution page reads this file so its numbers cannot drift from the code.
### median_standings.json
```json
{ "seasons": { "2024": { "teams": [ { "team_id","manager","actual":{"w","l","t","rank"},
   "median":{"w","l","t","rank"},"rank_change":2,"playoff_shift":"gained|lost|none" } ] } },
  "all_time": [ { "manager","median_wins","median_losses","median_win_pct","actual_win_pct","diff" } ] }
```
`rank_change = actual_rank - median_rank` (positive = moved up).

### lore.json (hand-edited)
Keyed by stable id such as `steal:2024:<player>`, `bust:...`, `waiver:...`, `shame:<year>`, to a string. Merged on render, never touched by the script.

## 4. Algorithms (all pure functions, unit tested)

**Owner mapping.** ESPN team `owners` entries (id, displayName, firstName, lastName). Match on `espn_owner_ids`, else normalized alias. Co-owned teams use the first owner. Unmatched go to `unmapped_owners.json`.

**Fetching.** Verified endpoints, sent with the header `Cookie: espn_s2=...; SWID=...` (values from `.env`, never written to disk or logs):
- Year >= 2018: `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{year}/segments/0/leagues/{LEAGUE_ID}?view=mTeam&view=mMatchup&view=mSettings&view=mDraftDetail&view=mTransactions2`.
- Year <= 2017: `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/leagueHistory/{LEAGUE_ID}?seasonId={year}&view=...` (same views). The response is an array; take element 0.
- 2026 works unauthenticated; past seasons need cookies.
- 2015 returns 'Not Found'. A not-found year is logged as skipped and does not fail the run. An optional hand-entered 2015 file is supported only if trivial; otherwise omitted.

Normalize the response to the same internal model as espn-api objects so downstream code has a single input type. Season facts (team count, playoff team count, regular-season weeks, current matchup period) are read from each season's settings and status, not hard-coded. Probed values: 2016 to 2019 12 teams/8 playoff/13 weeks; 2020 10/8/13; 2021 to 2022 10/8/11; 2023 10/6/11; 2024 to 2025 12/6/14; 2026 12/6/14 (in progress, currentMatchupPeriod 13). Retries with backoff, request timeout 30 s.

**Payout computation** (when `payouts` absent): first, second, third from `final_rank` (Winners placements); `regular_season_first` from regular-season rank 1 (record, then PF tiebreak); `losers_bracket_winner` from Losers placement 1; `highest_week` from max single-week score across all weeks (playoffs included). Ties are flagged `needs_review` in the output. Sum is validated against the pot.

**Draft order.** Computed from brackets per R4, with the standard mapping for 2024 and 2025 and, from the 2026 season, the winner of any playoff game not played for money (decided from the season's payout categories) getting the better pick (today only the Winners 5th/6th game: winner choice 7, loser choice 8), then `draft_order_next` overrides replace matching choices and mark `confirmed: true`.

**Steals.** Candidates: snake round >= 8 or auction price <= 5. Position finish by total season points among all rostered players at the position (ESPN player stats). Steal if finish <= 12 (top-12 at position). Sort by `(round or price)` descending then by finish ascending. Keep top 5 per season.

**Busts.** Candidates: round 1 to 3 or auction price >= 35. Expected finish = pick-slot rank within position (for round 1 to 3, the pick's overall rank within players drafted at that position). Bust score = `pos_finish - expected_pos_finish`, largest first. Keep top 5 per season. Auction uses price rank instead of pick order.

**Kickers and defenses (K, D/ST).** Excluded from steals and busts unless extreme; the rules above do not apply to them. "Draft rank" is the pick's rank among players drafted at that position that season (auction: by price). Constants in `scripts/hof/draft_awards.py`:
- Steal: draft rank among the last `SPECIAL_LATE_RANK = 2` at the position and position finish <= `SPECIAL_STEAL_TOP = 5`.
- Bust: draft rank <= `SPECIAL_EARLY_RANK = 2` and position finish in the bottom `SPECIAL_BUST_BOTTOM = 10` (finish > players with a finish at the position - 10).
Position finishes are unchanged. A player's season points are the ESPN `player.stats` row with `seasonId` = year, `statSourceId` 0 (actual) and `statSplitTypeId` 0 (season); `playerPoolEntry.appliedStatTotal` holds only the latest scoring period and must not be used. Finishes rank only players rostered at season end (about 13 to 20 K or D/ST), so "bottom 10" covers most of them.

**Waivers.** From transactions, take ADD and WAIVER events for players not on any draft list. Points for team = sum of weekly points in the weeks the player was in a starting lineup slot of the acquiring team (bench points excluded). Keep top 5 per season. K and D/ST qualify only if they finished #1 at their position by season points (the same position finish as above); in an in-progress season they are left out until it is final, so 2026 shows no K or D/ST waiver entries yet.

**Median simulator.** For each regular-season week, rank the N scores. Top N/2 get +1 W, bottom N/2 get +1 L, tied at the cutoff share a half. Add to the actual record. Rank by wins then PF. Playoff shift compares the top K actual vs top K median, where K is that season's playoff team count (8 for 2016 to 2022, 6 from 2023).

**Net profit and earnings.** Gross earnings = sum of payouts. Entry fees from `buy_in` per season played (all 0 before 2020; data starts at 2016).

**Waiver wire activity** (`scripts/hof/waiver_activity.py`). A move is one executed ADD item of a WAIVER transaction (claim) or a FREEAGENT transaction (free-agent add). `normalize_transactions` already drops non-EXECUTED transactions, so FAILED_*, CANCELED and PENDING claims are never counted. The DROP in the same transaction, standalone drops (ROSTER), lineup changes, drafts and trades have no such ADD item and do not count. Each ADD item is one move, so a player dropped and picked up again in the same week counts twice (this happens a few times a year). The acquiring team comes from the item's `toTeamId` (2018 waivers carry a bogus transaction `teamId`), and the team's manager slug comes from the normal owner mapping, so merged owner ids (Kathleen and Thomas George) and Gabby's two accounts are one manager.

Incomplete data detection: the weekly transaction request is one call per scoring period. For a season ESPN really keeps, every period has at least one transaction record of any type (roster moves and lineup changes included). A season is "not available" when no weekly data was fetched or any period has no record at all (the newest period of an in-progress season is exempt). 2016 and 2017 return no transaction records in any week. Cross-check done once on the cached lineups: a player who appears in a team's lineup and was not there the week before should match an ADD or trade within one week; 2018 to 2026 have 0 to 2 unmatched arrivals per season, 2016 and 2017 have 349 and 430, so their silence is missing data rather than quiet seasons.

**Power rankings** (`scripts/hof/power_rankings.py`). As of week W, the latest regular-season week whose games are all final. Components over weeks 1..W: season points for; all-play win % (each week every team plays all 11 others, ties count half); recent form = average score of weeks W-2..W; actual win %. Each component is min-max normalized across the teams that week (best 1, worst 0, linear between; all equal gives 0.5). Min-max was chosen over percentile rank because it keeps the size of gaps (a 200-point PF lead counts more than a 2-point one) and over z-scores because it stays on a fixed 0..1 scale. Score = 100 x (0.4 PF + 0.3 all-play + 0.2 form + 0.1 win %). Order by score (2 decimals), then PF, then team id. The reason line is "Nth in points, W-L all-play, <form>" where form is "hottest last 3", "coldest last 3" or "Nth in last 3 weeks" (all-play ties are folded into losses in the text only).
**Ranking history.** Every run (full, `--from-cache` or `--current-only`) loads the committed `power_rankings_history.json` (real data only) and adds the current season's week W if that season+week is not stored yet. Stored entries are never rewritten or dropped, including other seasons, so a rerun or a stat correction after the week is stored does not change history (the live `power_rankings.json` does reflect corrections). Weeks before the feature first ran are not invented: 2026 history starts at week 12. A new season gets a new key; old seasons stay in the file. `change` compares with the latest stored week before W. When the current season is not rebuilt in a run, the last rankings and predictions are carried over unchanged.
**Predictions** (`scripts/hof/predictions.py`). Only for the 12-team, 6-playoff-team format. Each team's weekly score ~ Normal(mean, sd) from its weeks 1..W, weight 0.5^((W - week)/4) (half-life 4 weeks). The weighted variance (bias-corrected with the effective sample size) is shrunk toward the league average with 3 pseudo-weeks. ESPN sends `totalProjectedPoints` only for the current matchup week; when both sides of an unplayed game have one, that game's means are 75% model + 25% ESPN. 10,000 runs: every undecided regular-season game in the ESPN schedule is simulated, decided games keep their result; seeds by wins (ties half), then points for, then team id (the standings order). Then the playoffs with the league rules: Winners round 1 3v6 and 4v5 (1 and 2 bye), round 2 seed 1 v the lowest remaining seed, 5th place game between the round 1 losers in round 2's week, final and 3rd place game in week 3; Losers 9v12 and 10v11 (7 and 8 bye), seed 7 v the lowest remaining seed, 5th place game in round 2's week, final and 3rd place game. A playoff game that is final on ESPN between the same two teams in that week uses the real winner. Draft choices: Losers 1st-6th = 1-6, Winners 6th..1st = 7-12, with the non-money rule from 2026 (Winners 5th/6th game winner 7, loser 8), the same as `compute_draft_order`. The RNG is `random.Random` seeded with the first 64 bits of SHA-256 over the inputs (model parameters, remaining games, records, known playoff results), so unchanged data gives byte-identical output. The most likely bracket seeds teams by average simulated seed and advances the team with the higher win probability. Runtime about 0.5 s locally. Limits shown on the page: no injuries, byes, trades or player news.
**Luck index** (`luck.py`). Each decided regular-season week, expected wins for a team = (all-play wins + 0.5 x all-play ties) / number of opponents that week. Luck = actual wins (a tie counts half) minus the season sum of expected wins. Byes are not opponents, so luck sums to zero within a season. All-time per manager sums seasons.
**Weekly awards** (`weekly_awards.py`). High and low score use per-period points, so each week of a two-week playoff game counts on its own (same rows as the record book, with `period_scores.json`). Blowout, closest game, most points in a loss and fewest points in a win use the decided matchup totals under the matchup week and skip ties. Byes never win an award.
**Counting playoff games** (`playoffs.py`). A playoff game counts when it is a matchup of the season's Winners or Losers bracket in `brackets.json` (byes are not games) or the 3rd place game between the semifinal losers. Each bracket matchup claims one ESPN game between the same two teams: rule-based matchups (2024 on) in their own week, older ones the earliest unclaimed meeting. ESPN plays the 5th/6th place pairs twice; the first meeting is the bracket game and the second is never claimed, so it is ignored. ESPN games outside the bracket (for example 2018's 5th-8th consolation games) do not count.

**Playoff power rankings** (`playoff_power.py`, rule-based `dual6` seasons only). The regular-season ranking stops at the last regular-season week (`completed_week` only looks at regular-season games) and is frozen. After each playoff week W whose counting games are all final, the teams with a counting bracket game scheduled after W are ranked; the others are listed as eliminated with the place their last placement game decided (W-R3-M1 1/2, W-PLACE-3 3/4, W-PLACE-5 5/6, L-R3-M1 7/8, L-PLACE-3 9/10, L-PLACE-5 11/12). Same weights as the regular season (40/30/20/10) so the two are comparable, with playoffs included: points per game over regular-season weeks and counting playoff scoring periods (per game, because seeds 1, 2, 7 and 8 have a round-1 bye and a total would punish the bye); all-play where each week a team meets every other team that played that week (12 teams in the regular season, the 8 or 12 teams with a counting game in a playoff week); recent form = average of the team's last 3 played weeks (a bye is skipped, not a zero); win % with counting playoff games. Each part is min-max normalized across the teams still playing, so the score compares the field with itself. Ties order by score, then points per game, then team id. `previous_rank` is the latest stored playoff week before W, or the latest stored regular-season week for the first playoff week, re-ranked among the teams in the field now, so teams leaving the field do not read as moves for the rest. After the last week nobody is ranked and no history entry is stored. Alternatives considered: playoff results only (2-3 games, too noisy), and keeping the regular-season ranking with eliminated teams removed (ignores playoff games entirely).

**Lineup efficiency** (`lineup.py`). Slots come from the season's `lineup_slots` (ESPN lineupSlotCounts): QB, RB, WR, TE, K, D/ST, RB/WR (3), WR/TE (5), OP (7, QB/RB/WR/TE) and FLEX (23, RB/WR/TE). Bench (20) and IR (21) are not starting slots, and IR players are excluded from the pool. The optimal lineup is an exact maximum-weight assignment (Hungarian algorithm), not greedy, so flex and combo slots go where they add the most. A slot nobody eligible can fill stays empty at 0 points. Position comes from the season's players, then the position ESPN sent with the lineup row, then the single-position slot the player started in, and negative ids are D/ST. **Unknown-position lower bound:** a player whose position is still unknown is left out of the pool unless he started (a starter always keeps his own slot, so optimal is never below actual); his count is stored as `unknown_players` per team-week and the optimal lineup is a lower bound whenever it is above zero. Efficiency = actual / optimal. Only regular-season weeks with a decided game count in the regular-season numbers. The `playoffs` section applies the same logic (same slots, same unknown-player lower bound, same stat-correction count against the official per-period score) to the decided counting playoff games (see Counting playoff games), per scoring period; a team on a bye has no playoff team-week. The all-time playoff table and the biggest playoff blunder are built from the playoff sections only, with the same `MIN_SEASONS_ALL_TIME` filter. A season whose cache has no bench rows (2016 and 2017) is not available. Team-weeks where the lineup sum differs from the official score by more than 0.5 (stat corrections) are counted in `score_mismatch_weeks`.
**Draft board and tendencies** (`draft_board.py`). Every pick with round, pick, manager, player, position and price (auction only). Players ESPN no longer names show as "Unknown player (ESPN id N)" and are counted in `missing_names`. Tendencies: pick counts by position in rounds 1 and 2, overall and by year, and the average overall pick of a manager's first QB, TE, K and D/ST, averaged over seasons. Picks of unknown position are excluded and counted. The next draft order is the bracket's `draft_order_next` with each choice marked confirmed (from `legacy_overrides.json`) or computed.
**Predictions history.** Same pattern as the ranking history: `predictions.merge_history` adds an in-progress week's playoff and title odds only if that season and week is not stored, never changes stored entries, keeps old seasons, starts a new list for a new season and does not back-fill.
**Head-to-head** (`head_to_head.py`). Every decided game, regular season and playoffs, counted for each side by manager slug (merged owners are one manager; byes, undecided games and unmapped owners are skipped). A tie is half a win. Nemesis is the opponent with the worst win percentage and favorite victim the best, among opponents met at least `MIN_GAMES_RIVALRY = 5` times (exported as `head_to_head.min_games` in `rules.json`); ties go to the opponent with more games, then the lower slug. An active manager (a team in `current_year`, computed by `active_managers` from that season's model on every run, so it follows rollover and `--current-only`) picks only among opponents who are also active; even a .500 record can be the nemesis. A former manager picks among every qualifying opponent. `pipeline.build_outputs` passes `current_year`; the profile labels the cards "Nemesis (among current members)" and "Favorite victim (among current members)" when `rival_pool` is `"current_members"`, and the opponent table is unchanged. Only qualifying opponents (see All-time eligibility) are rows, nemesis or victim, and a non-qualifying manager's own entry has no nemesis or victim; games between qualifying managers count in every season.

**All-time eligibility** (`eligibility.py`). `MIN_SEASONS_ALL_TIME = 3`. A manager qualifies when they had a team in at least 3 seasons, the season in progress included, counted by mapped slug (merged accounts are one manager; unmapped owners never qualify). `pipeline.build_outputs` computes the set once from every season model (rebuilt and carried) and passes it to head-to-head, the all-time parts of luck, lineup efficiency, waiver activity and median standings, draft tendencies, and `build_managers`, which writes `all_time_eligible`. Per-season tables, single-week and single-season records, the luckiest and unluckiest season picks and the biggest bench blunder are single-season data and keep everyone. `median.all_time_from` still returns every manager's totals for profile career lines, and only the leaderboard is filtered. The frontend reads `all_time_eligible` and `rules.all_time.min_seasons` (`getAllTimeEligibleIds`, `getMinSeasonsAllTime`) and shows `AllTimeNote` on each affected page; the Managers page moves non-qualifying managers to a "Former members" table and profiles of non-qualifying managers hide the nemesis and favorite victim section. Per-season early-round draft counts on Draft Day come from each season's picks, so they include everyone.
## 5. Frontend design
- **Navigation** (`src/components/Nav.tsx`, `NAV_SECTIONS`): five sections (Home, This Season, History, Draft & Waivers, League), each with sub-tabs, matched by longest pathname prefix. Mobile first: a fixed bottom bar of the five sections (44px targets, safe-area padding, body padded so it never covers content) and a swipeable sub-tab pill row with the active pill scrolled into view. From `sm` up, sections and sub-tabs are two rows in the header. `aria-current="page"` marks the active section and sub-tab, and each row is a labelled `nav` landmark. Routes did not change.
- **New pages**, all built from the files above at build time: `/luck`, `/awards` (`?season=&week=`), `/lineup-efficiency`, `/lineup-efficiency/all-time`, `/draft-day`, `/managers` and `/managers/[slug]` (`generateStaticParams`, `dynamicParams = false`), `/constitution`. The Power Rankings page gains an odds chart (`OddsChart.tsx`, SVG plus a data table) and the Trophy Room a current-week awards card. Manager names across the site go through `ManagerLink`.
- **Constitution** (`Constitution.tsx`): money (pots and prizes per season from `legacy_overrides.json`), playoffs and tiebreakers, draft order, scoring and records (with `ScoringEras`) and how the site works. Thresholds come from `rules.json`. Linked from the footer and the League section.
- **Power Rankings page** (`/power-rankings`, `src/components/PowerRankings.tsx`): rankings list (rank, change badge, score, reason, points for, all-play, last 3 average, record), a week-by-week rank table from the history, the formula, then predictions (playoff and title odds, seed odds grid, most likely bracket, draft pick odds, model notes) with an "as of" time in US Central. Wide tables scroll inside a focusable `role="region"`. When the season is final the predictions section shows the final results instead of odds. Sections are hidden when the files are not for the current season (`visiblePowerRankings`, `visiblePredictions`). The Trophy Room shows the top 3 with a link.
- **Standings page** (`/standings`): one regular season table per season (rank, manager, team, record, win %, PF, PA, playoff result, finish) with the season selector and the playoff cutoff note. Built by `standingsSeasonViews()` in `src/lib/views.ts` from `seasons.json`. The table sits in an `overflow-x-auto` wrapper, so a narrow screen scrolls the table, not the page.

- Server Components read JSON via `src/lib/data.ts` (typed imports, validated at build time). Client Components only for interactivity: season selector, sortable table, H2H selector, bracket hover/focus highlighting.
- Season state lives in the URL query string (`?season=2024`) so views are linkable. Pages use `useSearchParams` in a Suspense boundary, and remain statically exportable.
- **BracketTree**: CSS grid, columns are rounds, SVG or CSS connector lines between matchups. Byes rendered as a seed card in round 2. Mobile: horizontal scroll with snap, with a list view fallback.
- **StandingsTable**: sortable headers (`aria-sort`), sticky first column, collapses into cards below `md`.
- **Badges**: emerald up arrow `▲ +2`, rose down arrow `▼ -3`, neutral dash. Gold for champions and dollar amounts.
- Theme: Tailwind with `slate-950` background, `amber-400/500` accent, `emerald-400`, `rose-400`. Display font for headings, tabular numbers for scores.
- `MockBadge` appears in the layout when any loaded file has `meta.is_mock`.

**Season and schedule defaults.** `nfl_season(today)` in `scripts/hof/config.py` returns the year when the month is August or later, otherwise the previous year. `END_YEAR` and `CURRENT_YEAR` default to it when unset; values from `.env` or the CI environment win. The workflow no longer sets `CURRENT_YEAR`, and its cron is `0 11 * * 1,2,5` (Monday for Sunday games, Tuesday for corrections, Friday for Thursday night). A season with no `legacy_overrides.json` entry builds with `buy_in` 0 and no payouts. Yearly steps are in `NEXT_SEASON.md`.

## 6. Testing
- Python: pytest with fixtures for owner matching, all-time eligibility (merged accounts, in-progress season, nemesis and victim filtering, all-time tables), head-to-head rival pools (active vs former managers, former opponents excluded for active managers, rollover), median math, bracket reconstruction, payout sum validation, steal/bust selection.
- TypeScript: Vitest for selectors (net profit, win %, H2H aggregation), and a data validation test that checks every JSON file against its schema, payouts against pot, and Bob's 300.8 record.
- `next build` and `tsc --noEmit` and lint run in CI.

## 7. Risks
- ESPN has no data for 2015 ('Not Found'), so the site starts at 2016.
- ESPN pre-2018 data may lack lineup detail, so waivers and steals may be partial for those years. The UI shows "not available" for missing data rather than empty lists.
- ESPN may change its API. The raw responses are cached under `scripts/.cache/` (gitignored) to avoid refetching.
- Placeholder owner IDs must be replaced on first real run. The script reports unmatched owners.
