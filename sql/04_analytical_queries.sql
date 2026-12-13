-- =============================================================================
-- IPL Player Performance Dashboard — Analytical & Edge-Case Audit Queries
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. VERIFY 5 BENCHMARK PLAYERS AGAINST OFFICIAL IPL STATS
--    (Virat Kohli, MS Dhoni, Rohit Sharma, David Warner, Jasprit Bumrah)
-- -----------------------------------------------------------------------------
SELECT
    player_name,
    primary_role,
    total_matches,
    bat_innings,
    bat_not_outs,
    total_runs,
    balls_faced,
    batting_avg,
    bat_strike_rate,
    high_score_display,
    fifties,
    hundreds,
    career_runs_rank,
    bowl_innings,
    overs_bowled,
    runs_conceded,
    total_wickets,
    economy_rate,
    bowling_avg,
    career_wickets_rank
FROM vw_player_summary_cards
WHERE player_name IN (
    'V Kohli', 'MS Dhoni', 'RG Sharma', 'DA Warner', 'JJ Bumrah'
)
ORDER BY total_runs DESC;

-- -----------------------------------------------------------------------------
-- 2. TOP PERFORMERS BY SEASON (ORANGE CAP & PURPLE CAP LEADERS)
-- -----------------------------------------------------------------------------
-- Orange Cap (Top Batter per Season)
SELECT
    season,
    player_name,
    innings,
    not_outs,
    total_runs,
    batting_avg,
    strike_rate,
    fifties,
    hundreds
FROM vw_batting_season_stats
WHERE season_rank_tiebroken = 1
ORDER BY season DESC;

-- Purple Cap (Top Bowler per Season)
SELECT
    season,
    player_name,
    innings,
    overs_bowled,
    runs_conceded,
    total_wickets,
    economy_rate,
    bowling_avg
FROM vw_bowling_season_stats
WHERE season_rank_tiebroken = 1
ORDER BY season DESC;

-- -----------------------------------------------------------------------------
-- 3. EDGE-CASE AUDIT #1: NOT-OUT INNINGS IMPACT ON BATTING AVERAGE
--    Demonstrates why dividing by Innings instead of Dismissals severely
--    under-reports finishers like MS Dhoni, and how 0-dismissal players behave.
-- -----------------------------------------------------------------------------
SELECT
    player_name,
    innings,
    not_outs,
    dismissals,
    total_runs,
    batting_avg                                    AS official_avg_by_dismissals,
    ROUND(total_runs / NULLIF(innings, 0), 2)      AS naive_avg_by_innings,
    ROUND(batting_avg - (total_runs / NULLIF(innings, 0)), 2) AS not_out_avg_boost
FROM vw_batting_career_stats
WHERE player_name IN ('MS Dhoni', 'V Kohli', 'RG Sharma', 'DA Warner', 'JJ Bumrah')
ORDER BY not_out_avg_boost DESC NULLS LAST;

-- Undefeated Players (0 dismissals across career -> official batting_avg MUST be NULL)
SELECT
    player_name,
    innings,
    not_outs,
    dismissals,
    total_runs,
    batting_avg,
    strike_rate
FROM vw_batting_career_stats
WHERE dismissals = 0
  AND total_runs > 0
ORDER BY total_runs DESC
FETCH FIRST 15 ROWS ONLY;

-- -----------------------------------------------------------------------------
-- 4. EDGE-CASE AUDIT #2: TIES IN RANK (RANK vs. DENSE_RANK vs. TIE-BREAKER)
--    Finds Top-10 season batting/bowling ties where two players share identical
--    primary totals (runs or wickets) in the same season.
-- -----------------------------------------------------------------------------
-- Batting Season Ties (Top 15)
SELECT
    b.season,
    b.player_name,
    b.total_runs,
    b.strike_rate,
    b.batting_avg,
    b.season_rank_std,
    b.season_rank_dense,
    b.season_rank_tiebroken
FROM vw_batting_season_stats b
WHERE b.season_rank_dense <= 15
  AND EXISTS (
      SELECT 1 FROM vw_batting_season_stats b2
      WHERE b2.season = b.season
        AND b2.total_runs = b.total_runs
        AND b2.player_id <> b.player_id
  )
ORDER BY b.season DESC, b.total_runs DESC, b.season_rank_tiebroken ASC;

-- Bowling Season Ties (Top 10)
SELECT
    w.season,
    w.player_name,
    w.total_wickets,
    w.economy_rate,
    w.bowling_avg,
    w.season_rank_std,
    w.season_rank_dense,
    w.season_rank_tiebroken
FROM vw_bowling_season_stats w
WHERE w.season_rank_dense <= 10
  AND EXISTS (
      SELECT 1 FROM vw_bowling_season_stats w2
      WHERE w2.season = w.season
        AND w2.total_wickets = w.total_wickets
        AND w2.player_id <> w.player_id
  )
ORDER BY w.season DESC, w.total_wickets DESC, w.season_rank_tiebroken ASC;

-- -----------------------------------------------------------------------------
-- 5. EDGE-CASE AUDIT #3: MISSING / ZERO BALLS DATA HANDLING
--    Verifies NULLIF guards return NULL Strike Rate / Economy instead of
--    ORA-01476 division-by-zero errors when a batter faced only wides/0 balls.
-- -----------------------------------------------------------------------------
SELECT
    player_name,
    innings,
    not_outs,
    total_runs,
    balls_faced,
    batting_avg,
    strike_rate
FROM vw_batting_career_stats
WHERE balls_faced = 0 OR balls_faced IS NULL
ORDER BY innings DESC;

-- -----------------------------------------------------------------------------
-- 6. PLAYER COMPARISON QUERY (Side-by-Side Phase Breakdown)
-- -----------------------------------------------------------------------------
SELECT
    player_name,
    match_phase,
    bat_runs,
    bat_balls,
    bat_strike_rate,
    bat_boundaries
FROM vw_player_phase_splits
WHERE player_name IN ('V Kohli', 'RG Sharma')
ORDER BY player_name, CASE match_phase WHEN 'Powerplay' THEN 1 WHEN 'Middle' THEN 2 ELSE 3 END;
