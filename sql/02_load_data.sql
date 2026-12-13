-- =============================================================================
-- IPL Player Performance Dashboard — Oracle Data Load Guide & SQL*Loader Specs
-- =============================================================================
-- Load Order (to satisfy Foreign Key constraints):
--   1. dim_player.csv      -> DIM_PLAYER
--   2. dim_team.csv        -> DIM_TEAM
--   3. dim_venue.csv       -> DIM_VENUE
--   4. dim_match.csv       -> DIM_MATCH
--   5. fact_deliveries.csv -> FACT_DELIVERIES
--
-- Run from project root after executing python/clean_ipl_data.py:
--   sqlldr userid=ipl_user/password@orclpdb control=sql/ctl/dim_player.ctl log=logs/dim_player.log
--   sqlldr userid=ipl_user/password@orclpdb control=sql/ctl/dim_team.ctl log=logs/dim_team.log
--   sqlldr userid=ipl_user/password@orclpdb control=sql/ctl/dim_venue.ctl log=logs/dim_venue.log
--   sqlldr userid=ipl_user/password@orclpdb control=sql/ctl/dim_match.ctl log=logs/dim_match.log
--   sqlldr userid=ipl_user/password@orclpdb control=sql/ctl/fact_deliveries.ctl direct=true log=logs/fact_deliveries.log
-- =============================================================================

-- Optional: Create an Oracle Directory object for External Table / Data Pump loads
-- CREATE OR REPLACE DIRECTORY ipl_cleaned_dir AS 'C:\Users\ankit\.gemini\antigravity\scratch\ipl-player-performance-dashboard\data\cleaned';
-- GRANT READ, WRITE ON DIRECTORY ipl_cleaned_dir TO ipl_user;

-- Post-Load Integrity Verification Query
SELECT 'DIM_PLAYER'      AS table_name, COUNT(*) AS row_count FROM dim_player
UNION ALL
SELECT 'DIM_TEAM'        AS table_name, COUNT(*) AS row_count FROM dim_team
UNION ALL
SELECT 'DIM_VENUE'       AS table_name, COUNT(*) AS row_count FROM dim_venue
UNION ALL
SELECT 'DIM_MATCH'       AS table_name, COUNT(*) AS row_count FROM dim_match
UNION ALL
SELECT 'FACT_DELIVERIES' AS table_name, COUNT(*) AS row_count FROM fact_deliveries;
