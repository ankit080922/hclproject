# Problem Statement & KPI Definitions — IPL Player Performance Dashboard

## 1. Domain & Business Context
**Domain:** Sports & Entertainment (Franchise T20 Cricket — Indian Premier League, 2008–2024)

Franchise analysts, scouting teams, broadcasters, and fantasy-sports platforms rely on granular ball-by-ball telemetry to evaluate player consistency, match-winning impact, and phase specialization (Powerplay, Middle Overs, Death Overs). Raw IPL datasets sourced from Kaggle/Cricsheet contain delivery-level logs across 1,000+ matches, but raw feeds suffer from franchise name changes (e.g., *Delhi Daredevils* → *Delhi Capitals*, *Kings XI Punjab* → *Punjab Kings*, *Royal Challengers Bangalore* → *Royal Challengers Bengaluru*), inconsistent venue/city labels, extra-ball accounting nuances (wides vs. no-balls vs. byes/leg-byes), and missing or edge-case records (players with 0 dismissals / infinite batting average, tied rankings across seasons, or missing/corrupt delivery ball counts).

## 2. Problem Statement
Build an end-to-end, industry-grade analytics pipeline and interactive Power BI dashboard that:
1. **Cleans and normalizes** raw Kaggle IPL match and ball-by-ball CSVs into a **Star Schema** using Python.
2. **Persists and ranks** batting and bowling aggregates in **Oracle SQL** with mathematically accurate handling of **Not-Out innings**, **ranking ties** (`RANK()` vs. `DENSE_RANK()`), and **missing/zero ball counts** (`NULLIF`).
3. **Verifies accuracy** by auditing computed career totals (Matches, Innings, Not-Outs, Runs, Batting Average, Strike Rate, Wickets, Economy) for **5 benchmark IPL players** against official IPL/ESPNcricinfo records.
4. **Delivers interactive decision support** via Power BI player cards, season slicers, top-performer leaderboards, drill-down views, and a dedicated **Player Comparison** page.

---

## 3. Official KPI Definitions & Formulas

### A. Batting KPIs

| KPI | Official Cricket Definition | SQL / DAX Formula | Edge-Case Handling |
| :--- | :--- | :--- | :--- |
| **Innings (Inn)** | Distinct matches in which the batter faced at least 1 delivery or was at the non-striker's end and dismissed. | `COUNT(DISTINCT match_id)` where batter appears as `batter` or `player_dismissed` | Exclude Super Over deliveries (`is_super_over = 0`) per official IPL career records. |
| **Not Outs (NO)** | Innings in which the batter was not dismissed (`Innings - Dismissals`). | `Innings - Dismissals` | A batter dismissed `0` times in an innings (even if out in another) earns `1` Not Out for that match. |
| **Dismissals (Outs)** | Count of deliveries where `player_dismissed = batter` (excluding `retired hurt`). | `SUM(CASE WHEN player_dismissed = batter AND dismissal_kind <> 'retired hurt' THEN 1 ELSE 0 END)` | `retired hurt` does **not** count as a dismissal in official cricket averages; `retired out` **does**. |
| **Runs Scored** | Sum of `batsman_runs` (excludes wides, byes, leg-byes, and penalty runs). | `SUM(batsman_runs)` | Super Over runs are excluded from official IPL career totals. |
| **Balls Faced (BF)** | Valid deliveries faced by the batter: includes legal balls and **no-balls**, excludes **wides**. | `SUM(CASE WHEN extras_type <> 'wides' OR extras_type IS NULL THEN 1 ELSE 0 END)` | Missing/null `extras_type` treated as legal ball; if `BF = 0` or `NULL`, Strike Rate returns `NULL`. |
| **Batting Average (Avg)** | Runs scored per dismissal. | `Runs / NULLIF(Dismissals, 0)` | If `Dismissals = 0` (all innings Not Out), Batting Average is undefined (`NULL` / displayed as `—` or `*`), **never** `Runs / Innings`. |
| **Batting Strike Rate (SR)** | Runs scored per 100 balls faced. | `(Runs * 100.0) / NULLIF(Balls_Faced, 0)` | Protected against division by zero / missing balls via `NULLIF`. |
| **High Score (HS)** | Maximum runs in a single innings, annotated with `*` if Not Out. | `MAX(innings_runs)` + `*` flag if not dismissed in that innings | Ties resolved by preferring Not Out (`100* > 100`). |
| **50s / 100s** | Count of innings with `50 <= runs <= 99` and `runs >= 100`. | Conditional `COUNT` on match-innings grain | Computed at `(match_id, batter)` grain, never raw delivery grain. |
| **Boundary %** | Share of total runs scored via 4s and 6s. | `((4s * 4 + 6s * 6) * 100.0) / NULLIF(Runs, 0)` | Count `batsman_runs = 4` and `6` (exclude overthrows/extras if flagged, or track `batsman_runs IN (4,6)`). |

### B. Bowling KPIs

| KPI | Official Cricket Definition | SQL / DAX Formula | Edge-Case Handling |
| :--- | :--- | :--- | :--- |
| **Legal Balls Bowled** | Deliveries excluding **wides** and **no-balls** (byes and leg-byes count as legal balls). | `SUM(CASE WHEN extras_type NOT IN ('wides','noballs') OR extras_type IS NULL THEN 1 ELSE 0 END)` | Missing/null `extras_type` treated as legal delivery. |
| **Overs Bowled** | Standard cricket notation (`completed_overs.remaining_balls`, e.g., `3.4`). | `FLOOR(Legal_Balls / 6) + MOD(Legal_Balls, 6) / 10.0` | Calculations (Economy, SR) always use exact decimal overs `Legal_Balls / 6.0`, never `3.4`. |
| **Runs Conceded** | Sum of `batsman_runs` + `wides` + `noballs` (excludes `byes`, `legbyes`, `penalty`). | `SUM(total_runs - CASE WHEN extras_type IN ('byes','legbyes','penalty') THEN extra_runs ELSE 0 END)` | Critical IPL rule: byes/leg-byes do **not** charge the bowler. |
| **Wickets (Wkts)** | Dismissals credited to the bowler (`bowled`, `caught`, `lbw`, `stumped`, `caught and bowled`, `hit wicket`). | `SUM(CASE WHEN is_wicket = 1 AND dismissal_kind IN (...) THEN 1 ELSE 0 END)` | Excludes `run out`, `retired hurt`, `retired out`, `obstructing the field`. |
| **Bowling Economy (Econ)** | Average runs conceded per over. | `Runs_Conceded / NULLIF(Legal_Balls / 6.0, 0)` | Protected against missing/0 balls via `NULLIF`. |
| **Bowling Average** | Runs conceded per wicket taken. | `Runs_Conceded / NULLIF(Wickets, 0)` | Returns `NULL` when `Wickets = 0`. |
| **Bowling Strike Rate** | Legal balls bowled per wicket taken. | `Legal_Balls / NULLIF(Wickets, 0)` | Returns `NULL` when `Wickets = 0`. |
| **Dot Ball %** | Percentage of legal balls where 0 runs are conceded (or 0 total runs). | `(Dot_Balls * 100.0) / NULLIF(Legal_Balls, 0)` | Computed on legal deliveries. |

### C. Ranking & Tie-Breaking Rules
1. **Standard Competition vs. Dense Ranking**:
   - Use `DENSE_RANK()` when awarding **Top Performers / Cap Standings** (so tied 2nd place still leaves 3rd place as `#3`), and `RANK()` where strict competition order is required (e.g., `1, 2, 2, 4`).
   - Both `RANK()` and `DENSE_RANK()` are exposed in SQL views alongside explicit **cricket tie-breakers**:
     - **Batting Rank Tie-Breaker:** `ORDER BY runs DESC, strike_rate DESC, batting_avg DESC, player_name ASC`
     - **Bowling Rank Tie-Breaker:** `ORDER BY wickets DESC, economy_rate ASC, bowling_avg ASC, player_name ASC`

---

## 4. Measurable Acceptance Criteria
1. **5-Player Stat Verification**: Runs, Not-Outs, Batting Average, Strike Rate (and Wickets/Economy for bowlers) verified for **Virat Kohli, MS Dhoni, Rohit Sharma, David Warner, and Jasprit Bumrah** against official IPL records, with exact explanations for any dataset boundary differences (e.g. 2008–2024 cutoff vs. live 2025/2026 seasons or Cricsheet historical corrections).
2. **Edge-Case Integrity**: Automated verification passes for:
   - Not-out innings impact on Batting Average (`0` dismissals → `NULL` avg, not zero-division error).
   - Tied ranks in season leaderboards (verified `RANK()` vs. `DENSE_RANK()` outputs).
   - Missing or zero balls faced/bowled (`NULLIF` guards prevent runtime crashes and `Inf`/`NaN` pollution).
3. **Top Performers by Season**: Dynamic season leaderboard showing Orange Cap (runs) & Purple Cap (wickets) leaders across all IPL seasons (2008–2024).
4. **Player Comparison Page**: Side-by-side comparison of any two players across career totals, phase-wise strike rate/economy (Powerplay / Middle / Death), and season-by-season trajectory.
