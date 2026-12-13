"""
IPL Ball-by-Ball & Match Data Cleaning and Star-Schema ETL Pipeline.

Reads raw Kaggle IPL CSVs (data/raw/matches.csv and data/raw/deliveries.csv),
fixes whitespace padding, normalizes team/venue/season aliases, computes
official cricket flags, exports Oracle-ready Star Schema CSVs to data/cleaned/,
and emits a data-quality summary JSON.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "cleaned"

TEAM_CANONICAL_MAP: dict[str, str] = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
}

TEAM_METADATA: dict[str, tuple[str, int]] = {
    "Chennai Super Kings": ("CSK", 1),
    "Delhi Capitals": ("DC", 1),
    "Gujarat Titans": ("GT", 1),
    "Kolkata Knight Riders": ("KKR", 1),
    "Lucknow Super Giants": ("LSG", 1),
    "Mumbai Indians": ("MI", 1),
    "Punjab Kings": ("PBKS", 1),
    "Rajasthan Royals": ("RR", 1),
    "Royal Challengers Bengaluru": ("RCB", 1),
    "Sunrisers Hyderabad": ("SRH", 1),
    "Deccan Chargers": ("DCH", 0),
    "Gujarat Lions": ("GL", 0),
    "Kochi Tuskers Kerala": ("KTK", 0),
    "Pune Warriors": ("PW", 0),
    "Rising Pune Supergiant": ("RPS", 0),
}

SEASON_MAP: dict[str, int] = {
    "2007/08": 2008,
    "2009/10": 2010,
    "2020/21": 2020,
}

VENUE_CANONICAL_MAP: dict[str, tuple[str, str, str]] = {
    "M Chinnaswamy Stadium": ("M Chinnaswamy Stadium", "Bengaluru", "India"),
    "M.Chinnaswamy Stadium": ("M Chinnaswamy Stadium", "Bengaluru", "India"),
    "M Chinnaswamy Stadium, Bengaluru": ("M Chinnaswamy Stadium", "Bengaluru", "India"),
    "Wankhede Stadium": ("Wankhede Stadium", "Mumbai", "India"),
    "Wankhede Stadium, Mumbai": ("Wankhede Stadium", "Mumbai", "India"),
    "Eden Gardens": ("Eden Gardens", "Kolkata", "India"),
    "Eden Gardens, Kolkata": ("Eden Gardens", "Kolkata", "India"),
    "Feroz Shah Kotla": ("Arun Jaitley Stadium", "Delhi", "India"),
    "Arun Jaitley Stadium": ("Arun Jaitley Stadium", "Delhi", "India"),
    "Arun Jaitley Stadium, Delhi": ("Arun Jaitley Stadium", "Delhi", "India"),
    "MA Chidambaram Stadium, Chepauk": ("MA Chidambaram Stadium", "Chennai", "India"),
    "MA Chidambaram Stadium, Chepauk, Chennai": ("MA Chidambaram Stadium", "Chennai", "India"),
    "MA Chidambaram Stadium": ("MA Chidambaram Stadium", "Chennai", "India"),
    "Rajiv Gandhi International Stadium, Uppal": ("Rajiv Gandhi International Stadium", "Hyderabad", "India"),
    "Rajiv Gandhi International Stadium, Uppal, Hyderabad": ("Rajiv Gandhi International Stadium", "Hyderabad", "India"),
    "Rajiv Gandhi International Stadium": ("Rajiv Gandhi International Stadium", "Hyderabad", "India"),
    "Punjab Cricket Association Stadium, Mohali": ("IS Bindra Stadium, Mohali", "Mohali", "India"),
    "Punjab Cricket Association IS Bindra Stadium, Mohali": ("IS Bindra Stadium, Mohali", "Mohali", "India"),
    "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh": ("IS Bindra Stadium, Mohali", "Mohali", "India"),
    "Punjab Cricket Association IS Bindra Stadium": ("IS Bindra Stadium, Mohali", "Mohali", "India"),
    "Sawai Mansingh Stadium": ("Sawai Mansingh Stadium", "Jaipur", "India"),
    "Sawai Mansingh Stadium, Jaipur": ("Sawai Mansingh Stadium", "Jaipur", "India"),
    "Sardar Patel Stadium, Motera": ("Narendra Modi Stadium", "Ahmedabad", "India"),
    "Narendra Modi Stadium, Ahmedabad": ("Narendra Modi Stadium", "Ahmedabad", "India"),
    "Maharashtra Cricket Association Stadium": ("Maharashtra Cricket Association Stadium", "Pune", "India"),
    "Maharashtra Cricket Association Stadium, Pune": ("Maharashtra Cricket Association Stadium", "Pune", "India"),
    "Subrata Roy Sahara Stadium": ("Maharashtra Cricket Association Stadium", "Pune", "India"),
    "Dr DY Patil Sports Academy": ("Dr DY Patil Sports Academy", "Navi Mumbai", "India"),
    "Dr DY Patil Sports Academy, Mumbai": ("Dr DY Patil Sports Academy", "Navi Mumbai", "India"),
    "Brabourne Stadium": ("Brabourne Stadium", "Mumbai", "India"),
    "Brabourne Stadium, Mumbai": ("Brabourne Stadium", "Mumbai", "India"),
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium": ("ACA-VDCA Cricket Stadium", "Visakhapatnam", "India"),
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium, Visakhapatnam": ("ACA-VDCA Cricket Stadium", "Visakhapatnam", "India"),
    "Himachal Pradesh Cricket Association Stadium": ("HPCA Stadium", "Dharamsala", "India"),
    "Himachal Pradesh Cricket Association Stadium, Dharamsala": ("HPCA Stadium", "Dharamsala", "India"),
    "Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium, Lucknow": ("Ekana Cricket Stadium", "Lucknow", "India"),
    "Dubai International Cricket Stadium": ("Dubai International Cricket Stadium", "Dubai", "UAE"),
    "Sharjah Cricket Stadium": ("Sharjah Cricket Stadium", "Sharjah", "UAE"),
    "Sheikh Zayed Stadium": ("Sheikh Zayed Stadium", "Abu Dhabi", "UAE"),
    "Zayed Cricket Stadium, Abu Dhabi": ("Sheikh Zayed Stadium", "Abu Dhabi", "UAE"),
}

UAE_SA_COUNTRIES: dict[str, str] = {
    "Dubai": "UAE",
    "Sharjah": "UAE",
    "Abu Dhabi": "UAE",
    "Cape Town": "South Africa",
    "Port Elizabeth": "South Africa",
    "Durban": "South Africa",
    "Centurion": "South Africa",
    "East London": "South Africa",
    "Johannesburg": "South Africa",
    "Kimberley": "South Africa",
    "Bloemfontein": "South Africa",
}

BOWLER_DISMISSALS = {
    "bowled",
    "caught",
    "lbw",
    "stumped",
    "caught and bowled",
    "hit wicket",
}


def clean_csv_strings(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Strip column headers and string cell padding; convert literal 'NA' to pd.NA."""
    raw_padded_cols = sum(1 for c in df.columns if c != c.strip())
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]
    trimmed_cells = 0
    na_literals = 0

    for col in df.select_dtypes(include=["object", "string"]).columns:
        s = df[col].astype("string")
        stripped = s.str.strip()
        trimmed_cells += int((s.fillna("") != stripped.fillna("")).sum())
        is_na_lit = stripped.isin(["NA", "na", "N/A", "null", "NULL", ""])
        na_literals += int(is_na_lit.sum())
        df[col] = stripped.mask(is_na_lit, pd.NA)

    return df, {
        "padded_headers": raw_padded_cols,
        "trimmed_cells": trimmed_cells,
        "na_literals_normalized": na_literals,
    }


def standardize_venue(venue: str | pd.NA, city: str | pd.NA) -> tuple[str, str, str]:
    """Map raw venue/city names to canonical stadium, city, and country."""
    v = str(venue).strip() if pd.notna(venue) else "Unknown Venue"
    c = str(city).strip() if pd.notna(city) else ""
    if v in VENUE_CANONICAL_MAP:
        return VENUE_CANONICAL_MAP[v]
    if c == "Bangalore":
        c = "Bengaluru"
    country = UAE_SA_COUNTRIES.get(c, "India")
    if not c:
        c = "Unknown"
    return v, c, country


def build_star_schema() -> dict[str, object]:
    """Execute full cleaning pipeline and write normalized Star Schema CSVs."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    raw_matches = pd.read_csv(RAW_DIR / "matches.csv", dtype=str, keep_default_na=False)
    raw_deliveries = pd.read_csv(RAW_DIR / "deliveries.csv", dtype=str, keep_default_na=False)

    matches, match_str_stats = clean_csv_strings(raw_matches)
    deliveries, deliv_str_stats = clean_csv_strings(raw_deliveries)

    dq_report: dict[str, object] = {
        "raw_matches_rows": int(len(raw_matches)),
        "raw_deliveries_rows": int(len(raw_deliveries)),
        "matches_string_cleanup": match_str_stats,
        "deliveries_string_cleanup": deliv_str_stats,
        "raw_matches_nulls": {c: int(matches[c].isna().sum()) for c in matches.columns if matches[c].isna().sum() > 0},
        "raw_deliveries_nulls": {c: int(deliveries[c].isna().sum()) for c in deliveries.columns if deliveries[c].isna().sum() > 0},
    }

    # Numeric casting
    matches["id"] = pd.to_numeric(matches["id"], errors="raise").astype("int64")
    matches["season_raw"] = matches["season"].astype(str)
    matches["season"] = matches["season_raw"].replace(SEASON_MAP).astype("int64")
    matches["date"] = pd.to_datetime(matches["date"], errors="raise").dt.strftime("%Y-%m-%d")
    matches["result_margin"] = pd.to_numeric(matches["result_margin"], errors="coerce").astype("Int64")
    matches["target_runs"] = pd.to_numeric(matches["target_runs"], errors="coerce").astype("Int64")
    matches["target_overs"] = pd.to_numeric(matches["target_overs"], errors="coerce")
    matches["super_over_flag"] = (matches["super_over"].fillna("N") == "Y").astype("int64")

    for col in ["match_id", "inning", "over", "ball", "batsman_runs", "extra_runs", "total_runs", "is_wicket"]:
        deliveries[col] = pd.to_numeric(deliveries[col], errors="raise").astype("int64")

    # Duplicate checks
    exact_dup_deliveries = int(deliveries.duplicated().sum())
    dq_report["exact_duplicate_deliveries"] = exact_dup_deliveries
    if exact_dup_deliveries > 0:
        deliveries = deliveries.drop_duplicates().reset_index(drop=True)

    # Team canonicalization
    team_cols_m = ["team1", "team2", "toss_winner", "winner"]
    team_cols_d = ["batting_team", "bowling_team"]
    team_aliases_replaced = 0
    for c in team_cols_m:
        team_aliases_replaced += int(matches[c].isin(TEAM_CANONICAL_MAP).sum())
        matches[c] = matches[c].replace(TEAM_CANONICAL_MAP)
    for c in team_cols_d:
        team_aliases_replaced += int(deliveries[c].isin(TEAM_CANONICAL_MAP).sum())
        deliveries[c] = deliveries[c].replace(TEAM_CANONICAL_MAP)
    dq_report["team_alias_replacements"] = team_aliases_replaced

    # Venue standardization
    venue_tuples = [standardize_venue(v, c) for v, c in zip(matches["venue"], matches["city"])]
    matches["venue_clean"] = [t[0] for t in venue_tuples]
    matches["city_clean"] = [t[1] for t in venue_tuples]
    matches["country_clean"] = [t[2] for t in venue_tuples]
    dq_report["unique_raw_venues"] = int(matches["venue"].nunique())
    dq_report["unique_cleaned_venues"] = int(matches["venue_clean"].nunique())

    # 1. DIM_TEAM
    all_teams = sorted(
        set(matches["team1"].dropna())
        | set(matches["team2"].dropna())
        | set(deliveries["batting_team"].dropna())
    )
    dim_team = pd.DataFrame(
        [
            {
                "team_id": idx,
                "team_name": t,
                "team_short_code": TEAM_METADATA.get(t, (t[:4].upper(), 1))[0],
                "canonical_franchise": t,
                "is_active_franchise": TEAM_METADATA.get(t, (t[:4].upper(), 1))[1],
            }
            for idx, t in enumerate(all_teams, start=1)
        ]
    )
    team_id_map = dict(zip(dim_team["team_name"], dim_team["team_id"]))

    # 2. DIM_VENUE
    unique_venues = (
        matches[["venue_clean", "city_clean", "country_clean"]]
        .drop_duplicates(subset=["venue_clean"])
        .sort_values("venue_clean")
        .reset_index(drop=True)
    )
    unique_venues.insert(0, "venue_id", range(1, len(unique_venues) + 1))
    dim_venue = unique_venues.rename(
        columns={"venue_clean": "venue_name", "city_clean": "city", "country_clean": "country"}
    )
    venue_id_map = dict(zip(dim_venue["venue_name"], dim_venue["venue_id"]))

    # 3. Cricket Flags on Deliveries
    extras = deliveries["extras_type"].fillna("")
    dismissal_k = deliveries["dismissal_kind"].fillna("")
    deliveries["is_super_over"] = (deliveries["inning"] > 2).astype("int64")
    deliveries["is_legal_ball"] = (~extras.isin(["wides", "noballs"])).astype("int64")
    deliveries["is_batter_ball"] = (extras != "wides").astype("int64")
    non_bowler_extras = extras.isin(["byes", "legbyes", "penalty"])
    deliveries["bowler_runs_conceded"] = np.where(
        non_bowler_extras,
        deliveries["total_runs"] - deliveries["extra_runs"],
        deliveries["total_runs"],
    ).astype("int64")
    deliveries["is_bowler_wicket"] = (
        (deliveries["is_wicket"] == 1) & (dismissal_k.isin(BOWLER_DISMISSALS))
    ).astype("int64")

    conditions = [
        deliveries["is_super_over"] == 1,
        deliveries["over"] < 6,
        deliveries["over"] < 15,
    ]
    choices = ["Super Over", "Powerplay", "Middle"]
    deliveries["match_phase"] = np.select(conditions, choices, default="Death")

    # 4. DIM_PLAYER (all players appearing anywhere)
    player_names = sorted(
        set(deliveries["batter"].dropna())
        | set(deliveries["bowler"].dropna())
        | set(deliveries["non_striker"].dropna())
        | set(deliveries["player_dismissed"].dropna())
        | set(deliveries["fielder"].dropna())
        | set(matches["player_of_match"].dropna())
    )
    match_season_map = dict(zip(matches["id"], matches["season"]))
    deliveries["season"] = deliveries["match_id"].map(match_season_map)

    bat_balls = deliveries.groupby("batter")["is_batter_ball"].sum()
    bowl_balls = deliveries.groupby("bowler")["is_legal_ball"].sum()

    # Appearances per player across batting/bowling/dismissed/non_striker
    app_frames = [
        deliveries[["match_id", "season", "batter"]].rename(columns={"batter": "player_name"}),
        deliveries[["match_id", "season", "non_striker"]].rename(columns={"non_striker": "player_name"}),
        deliveries[["match_id", "season", "bowler"]].rename(columns={"bowler": "player_name"}),
    ]
    player_apps = pd.concat(app_frames, ignore_index=True).dropna().drop_duplicates(["match_id", "player_name"])
    player_span = player_apps.groupby("player_name").agg(
        first_season=("season", "min"),
        last_season=("season", "max"),
        total_matches=("match_id", "nunique"),
    )

    dim_player_rows = []
    for idx, pname in enumerate(player_names, start=1):
        bb = int(bat_balls.get(pname, 0))
        wb = int(bowl_balls.get(pname, 0))
        if bb >= 60 and wb >= 60:
            role = "All-Rounder"
        elif bb > 0 and wb == 0:
            role = "Batter"
        elif wb > 0 and bb == 0:
            role = "Bowler"
        elif bb >= wb * 3:
            role = "Batter"
        elif wb >= bb * 3:
            role = "Bowler"
        elif bb > 0 or wb > 0:
            role = "All-Rounder"
        else:
            role = "Fielder/Sub"

        span = player_span.loc[pname] if pname in player_span.index else None
        dim_player_rows.append(
            {
                "player_id": idx,
                "player_name": pname,
                "primary_role": role,
                "first_season": int(span["first_season"]) if span is not None else pd.NA,
                "last_season": int(span["last_season"]) if span is not None else pd.NA,
                "total_matches": int(span["total_matches"]) if span is not None else 0,
            }
        )
    dim_player = pd.DataFrame(dim_player_rows)
    player_id_map = dict(zip(dim_player["player_name"], dim_player["player_id"]))

    # 5. DIM_MATCH
    dim_match = pd.DataFrame(
        {
            "match_id": matches["id"],
            "season": matches["season"],
            "match_date": matches["date"],
            "match_type": matches["match_type"].fillna("League"),
            "venue_id": matches["venue_clean"].map(venue_id_map).astype("int64"),
            "team1_id": matches["team1"].map(team_id_map).astype("int64"),
            "team2_id": matches["team2"].map(team_id_map).astype("int64"),
            "toss_winner_id": matches["toss_winner"].map(team_id_map).astype("Int64"),
            "toss_decision": matches["toss_decision"],
            "winner_id": matches["winner"].map(team_id_map).astype("Int64"),
            "result_type": matches["result"],
            "result_margin": matches["result_margin"],
            "target_runs": matches["target_runs"],
            "target_overs": matches["target_overs"],
            "super_over_flag": matches["super_over_flag"],
            "dl_method": matches["method"],
            "player_of_match_id": matches["player_of_match"].map(player_id_map).astype("Int64"),
        }
    )

    # 6. FACT_DELIVERIES
    fact_deliveries = pd.DataFrame(
        {
            "delivery_id": np.arange(1, len(deliveries) + 1, dtype="int64"),
            "match_id": deliveries["match_id"],
            "inning": deliveries["inning"],
            "batting_team_id": deliveries["batting_team"].map(team_id_map).astype("int64"),
            "bowling_team_id": deliveries["bowling_team"].map(team_id_map).astype("int64"),
            "over_num": deliveries["over"],
            "ball_num": deliveries["ball"],
            "match_phase": deliveries["match_phase"],
            "batter_id": deliveries["batter"].map(player_id_map).astype("int64"),
            "bowler_id": deliveries["bowler"].map(player_id_map).astype("int64"),
            "non_striker_id": deliveries["non_striker"].map(player_id_map).astype("int64"),
            "batsman_runs": deliveries["batsman_runs"],
            "extra_runs": deliveries["extra_runs"],
            "total_runs": deliveries["total_runs"],
            "extras_type": deliveries["extras_type"],
            "is_legal_ball": deliveries["is_legal_ball"],
            "is_batter_ball": deliveries["is_batter_ball"],
            "bowler_runs_conceded": deliveries["bowler_runs_conceded"],
            "is_wicket": deliveries["is_wicket"],
            "dismissal_kind": deliveries["dismissal_kind"],
            "player_dismissed_id": deliveries["player_dismissed"].map(player_id_map).astype("Int64"),
            "fielder_id": deliveries["fielder"].map(player_id_map).astype("Int64"),
            "is_bowler_wicket": deliveries["is_bowler_wicket"],
            "is_super_over": deliveries["is_super_over"],
        }
    )

    # Write Star Schema CSVs
    dim_player.to_csv(CLEAN_DIR / "dim_player.csv", index=False)
    dim_team.to_csv(CLEAN_DIR / "dim_team.csv", index=False)
    dim_venue.to_csv(CLEAN_DIR / "dim_venue.csv", index=False)
    dim_match.to_csv(CLEAN_DIR / "dim_match.csv", index=False)
    fact_deliveries.to_csv(CLEAN_DIR / "fact_deliveries.csv", index=False)

    # 7. Pre-aggregated Analytics Tables (mirrors Oracle SQL Views)
    reg = deliveries[deliveries["is_super_over"] == 0].copy()

    # Match-innings batting grain
    bat_apps = pd.concat(
        [
            reg[["match_id", "season", "batter", "batting_team"]].rename(
                columns={"batter": "player_name", "batting_team": "team_name"}
            ),
            reg.loc[(reg["is_wicket"] == 1) & (reg["player_dismissed"].notna()), ["match_id", "season", "player_dismissed", "batting_team"]].rename(
                columns={"player_dismissed": "player_name", "batting_team": "team_name"}
            ),
        ],
        ignore_index=True,
    ).drop_duplicates(subset=["match_id", "player_name"])

    bat_rb = (
        reg.groupby(["match_id", "batter"], as_index=False)
        .agg(
            runs_scored=("batsman_runs", "sum"),
            balls_faced=("is_batter_ball", "sum"),
            fours=("batsman_runs", lambda s: int((s == 4).sum())),
            sixes=("batsman_runs", lambda s: int((s == 6).sum())),
        )
        .rename(columns={"batter": "player_name"})
    )

    dismissed = (
        reg[(reg["is_wicket"] == 1) & (reg["player_dismissed"].notna())]
        .assign(is_out=lambda d: (d["dismissal_kind"] != "retired hurt").astype("int64"))
        .groupby(["match_id", "player_dismissed"], as_index=False)["is_out"]
        .max()
        .rename(columns={"player_dismissed": "player_name"})
    )

    bat_innings = (
        bat_apps.merge(bat_rb, on=["match_id", "player_name"], how="left")
        .merge(dismissed, on=["match_id", "player_name"], how="left")
        .fillna({"runs_scored": 0, "balls_faced": 0, "fours": 0, "sixes": 0, "is_out": 0})
    )
    for c in ["runs_scored", "balls_faced", "fours", "sixes", "is_out"]:
        bat_innings[c] = bat_innings[c].astype("int64")
    bat_innings["is_not_out"] = (1 - bat_innings["is_out"]).astype("int64")

    bat_season = (
        bat_innings.groupby(["season", "player_name"], as_index=False)
        .agg(
            team_name=("team_name", "last"),
            innings=("match_id", "nunique"),
            not_outs=("is_not_out", "sum"),
            dismissals=("is_out", "sum"),
            runs=("runs_scored", "sum"),
            balls_faced=("balls_faced", "sum"),
            high_score=("runs_scored", "max"),
            fours=("fours", "sum"),
            sixes=("sixes", "sum"),
            fifties=("runs_scored", lambda s: int(((s >= 50) & (s < 100)).sum())),
            hundreds=("runs_scored", lambda s: int((s >= 100).sum())),
        )
    )
    bat_season["batting_avg"] = np.where(
        bat_season["dismissals"] > 0, (bat_season["runs"] / bat_season["dismissals"]).round(2), np.nan
    )
    bat_season["strike_rate"] = np.where(
        bat_season["balls_faced"] > 0, (bat_season["runs"] * 100.0 / bat_season["balls_faced"]).round(2), np.nan
    )
    bat_season["season_rank_std"] = bat_season.groupby("season")["runs"].rank(method="min", ascending=False).astype("int64")
    bat_season["season_rank_dense"] = bat_season.groupby("season")["runs"].rank(method="dense", ascending=False).astype("int64")
    bat_season["player_id"] = bat_season["player_name"].map(player_id_map)
    bat_season.to_csv(CLEAN_DIR / "agg_player_batting_season.csv", index=False)

    # Match-innings bowling grain
    bowl_innings = (
        reg.groupby(["match_id", "season", "bowler", "bowling_team"], as_index=False)
        .agg(
            legal_balls=("is_legal_ball", "sum"),
            runs_conceded=("bowler_runs_conceded", "sum"),
            wickets=("is_bowler_wicket", "sum"),
            dot_balls=("total_runs", lambda s: int(((s == 0) & (reg.loc[s.index, "is_legal_ball"] == 1)).sum())),
        )
        .rename(columns={"bowler": "player_name", "bowling_team": "team_name"})
    )

    bowl_season = (
        bowl_innings.groupby(["season", "player_name"], as_index=False)
        .agg(
            team_name=("team_name", "last"),
            innings=("match_id", "nunique"),
            legal_balls=("legal_balls", "sum"),
            runs_conceded=("runs_conceded", "sum"),
            wickets=("wickets", "sum"),
            dot_balls=("dot_balls", "sum"),
            four_wickets=("wickets", lambda s: int((s == 4).sum())),
            five_wickets=("wickets", lambda s: int((s >= 5).sum())),
        )
    )
    bowl_season["overs_bowled"] = (bowl_season["legal_balls"] // 6) + (bowl_season["legal_balls"] % 6) / 10.0
    bowl_season["economy_rate"] = np.where(
        bowl_season["legal_balls"] > 0, (bowl_season["runs_conceded"] / (bowl_season["legal_balls"] / 6.0)).round(2), np.nan
    )
    bowl_season["bowling_avg"] = np.where(
        bowl_season["wickets"] > 0, (bowl_season["runs_conceded"] / bowl_season["wickets"]).round(2), np.nan
    )
    bowl_season["bowling_sr"] = np.where(
        bowl_season["wickets"] > 0, (bowl_season["legal_balls"] / bowl_season["wickets"]).round(2), np.nan
    )
    bowl_season["season_rank_std"] = bowl_season.groupby("season")["wickets"].rank(method="min", ascending=False).astype("int64")
    bowl_season["season_rank_dense"] = bowl_season.groupby("season")["wickets"].rank(method="dense", ascending=False).astype("int64")
    bowl_season["player_id"] = bowl_season["player_name"].map(player_id_map)
    bowl_season.to_csv(CLEAN_DIR / "agg_player_bowling_season.csv", index=False)

    # Phase splits per player
    phase_bat = (
        reg.groupby(["batter", "match_phase"], as_index=False)
        .agg(
            bat_runs=("batsman_runs", "sum"),
            bat_balls=("is_batter_ball", "sum"),
            bat_fours=("batsman_runs", lambda s: int((s == 4).sum())),
            bat_sixes=("batsman_runs", lambda s: int((s == 6).sum())),
        )
        .rename(columns={"batter": "player_name"})
    )
    phase_bowl = (
        reg.groupby(["bowler", "match_phase"], as_index=False)
        .agg(
            bowl_legal_balls=("is_legal_ball", "sum"),
            bowl_runs=("bowler_runs_conceded", "sum"),
            bowl_wickets=("is_bowler_wicket", "sum"),
        )
        .rename(columns={"bowler": "player_name"})
    )
    phase_df = phase_bat.merge(phase_bowl, on=["player_name", "match_phase"], how="outer").fillna(0)
    for c in ["bat_runs", "bat_balls", "bat_fours", "bat_sixes", "bowl_legal_balls", "bowl_runs", "bowl_wickets"]:
        phase_df[c] = phase_df[c].astype("int64")
    phase_df["bat_strike_rate"] = np.where(
        phase_df["bat_balls"] > 0, (phase_df["bat_runs"] * 100.0 / phase_df["bat_balls"]).round(2), np.nan
    )
    phase_df["bowl_economy"] = np.where(
        phase_df["bowl_legal_balls"] > 0, (phase_df["bowl_runs"] / (phase_df["bowl_legal_balls"] / 6.0)).round(2), np.nan
    )
    phase_df["player_id"] = phase_df["player_name"].map(player_id_map)
    phase_df.to_csv(CLEAN_DIR / "agg_player_phase.csv", index=False)

    # DQ summary counts
    dq_report.update(
        {
            "cleaned_dim_player_rows": int(len(dim_player)),
            "cleaned_dim_team_rows": int(len(dim_team)),
            "cleaned_dim_venue_rows": int(len(dim_venue)),
            "cleaned_dim_match_rows": int(len(dim_match)),
            "cleaned_fact_deliveries_rows": int(len(fact_deliveries)),
            "super_over_deliveries": int((fact_deliveries["is_super_over"] == 1).sum()),
            "zero_ball_batting_season_rows": int((bat_season["balls_faced"] == 0).sum()),
            "undefeated_batting_season_rows": int((bat_season["dismissals"] == 0).sum()),
            "seasons_covered": f"{int(dim_match['season'].min())}-{int(dim_match['season'].max())}",
        }
    )
    with open(CLEAN_DIR / "dq_summary.json", "w", encoding="utf-8") as f:
        json.dump(dq_report, f, indent=2)

    return dq_report


if __name__ == "__main__":
    summary = build_star_schema()
    print(json.dumps(summary, indent=2))
