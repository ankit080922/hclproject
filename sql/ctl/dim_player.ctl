OPTIONS (SKIP=1)
LOAD DATA
INFILE 'data/cleaned/dim_player.csv'
TRUNCATE INTO TABLE dim_player
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    player_id,
    player_name,
    primary_role,
    first_season,
    last_season,
    total_matches
)
