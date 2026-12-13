OPTIONS (SKIP=1)
LOAD DATA
INFILE 'data/cleaned/dim_venue.csv'
TRUNCATE INTO TABLE dim_venue
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    venue_id,
    venue_name,
    city,
    country
)
