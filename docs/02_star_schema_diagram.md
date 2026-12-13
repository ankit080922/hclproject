# Star Schema & Entity-Relationship Architecture

## 1. Design Rationale
Ball-by-ball IPL telemetry (`deliveries.csv`) contains ~260,000+ rows. Querying raw flat CSVs directly in BI tools creates slow joins, duplicate team names, and incorrect aggregations when combining match-level attributes (season, venue, winner) with delivery-level metrics (runs, wickets, extras).

We model the warehouse as a **Kimball Star Schema** centered on `FACT_DELIVERIES`, supported by four conformed dimensions (`DIM_PLAYER`, `DIM_TEAM`, `DIM_VENUE`, `DIM_MATCH`) and two pre-aggregated analytical views/tables (`AGG_PLAYER_BATTING_SEASON`, `AGG_PLAYER_BOWLING_SEASON`) for rapid Power BI player-card rendering and SQL ranking.

---

## 2. Star Schema Diagram (Mermaid)

```mermaid
erDiagram
    DIM_MATCH ||--o{ FACT_DELIVERIES : "has deliveries"
    DIM_VENUE ||--o{ DIM_MATCH : "hosted at"
    DIM_TEAM ||--o{ DIM_MATCH : "team1 / team2 / winner"
    DIM_TEAM ||--o{ FACT_DELIVERIES : "batting_team / bowling_team"
    DIM_PLAYER ||--o{ FACT_DELIVERIES : "batter"
    DIM_PLAYER ||--o{ FACT_DELIVERIES : "bowler"
    DIM_PLAYER ||--o{ FACT_DELIVERIES : "non_striker"
    DIM_PLAYER ||--o{ FACT_DELIVERIES : "player_dismissed"
    DIM_PLAYER ||--o{ DIM_MATCH : "player_of_match"

    DIM_PLAYER {
        NUMBER player_id PK
        VARCHAR2 player_name UK
        VARCHAR2 primary_role
        NUMBER first_season
        NUMBER last_season
        NUMBER total_matches
    }

    DIM_TEAM {
        NUMBER team_id PK
        VARCHAR2 team_name UK
        VARCHAR2 team_short_code
        VARCHAR2 canonical_franchise
        NUMBER is_active_franchise
    }

    DIM_VENUE {
        NUMBER venue_id PK
        VARCHAR2 venue_name UK
        VARCHAR2 city
        VARCHAR2 country
    }

    DIM_MATCH {
        NUMBER match_id PK
        NUMBER season
        DATE match_date
        VARCHAR2 match_type
        NUMBER venue_id FK
        NUMBER team1_id FK
        NUMBER team2_id FK
        NUMBER toss_winner_id FK
        VARCHAR2 toss_decision
        NUMBER winner_id FK
        VARCHAR2 result_type
        NUMBER result_margin
        NUMBER super_over_flag
        NUMBER player_of_match_id FK
    }

    FACT_DELIVERIES {
        NUMBER delivery_id PK
        NUMBER match_id FK
        NUMBER inning
        NUMBER batting_team_id FK
        NUMBER bowling_team_id FK
        NUMBER over_num
        NUMBER ball_num
        VARCHAR2 match_phase
        NUMBER batter_id FK
        NUMBER bowler_id FK
        NUMBER non_striker_id FK
        NUMBER batsman_runs
        NUMBER extra_runs
        NUMBER total_runs
        VARCHAR2 extras_type
        NUMBER is_legal_ball
        NUMBER is_batter_ball
        NUMBER is_bowler_run
        NUMBER is_wicket
        VARCHAR2 dismissal_kind
        NUMBER player_dismissed_id FK
        NUMBER fielder_id FK
        NUMBER is_bowler_wicket
        NUMBER is_super_over
    }
```

---

## 3. Grain & Table Responsibilities

| Table | Grain | Primary Key | Notes |
| :--- | :--- | :--- | :--- |
| **`DIM_PLAYER`** | One row per unique player | `player_id` | Surrogate key; standardizes player names and classifies `Batsman`, `Bowler`, or `All-Rounder`. |
| **`DIM_TEAM`** | One row per canonical IPL franchise | `team_id` | Maps historical aliases (e.g., `Delhi Daredevils` → `Delhi Capitals`, `Rising Pune Supergiants` → `Rising Pune Supergiant`). |
| **`DIM_VENUE`** | One row per standardized stadium | `venue_id` | Deduplicates stadium aliases (e.g., `Feroz Shah Kotla` → `Arun Jaitley Stadium`, `M.Chinnaswamy Stadium` → `M Chinnaswamy Stadium`). |
| **`DIM_MATCH`** | One row per IPL match | `match_id` | Retains official Kaggle/Cricsheet `match_id`, normalized `season` (integer year), and `DATE` column. |
| **`FACT_DELIVERIES`** | One row per bowled delivery | `delivery_id` | Enriched with pre-computed cricket flags (`is_legal_ball`, `is_batter_ball`, `is_bowler_wicket`, `match_phase`) so SQL/DAX measures stay clean and fast. |

## 4. Handling Player Comparison in Power BI
To enable side-by-side **Player Comparison** (Player A vs. Player B on the same report page without slicer cross-filtering conflict), the Power BI model includes:
- Primary dimension `DIM_PLAYER` (filtered by **Player A** slicer)
- Disconnected comparison dimension `DIM_PLAYER_COMPARE` (filtered by **Player B** slicer, driving `Player B` comparison measures via `TREATAS`).
