OPTIONS (SKIP=1)
LOAD DATA
INFILE 'data/cleaned/dim_team.csv'
TRUNCATE INTO TABLE dim_team
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    team_id,
    team_name,
    team_short_code,
    canonical_franchise,
    is_active_franchise
)
