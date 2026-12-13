-- =============================================================================
-- IPL Player Performance Dashboard — Oracle SQL Star Schema DDL
-- Target RDBMS : Oracle Database 19c / 21c / 23c
-- Description  : Creates normalized dimension and fact tables with constraints
--                and analytical indexes for ball-by-ball IPL telemetry.
-- =============================================================================

-- Clean teardown for idempotent re-runs
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'FACT_DELIVERIES', 'DIM_MATCH', 'DIM_VENUE', 'DIM_TEAM', 'DIM_PLAYER'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- -----------------------------------------------------------------------------
-- 1. DIM_PLAYER: Conformed Player Dimension
-- -----------------------------------------------------------------------------
CREATE TABLE dim_player (
    player_id       NUMBER(10)      NOT NULL,
    player_name     VARCHAR2(120)   NOT NULL,
    primary_role    VARCHAR2(30)    DEFAULT 'All-Rounder' NOT NULL,
    first_season    NUMBER(4),
    last_season     NUMBER(4),
    total_matches   NUMBER(6)       DEFAULT 0 NOT NULL,
    CONSTRAINT pk_dim_player PRIMARY KEY (player_id),
    CONSTRAINT uq_dim_player_name UNIQUE (player_name),
    CONSTRAINT chk_dim_player_role CHECK (
        primary_role IN ('Batter', 'Bowler', 'All-Rounder', 'Fielder/Sub')
    )
);

-- -----------------------------------------------------------------------------
-- 2. DIM_TEAM: Canonical Franchise Dimension (resolves historical renames)
-- -----------------------------------------------------------------------------
CREATE TABLE dim_team (
    team_id             NUMBER(10)      NOT NULL,
    team_name           VARCHAR2(100)   NOT NULL,
    team_short_code     VARCHAR2(10)    NOT NULL,
    canonical_franchise VARCHAR2(100)   NOT NULL,
    is_active_franchise NUMBER(1)       DEFAULT 1 NOT NULL,
    CONSTRAINT pk_dim_team PRIMARY KEY (team_id),
    CONSTRAINT uq_dim_team_name UNIQUE (team_name),
    CONSTRAINT chk_dim_team_active CHECK (is_active_franchise IN (0, 1))
);

-- -----------------------------------------------------------------------------
-- 3. DIM_VENUE: Standardized Stadium & City Dimension
-- -----------------------------------------------------------------------------
CREATE TABLE dim_venue (
    venue_id    NUMBER(10)      NOT NULL,
    venue_name  VARCHAR2(150)   NOT NULL,
    city        VARCHAR2(80),
    country     VARCHAR2(60)    DEFAULT 'India' NOT NULL,
    CONSTRAINT pk_dim_venue PRIMARY KEY (venue_id),
    CONSTRAINT uq_dim_venue_name UNIQUE (venue_name)
);

-- -----------------------------------------------------------------------------
-- 4. DIM_MATCH: Match Header Dimension
-- -----------------------------------------------------------------------------
CREATE TABLE dim_match (
    match_id            NUMBER(12)      NOT NULL,
    season              NUMBER(4)       NOT NULL,
    match_date          DATE            NOT NULL,
    match_type          VARCHAR2(40)    DEFAULT 'League' NOT NULL,
    venue_id            NUMBER(10)      NOT NULL,
    team1_id            NUMBER(10)      NOT NULL,
    team2_id            NUMBER(10)      NOT NULL,
    toss_winner_id      NUMBER(10),
    toss_decision       VARCHAR2(15),
    winner_id           NUMBER(10),
    result_type         VARCHAR2(20),
    result_margin       NUMBER(6),
    target_runs         NUMBER(6),
    target_overs        NUMBER(5,1),
    super_over_flag     NUMBER(1)       DEFAULT 0 NOT NULL,
    dl_method           VARCHAR2(20),
    player_of_match_id  NUMBER(10),
    CONSTRAINT pk_dim_match PRIMARY KEY (match_id),
    CONSTRAINT fk_match_venue FOREIGN KEY (venue_id) REFERENCES dim_venue (venue_id),
    CONSTRAINT fk_match_team1 FOREIGN KEY (team1_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_match_team2 FOREIGN KEY (team2_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_match_toss_win FOREIGN KEY (toss_winner_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_match_winner FOREIGN KEY (winner_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_match_pom FOREIGN KEY (player_of_match_id) REFERENCES dim_player (player_id),
    CONSTRAINT chk_match_super_over CHECK (super_over_flag IN (0, 1))
);

-- -----------------------------------------------------------------------------
-- 5. FACT_DELIVERIES: Ball-by-Ball Fact Table (Grain: 1 row per delivery)
-- -----------------------------------------------------------------------------
CREATE TABLE fact_deliveries (
    delivery_id         NUMBER(12)      NOT NULL,
    match_id            NUMBER(12)      NOT NULL,
    inning              NUMBER(2)       NOT NULL,
    batting_team_id     NUMBER(10)      NOT NULL,
    bowling_team_id     NUMBER(10)      NOT NULL,
    over_num            NUMBER(2)       NOT NULL,
    ball_num            NUMBER(2)       NOT NULL,
    match_phase         VARCHAR2(20)    NOT NULL,
    batter_id           NUMBER(10)      NOT NULL,
    bowler_id           NUMBER(10)      NOT NULL,
    non_striker_id      NUMBER(10)      NOT NULL,
    batsman_runs        NUMBER(3)       DEFAULT 0 NOT NULL,
    extra_runs          NUMBER(3)       DEFAULT 0 NOT NULL,
    total_runs          NUMBER(3)       DEFAULT 0 NOT NULL,
    extras_type         VARCHAR2(20),
    is_legal_ball       NUMBER(1)       NOT NULL,
    is_batter_ball      NUMBER(1)       NOT NULL,
    bowler_runs_conceded NUMBER(3)      NOT NULL,
    is_wicket           NUMBER(1)       DEFAULT 0 NOT NULL,
    dismissal_kind      VARCHAR2(40),
    player_dismissed_id NUMBER(10),
    fielder_id          NUMBER(10),
    is_bowler_wicket    NUMBER(1)       DEFAULT 0 NOT NULL,
    is_super_over       NUMBER(1)       DEFAULT 0 NOT NULL,
    CONSTRAINT pk_fact_deliveries PRIMARY KEY (delivery_id),
    CONSTRAINT fk_fact_match FOREIGN KEY (match_id) REFERENCES dim_match (match_id),
    CONSTRAINT fk_fact_bat_team FOREIGN KEY (batting_team_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_fact_bowl_team FOREIGN KEY (bowling_team_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_fact_batter FOREIGN KEY (batter_id) REFERENCES dim_player (player_id),
    CONSTRAINT fk_fact_bowler FOREIGN KEY (bowler_id) REFERENCES dim_player (player_id),
    CONSTRAINT fk_fact_non_striker FOREIGN KEY (non_striker_id) REFERENCES dim_player (player_id),
    CONSTRAINT fk_fact_dismissed FOREIGN KEY (player_dismissed_id) REFERENCES dim_player (player_id),
    CONSTRAINT fk_fact_fielder FOREIGN KEY (fielder_id) REFERENCES dim_player (player_id),
    CONSTRAINT chk_fact_inning CHECK (inning BETWEEN 1 AND 8),
    CONSTRAINT chk_fact_runs CHECK (batsman_runs >= 0 AND extra_runs >= 0 AND total_runs >= 0),
    CONSTRAINT chk_fact_flags CHECK (
        is_legal_ball IN (0, 1)
        AND is_batter_ball IN (0, 1)
        AND is_wicket IN (0, 1)
        AND is_bowler_wicket IN (0, 1)
        AND is_super_over IN (0, 1)
    ),
    CONSTRAINT chk_fact_phase CHECK (match_phase IN ('Powerplay', 'Middle', 'Death', 'Super Over'))
);

-- -----------------------------------------------------------------------------
-- 6. Analytical Indexes for Star-Join & Player-Card Queries
-- -----------------------------------------------------------------------------
CREATE INDEX idx_match_season       ON dim_match (season);
CREATE INDEX idx_match_venue        ON dim_match (venue_id);
CREATE INDEX idx_fact_match         ON fact_deliveries (match_id);
CREATE INDEX idx_fact_batter        ON fact_deliveries (batter_id, is_super_over);
CREATE INDEX idx_fact_bowler        ON fact_deliveries (bowler_id, is_super_over);
CREATE INDEX idx_fact_dismissed     ON fact_deliveries (player_dismissed_id);
CREATE INDEX idx_fact_phase         ON fact_deliveries (match_phase);
