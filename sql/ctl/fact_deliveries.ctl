OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE 'data/cleaned/fact_deliveries.csv'
TRUNCATE INTO TABLE fact_deliveries
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    delivery_id,
    match_id,
    inning,
    batting_team_id,
    bowling_team_id,
    over_num,
    ball_num,
    match_phase,
    batter_id,
    bowler_id,
    non_striker_id,
    batsman_runs,
    extra_runs,
    total_runs,
    extras_type,
    is_legal_ball,
    is_batter_ball,
    bowler_runs_conceded,
    is_wicket,
    dismissal_kind,
    player_dismissed_id,
    fielder_id,
    is_bowler_wicket,
    is_super_over
)
