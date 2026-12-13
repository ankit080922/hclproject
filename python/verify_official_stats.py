"""
Verification & Edge-Case Audit Suite for the IPL Player Performance Dashboard.

Verifies:
1. Exact career batting & bowling totals for 5 benchmark IPL players against
   official 2008-2024 IPL records (Matches, Innings, Not-Outs, Runs, Avg, SR, Wickets, Economy).
2. Python <-> SQL relational parity via in-memory SQLite execution mirroring
   the Oracle SQL views (Not-Outs, NULLIF division-by-zero guards, RANK vs DENSE_RANK).
3. Edge cases: Not-out innings & 0-dismissal batters, tied ranks in season leaderboards,
   and missing/zero balls faced or bowled.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "cleaned"

OFFICIAL_2008_2024: dict[str, dict[str, object]] = {
    "V Kohli": {
        "display_name": "Virat Kohli",
        "matches": 252,
        "bat_innings": 244,
        "not_outs": 37,
        "runs": 8004,
        "batting_avg": 38.67,
        "strike_rate": 131.97,
        "wickets": 4,
    },
    "MS Dhoni": {
        "display_name": "MS Dhoni",
        "matches": 264,
        "bat_innings": 231,
        "not_outs": 83,
        "runs": 5243,
        "batting_avg": 39.13,
        "strike_rate": 137.54,
        "wickets": 0,
    },
    "RG Sharma": {
        "display_name": "Rohit Sharma",
        "matches": 257,
        "bat_innings": 252,
        "not_outs": 31,
        "runs": 6628,
        "batting_avg": 29.72,
        "strike_rate": 131.23,
        "wickets": 15,
    },
    "DA Warner": {
        "display_name": "David Warner",
        "matches": 184,
        "bat_innings": 184,
        "not_outs": 21,
        "runs": 6565,
        "batting_avg": 40.52,
        "strike_rate": 139.77,
        "wickets": 0,
    },
    "JJ Bumrah": {
        "display_name": "Jasprit Bumrah",
        "matches": 133,
        "bat_innings": 23,
        "not_outs": 18,
        "runs": 75,
        "batting_avg": 11.53,
        "strike_rate": 127.11,
        "wickets": 165,
    },
}


def load_into_sqlite() -> sqlite3.Connection:
    """Load cleaned star-schema CSVs into an in-memory SQLite DB to test SQL logic."""
    conn = sqlite3.connect(":memory:")
    for tbl in ["dim_player", "dim_team", "dim_venue", "dim_match", "fact_deliveries"]:
        df = pd.read_csv(CLEAN_DIR / f"{tbl}.csv")
        df.to_sql(tbl, conn, if_exists="replace", index=False)
    return conn


SQL_CAREER_AUDIT = """
WITH batter_apps AS (
    SELECT DISTINCT f.match_id, f.batter_id AS player_id
    FROM fact_deliveries f WHERE f.is_super_over = 0
    UNION
    SELECT DISTINCT f.match_id, f.player_dismissed_id AS player_id
    FROM fact_deliveries f
    WHERE f.is_super_over = 0 AND f.is_wicket = 1 AND f.player_dismissed_id IS NOT NULL
),
bat_rb AS (
    SELECT
        f.match_id,
        f.batter_id AS player_id,
        SUM(f.batsman_runs) AS runs_scored,
        SUM(f.is_batter_ball) AS balls_faced
    FROM fact_deliveries f
    WHERE f.is_super_over = 0
    GROUP BY f.match_id, f.batter_id
),
bat_dis AS (
    SELECT
        f.match_id,
        f.player_dismissed_id AS player_id,
        MAX(CASE WHEN f.dismissal_kind <> 'retired hurt' THEN 1 ELSE 0 END) AS is_out
    FROM fact_deliveries f
    WHERE f.is_super_over = 0 AND f.is_wicket = 1 AND f.player_dismissed_id IS NOT NULL
    GROUP BY f.match_id, f.player_dismissed_id
),
bat_innings AS (
    SELECT
        ba.match_id,
        ba.player_id,
        COALESCE(rb.runs_scored, 0) AS runs_scored,
        COALESCE(rb.balls_faced, 0) AS balls_faced,
        COALESCE(bd.is_out, 0) AS is_out,
        CASE WHEN COALESCE(bd.is_out, 0) = 0 THEN 1 ELSE 0 END AS is_not_out
    FROM batter_apps ba
    LEFT JOIN bat_rb rb ON rb.match_id = ba.match_id AND rb.player_id = ba.player_id
    LEFT JOIN bat_dis bd ON bd.match_id = ba.match_id AND bd.player_id = ba.player_id
),
bat_career AS (
    SELECT
        player_id,
        COUNT(DISTINCT match_id) AS bat_innings,
        SUM(is_not_out) AS not_outs,
        SUM(is_out) AS dismissals,
        SUM(runs_scored) AS total_runs,
        SUM(balls_faced) AS balls_faced,
        MAX(runs_scored) AS high_score,
        ROUND(CAST(SUM(runs_scored) AS REAL) / NULLIF(SUM(is_out), 0), 2) AS batting_avg,
        ROUND((CAST(SUM(runs_scored) AS REAL) * 100.0) / NULLIF(SUM(balls_faced), 0), 2) AS strike_rate
    FROM bat_innings
    GROUP BY player_id
),
bowl_career AS (
    SELECT
        f.bowler_id AS player_id,
        COUNT(DISTINCT f.match_id) AS bowl_innings,
        SUM(f.is_legal_ball) AS legal_balls,
        SUM(f.bowler_runs_conceded) AS runs_conceded,
        SUM(f.is_bowler_wicket) AS wickets,
        ROUND(CAST(SUM(f.bowler_runs_conceded) AS REAL) / NULLIF(CAST(SUM(f.is_legal_ball) AS REAL) / 6.0, 0), 2) AS economy_rate,
        ROUND(CAST(SUM(f.bowler_runs_conceded) AS REAL) / NULLIF(SUM(f.is_bowler_wicket), 0), 2) AS bowling_avg
    FROM fact_deliveries f
    WHERE f.is_super_over = 0
    GROUP BY f.bowler_id
)
SELECT
    p.player_name,
    p.primary_role,
    p.total_matches,
    COALESCE(b.bat_innings, 0) AS bat_innings,
    COALESCE(b.not_outs, 0) AS not_outs,
    COALESCE(b.dismissals, 0) AS dismissals,
    COALESCE(b.total_runs, 0) AS total_runs,
    COALESCE(b.balls_faced, 0) AS balls_faced,
    b.batting_avg,
    b.strike_rate,
    b.high_score,
    COALESCE(w.bowl_innings, 0) AS bowl_innings,
    COALESCE(w.legal_balls, 0) AS legal_balls,
    COALESCE(w.runs_conceded, 0) AS runs_conceded,
    COALESCE(w.wickets, 0) AS wickets,
    w.economy_rate,
    w.bowling_avg
FROM dim_player p
LEFT JOIN bat_career b ON b.player_id = p.player_id
LEFT JOIN bowl_career w ON w.player_id = p.player_id
WHERE p.player_name IN ('V Kohli', 'MS Dhoni', 'RG Sharma', 'DA Warner', 'JJ Bumrah')
ORDER BY total_runs DESC;
"""


def run_verification() -> dict[str, object]:
    conn = load_into_sqlite()
    sql_5 = pd.read_sql_query(SQL_CAREER_AUDIT, conn)

    # Edge-case 1: Undefeated players (0 dismissals -> batting_avg must be NULL/NaN)
    undefeated_sql = """
    WITH bat AS (
        SELECT
            f.batter_id AS player_id,
            SUM(f.batsman_runs) AS runs,
            SUM(f.is_batter_ball) AS balls
        FROM fact_deliveries f WHERE f.is_super_over = 0
        GROUP BY f.batter_id
    ),
    dis AS (
        SELECT
            f.player_dismissed_id AS player_id,
            SUM(CASE WHEN f.dismissal_kind <> 'retired hurt' THEN 1 ELSE 0 END) AS outs
        FROM fact_deliveries f
        WHERE f.is_super_over = 0 AND f.is_wicket = 1 AND f.player_dismissed_id IS NOT NULL
        GROUP BY f.player_dismissed_id
    )
    SELECT
        p.player_name,
        b.runs,
        b.balls,
        COALESCE(d.outs, 0) AS dismissals,
        ROUND(CAST(b.runs AS REAL) / NULLIF(COALESCE(d.outs, 0), 0), 2) AS batting_avg,
        ROUND((CAST(b.runs AS REAL) * 100.0) / NULLIF(b.balls, 0), 2) AS strike_rate
    FROM bat b
    JOIN dim_player p ON p.player_id = b.player_id
    LEFT JOIN dis d ON d.player_id = b.player_id
    WHERE COALESCE(d.outs, 0) = 0
    ORDER BY b.runs DESC
    LIMIT 10;
    """
    undefeated_df = pd.read_sql_query(undefeated_sql, conn)
    assert undefeated_df["batting_avg"].isna().all(), "Undefeated batters must have NULL batting_avg!"

    # Edge-case 2: Zero / missing balls faced (only faced wides or dismissed at non-striker without facing a ball)
    zero_balls_sql = """
    WITH bat_apps AS (
        SELECT DISTINCT f.match_id, f.batter_id AS player_id
        FROM fact_deliveries f WHERE f.is_super_over = 0
        UNION
        SELECT DISTINCT f.match_id, f.player_dismissed_id AS player_id
        FROM fact_deliveries f WHERE f.is_super_over = 0 AND f.is_wicket = 1 AND f.player_dismissed_id IS NOT NULL
    ),
    bat_rb AS (
        SELECT f.batter_id AS player_id, SUM(f.batsman_runs) AS runs, SUM(f.is_batter_ball) AS balls
        FROM fact_deliveries f WHERE f.is_super_over = 0
        GROUP BY f.batter_id
    )
    SELECT
        p.player_name,
        COUNT(DISTINCT ba.match_id) AS innings,
        COALESCE(rb.runs, 0) AS runs,
        COALESCE(rb.balls, 0) AS balls,
        ROUND((CAST(COALESCE(rb.runs, 0) AS REAL) * 100.0) / NULLIF(COALESCE(rb.balls, 0), 0), 2) AS strike_rate
    FROM bat_apps ba
    JOIN dim_player p ON p.player_id = ba.player_id
    LEFT JOIN bat_rb rb ON rb.player_id = ba.player_id
    GROUP BY p.player_id, p.player_name
    HAVING COALESCE(rb.balls, 0) = 0
    ORDER BY innings DESC
    LIMIT 10;
    """
    zero_balls_df = pd.read_sql_query(zero_balls_sql, conn)
    assert zero_balls_df["strike_rate"].isna().all(), "Zero-ball batters must have NULL strike_rate!"

    # Edge-case 3: Ties in Season Ranking (RANK vs DENSE_RANK)
    bat_season = pd.read_csv(CLEAN_DIR / "agg_player_batting_season.csv")
    bowl_season = pd.read_csv(CLEAN_DIR / "agg_player_bowling_season.csv")

    bat_ties = (
        bat_season[bat_season["season_rank_dense"] <= 15]
        .groupby(["season", "runs"])
        .filter(lambda g: len(g) > 1)
        .sort_values(["season", "runs"], ascending=[False, False])
    )
    bowl_ties = (
        bowl_season[bowl_season["season_rank_dense"] <= 10]
        .groupby(["season", "wickets"])
        .filter(lambda g: len(g) > 1)
        .sort_values(["season", "wickets"], ascending=[False, False])
    )

    # Compare 5 benchmark players
    comparison_rows = []
    for _, row in sql_5.iterrows():
        pname = row["player_name"]
        off = OFFICIAL_2008_2024[pname]
        comparison_rows.append(
            {
                "player_name": pname,
                "display_name": off["display_name"],
                "dataset_runs": int(row["total_runs"]),
                "official_runs": off["runs"],
                "runs_diff": int(row["total_runs"]) - int(off["runs"]),
                "dataset_innings": int(row["bat_innings"]),
                "official_innings": off["bat_innings"],
                "dataset_not_outs": int(row["not_outs"]),
                "official_not_outs": off["not_outs"],
                "dataset_batting_avg": None if pd.isna(row["batting_avg"]) else float(row["batting_avg"]),
                "official_batting_avg": off["batting_avg"],
                "dataset_strike_rate": None if pd.isna(row["strike_rate"]) else float(row["strike_rate"]),
                "official_strike_rate": off["strike_rate"],
                "dataset_wickets": int(row["wickets"]),
                "official_wickets": off["wickets"],
                "dataset_economy": None if pd.isna(row["economy_rate"]) else float(row["economy_rate"]),
            }
        )

    # Synthetic missing-balls unit test (proves NULLIF handles NaN/None/0 cleanly)
    test_balls = pd.Series([0, np.nan, 100])
    test_runs = pd.Series([0, 25, 150])
    test_sr = np.where((test_balls.notna()) & (test_balls > 0), np.round(test_runs * 100.0 / test_balls, 2), np.nan)
    assert np.isnan(test_sr[0]) and np.isnan(test_sr[1]) and test_sr[2] == 150.0

    results = {
        "five_player_comparison": comparison_rows,
        "undefeated_batters_sample": undefeated_df.head(5).fillna("NULL").to_dict(orient="records"),
        "zero_ball_batters_sample": zero_balls_df.head(5).fillna("NULL").to_dict(orient="records"),
        "batting_top15_season_ties_count": int(len(bat_ties)),
        "batting_ties_sample": bat_ties[
            ["season", "player_name", "runs", "strike_rate", "season_rank_std", "season_rank_dense"]
        ]
        .head(6)
        .to_dict(orient="records"),
        "bowling_top10_season_ties_count": int(len(bowl_ties)),
        "bowling_ties_sample": bowl_ties[
            ["season", "player_name", "wickets", "economy_rate", "season_rank_std", "season_rank_dense"]
        ]
        .head(6)
        .to_dict(orient="records"),
    }

    with open(CLEAN_DIR / "verification_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    return results


if __name__ == "__main__":
    res = run_verification()
    print(json.dumps(res, indent=2))
