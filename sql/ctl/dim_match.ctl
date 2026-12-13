OPTIONS (SKIP=1)
LOAD DATA
INFILE 'data/cleaned/dim_match.csv'
TRUNCATE INTO TABLE dim_match
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    match_id,
    season,
    match_date DATE "YYYY-MM-DD",
    match_type,
    venue_id,
    team1_id,
    team2_id,
    toss_winner_id,
    toss_decision,
    winner_id,
    result_type,
    result_margin,
    target_runs,
    target_overs,
    super_over_flag,
    dl_method,
    player_of_match_id
)
