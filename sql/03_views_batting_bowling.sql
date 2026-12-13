-- =============================================================================
-- IPL Player Performance Dashboard — Oracle SQL Analytical Views
-- Target RDBMS : Oracle Database 19c / 21c / 23c
-- Highlights   :
--   1. Accurate Not-Out accounting (Innings vs. Dismissals, excluding retired hurt)
--   2. Safe division via NULLIF to handle missing/zero balls & 0-dismissal players
--   3. Dual ranking (RANK vs. DENSE_RANK) with deterministic cricket tie-breakers
-- =============================================================================

-- -----------------------------------------------------------------------------
-- VIEW 1: Match-Innings Grain Batting Log (Foundation for 50s/100s/HS/Not-Outs)
-- Note: Includes players who only appeared as non_striker and got run out!
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_batting_match_innings AS
WITH batter_appearances AS (
    -- Every match where player faced a ball OR was dismissed at either end
    SELECT
        f.match_id,
        m.season,
        f.batter_id AS player_id,
        f.batting_team_id AS team_id
    FROM fact_deliveries f
    JOIN dim_match m ON m.match_id = f.match_id
    WHERE f.is_super_over = 0
    UNION
    SELECT
        f.match_id,
        m.season,
        f.player_dismissed_id AS player_id,
        f.batting_team_id AS team_id
    FROM fact_deliveries f
    JOIN dim_match m ON m.match_id = f.match_id
    WHERE f.is_super_over = 0
      AND f.is_wicket = 1
      AND f.player_dismissed_id IS NOT NULL
),
batting_runs_balls AS (
    SELECT
        f.match_id,
        f.batter_id AS player_id,
        SUM(f.batsman_runs) AS runs_scored,
        SUM(f.is_batter_ball) AS balls_faced,
        SUM(CASE WHEN f.batsman_runs = 4 THEN 1 ELSE 0 END) AS fours,
        SUM(CASE WHEN f.batsman_runs = 6 THEN 1 ELSE 0 END) AS sixes,
        SUM(CASE WHEN f.is_batter_ball = 1 AND f.batsman_runs = 0 THEN 1 ELSE 0 END) AS dot_balls_faced
    FROM fact_deliveries f
    WHERE f.is_super_over = 0
    GROUP BY f.match_id, f.batter_id
),
batting_dismissals AS (
    SELECT
        f.match_id,
        f.player_dismissed_id AS player_id,
        MAX(CASE WHEN f.dismissal_kind <> 'retired hurt' THEN 1 ELSE 0 END) AS is_out
    FROM fact_deliveries f
    WHERE f.is_super_over = 0
      AND f.is_wicket = 1
      AND f.player_dismissed_id IS NOT NULL
    GROUP BY f.match_id, f.player_dismissed_id
)
SELECT
    ba.match_id,
    ba.season,
    ba.player_id,
    ba.team_id,
    NVL(rb.runs_scored, 0)     AS runs_scored,
    NVL(rb.balls_faced, 0)     AS balls_faced,
    NVL(rb.fours, 0)           AS fours,
    NVL(rb.sixes, 0)           AS sixes,
    NVL(rb.dot_balls_faced, 0) AS dot_balls_faced,
    NVL(bd.is_out, 0)          AS is_out,
    CASE WHEN NVL(bd.is_out, 0) = 0 THEN 1 ELSE 0 END AS is_not_out
FROM batter_appearances ba
LEFT JOIN batting_runs_balls rb
    ON rb.match_id = ba.match_id AND rb.player_id = ba.player_id
LEFT JOIN batting_dismissals bd
    ON bd.match_id = ba.match_id AND bd.player_id = ba.player_id;

-- -----------------------------------------------------------------------------
-- VIEW 2: Career Batting Leaderboard (Handles Not-Outs, Ties, Missing Balls)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_batting_career_stats AS
WITH agg AS (
    SELECT
        p.player_id,
        p.player_name,
        p.primary_role,
        COUNT(DISTINCT bmi.match_id) AS innings,
        SUM(bmi.is_not_out)          AS not_outs,
        SUM(bmi.is_out)              AS dismissals,
        SUM(bmi.runs_scored)         AS total_runs,
        SUM(bmi.balls_faced)         AS balls_faced,
        MAX(bmi.runs_scored)         AS high_score,
        MAX(CASE WHEN bmi.is_not_out = 1 THEN bmi.runs_scored ELSE -1 END) AS high_score_no,
        SUM(bmi.fours)               AS total_fours,
        SUM(bmi.sixes)               AS total_sixes,
        SUM(CASE WHEN bmi.runs_scored BETWEEN 50 AND 99 THEN 1 ELSE 0 END) AS fifties,
        SUM(CASE WHEN bmi.runs_scored >= 100 THEN 1 ELSE 0 END)          AS hundreds,
        SUM(CASE WHEN bmi.runs_scored = 0 AND bmi.is_out = 1 THEN 1 ELSE 0 END) AS ducks
    FROM dim_player p
    JOIN vw_batting_match_innings bmi ON bmi.player_id = p.player_id
    GROUP BY p.player_id, p.player_name, p.primary_role
),
metrics AS (
    SELECT
        a.*,
        -- Official Batting Average: NULL if 0 dismissals (all innings Not Out)
        ROUND(a.total_runs / NULLIF(a.dismissals, 0), 2) AS batting_avg,
        -- Strike Rate: NULL if 0 or missing balls faced
        ROUND((a.total_runs * 100.0) / NULLIF(a.balls_faced, 0), 2) AS strike_rate,
        ROUND(((a.total_fours * 4 + a.total_sixes * 6) * 100.0) / NULLIF(a.total_runs, 0), 2) AS boundary_pct,
        CASE
            WHEN a.high_score_no = a.high_score THEN TO_CHAR(a.high_score) || '*'
            ELSE TO_CHAR(a.high_score)
        END AS high_score_display
    FROM agg a
)
SELECT
    m.*,
    RANK()       OVER (ORDER BY m.total_runs DESC) AS runs_rank_std,
    DENSE_RANK() OVER (ORDER BY m.total_runs DESC) AS runs_rank_dense,
    ROW_NUMBER() OVER (
        ORDER BY m.total_runs DESC, NVL(m.strike_rate, 0) DESC, NVL(m.batting_avg, 0) DESC, m.player_name ASC
    ) AS runs_rank_tiebroken
FROM metrics m;

-- -----------------------------------------------------------------------------
-- VIEW 3: Season Batting Leaderboard (Orange Cap & Tie Analysis)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_batting_season_stats AS
WITH agg AS (
    SELECT
        bmi.season,
        p.player_id,
        p.player_name,
        COUNT(DISTINCT bmi.match_id) AS innings,
        SUM(bmi.is_not_out)          AS not_outs,
        SUM(bmi.is_out)              AS dismissals,
        SUM(bmi.runs_scored)         AS total_runs,
        SUM(bmi.balls_faced)         AS balls_faced,
        MAX(bmi.runs_scored)         AS high_score,
        SUM(bmi.fours)               AS total_fours,
        SUM(bmi.sixes)               AS total_sixes,
        SUM(CASE WHEN bmi.runs_scored BETWEEN 50 AND 99 THEN 1 ELSE 0 END) AS fifties,
        SUM(CASE WHEN bmi.runs_scored >= 100 THEN 1 ELSE 0 END)          AS hundreds
    FROM vw_batting_match_innings bmi
    JOIN dim_player p ON p.player_id = bmi.player_id
    GROUP BY bmi.season, p.player_id, p.player_name
),
metrics AS (
    SELECT
        a.*,
        ROUND(a.total_runs / NULLIF(a.dismissals, 0), 2)            AS batting_avg,
        ROUND((a.total_runs * 100.0) / NULLIF(a.balls_faced, 0), 2) AS strike_rate
    FROM agg a
)
SELECT
    m.*,
    RANK()       OVER (PARTITION BY m.season ORDER BY m.total_runs DESC) AS season_rank_std,
    DENSE_RANK() OVER (PARTITION BY m.season ORDER BY m.total_runs DESC) AS season_rank_dense,
    ROW_NUMBER() OVER (
        PARTITION BY m.season
        ORDER BY m.total_runs DESC, NVL(m.strike_rate, 0) DESC, NVL(m.batting_avg, 0) DESC, m.player_name ASC
    ) AS season_rank_tiebroken
FROM metrics m;

-- -----------------------------------------------------------------------------
-- VIEW 4: Match-Innings Grain Bowling Log (4W / 5W / Best Bowling Figures)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_bowling_match_innings AS
SELECT
    f.match_id,
    m.season,
    f.bowler_id AS player_id,
    f.bowling_team_id AS team_id,
    SUM(f.is_legal_ball)        AS legal_balls,
    SUM(f.bowler_runs_conceded) AS runs_conceded,
    SUM(f.is_bowler_wicket)     AS wickets,
    SUM(CASE WHEN f.is_legal_ball = 1 AND f.total_runs = 0 THEN 1 ELSE 0 END) AS dot_balls,
    SUM(CASE WHEN f.extras_type = 'wides' THEN 1 ELSE 0 END)   AS wides_conceded,
    SUM(CASE WHEN f.extras_type = 'noballs' THEN 1 ELSE 0 END) AS noballs_conceded
FROM fact_deliveries f
JOIN dim_match m ON m.match_id = f.match_id
WHERE f.is_super_over = 0
GROUP BY f.match_id, m.season, f.bowler_id, f.bowling_team_id;

-- -----------------------------------------------------------------------------
-- VIEW 5: Career Bowling Leaderboard (Economy, Average, SR, Ties, Missing Balls)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_bowling_career_stats AS
WITH agg AS (
    SELECT
        p.player_id,
        p.player_name,
        COUNT(DISTINCT bmi.match_id) AS innings,
        SUM(bmi.legal_balls)         AS legal_balls,
        SUM(bmi.runs_conceded)       AS runs_conceded,
        SUM(bmi.wickets)             AS total_wickets,
        SUM(bmi.dot_balls)           AS dot_balls,
        SUM(CASE WHEN bmi.wickets >= 4 AND bmi.wickets < 5 THEN 1 ELSE 0 END) AS four_wickets,
        SUM(CASE WHEN bmi.wickets >= 5 THEN 1 ELSE 0 END)                     AS five_wickets
    FROM dim_player p
    JOIN vw_bowling_match_innings bmi ON bmi.player_id = p.player_id
    GROUP BY p.player_id, p.player_name
),
metrics AS (
    SELECT
        a.*,
        FLOOR(a.legal_balls / 6) + (MOD(a.legal_balls, 6) / 10.0) AS overs_bowled,
        ROUND(a.runs_conceded / NULLIF(a.legal_balls / 6.0, 0), 2) AS economy_rate,
        ROUND(a.runs_conceded / NULLIF(a.total_wickets, 0), 2)     AS bowling_avg,
        ROUND(a.legal_balls / NULLIF(a.total_wickets, 0), 2)       AS bowling_sr,
        ROUND((a.dot_balls * 100.0) / NULLIF(a.legal_balls, 0), 2) AS dot_ball_pct
    FROM agg a
)
SELECT
    m.*,
    RANK()       OVER (ORDER BY m.total_wickets DESC) AS wickets_rank_std,
    DENSE_RANK() OVER (ORDER BY m.total_wickets DESC) AS wickets_rank_dense,
    ROW_NUMBER() OVER (
        ORDER BY m.total_wickets DESC, NVL(m.economy_rate, 999) ASC, NVL(m.bowling_avg, 999) ASC, m.player_name ASC
    ) AS wickets_rank_tiebroken
FROM metrics m;

-- -----------------------------------------------------------------------------
-- VIEW 6: Season Bowling Leaderboard (Purple Cap & Tie Analysis)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_bowling_season_stats AS
WITH agg AS (
    SELECT
        bmi.season,
        p.player_id,
        p.player_name,
        COUNT(DISTINCT bmi.match_id) AS innings,
        SUM(bmi.legal_balls)         AS legal_balls,
        SUM(bmi.runs_conceded)       AS runs_conceded,
        SUM(bmi.wickets)             AS total_wickets,
        SUM(bmi.dot_balls)           AS dot_balls
    FROM vw_bowling_match_innings bmi
    JOIN dim_player p ON p.player_id = bmi.player_id
    GROUP BY bmi.season, p.player_id, p.player_name
),
metrics AS (
    SELECT
        a.*,
        FLOOR(a.legal_balls / 6) + (MOD(a.legal_balls, 6) / 10.0) AS overs_bowled,
        ROUND(a.runs_conceded / NULLIF(a.legal_balls / 6.0, 0), 2) AS economy_rate,
        ROUND(a.runs_conceded / NULLIF(a.total_wickets, 0), 2)     AS bowling_avg,
        ROUND(a.legal_balls / NULLIF(a.total_wickets, 0), 2)       AS bowling_sr
    FROM agg a
)
SELECT
    m.*,
    RANK()       OVER (PARTITION BY m.season ORDER BY m.total_wickets DESC) AS season_rank_std,
    DENSE_RANK() OVER (PARTITION BY m.season ORDER BY m.total_wickets DESC) AS season_rank_dense,
    ROW_NUMBER() OVER (
        PARTITION BY m.season
        ORDER BY m.total_wickets DESC, NVL(m.economy_rate, 999) ASC, NVL(m.bowling_avg, 999) ASC, m.player_name ASC
    ) AS season_rank_tiebroken
FROM metrics m;

-- -----------------------------------------------------------------------------
-- VIEW 7: Phase-Wise Splits (Powerplay / Middle / Death) for Player Comparison
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_player_phase_splits AS
SELECT
    p.player_id,
    p.player_name,
    f.match_phase,
    SUM(f.batsman_runs) AS bat_runs,
    SUM(f.is_batter_ball) AS bat_balls,
    ROUND((SUM(f.batsman_runs) * 100.0) / NULLIF(SUM(f.is_batter_ball), 0), 2) AS bat_strike_rate,
    SUM(CASE WHEN f.batsman_runs IN (4, 6) THEN 1 ELSE 0 END) AS bat_boundaries
FROM fact_deliveries f
JOIN dim_player p ON p.player_id = f.batter_id
WHERE f.is_super_over = 0
GROUP BY p.player_id, p.player_name, f.match_phase;

-- -----------------------------------------------------------------------------
-- VIEW 8: Unified Power BI Player Summary Card View
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_player_summary_cards AS
SELECT
    p.player_id,
    p.player_name,
    p.primary_role,
    p.first_season,
    p.last_season,
    p.total_matches,
    NVL(b.innings, 0)         AS bat_innings,
    NVL(b.not_outs, 0)        AS bat_not_outs,
    NVL(b.total_runs, 0)      AS total_runs,
    NVL(b.balls_faced, 0)     AS balls_faced,
    b.batting_avg,
    b.strike_rate             AS bat_strike_rate,
    b.high_score_display,
    NVL(b.fifties, 0)         AS fifties,
    NVL(b.hundreds, 0)        AS hundreds,
    b.runs_rank_dense         AS career_runs_rank,
    NVL(w.innings, 0)         AS bowl_innings,
    NVL(w.overs_bowled, 0)    AS overs_bowled,
    NVL(w.runs_conceded, 0)   AS runs_conceded,
    NVL(w.total_wickets, 0)   AS total_wickets,
    w.economy_rate,
    w.bowling_avg,
    w.bowling_sr,
    w.wickets_rank_dense      AS career_wickets_rank
FROM dim_player p
LEFT JOIN vw_batting_career_stats b ON b.player_id = p.player_id
LEFT JOIN vw_bowling_career_stats w ON w.player_id = p.player_id;
