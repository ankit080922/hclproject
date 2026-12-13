# IPL Player Performance Dashboard (2008–2024)

**Domain:** Sports & Entertainment (T20 Franchise Cricket — Indian Premier League)  
**Stack:** Python (Pandas, NumPy, Jupyter, SQLite Parity) • Oracle SQL (Star Schema DDL, SQL*Loader, Views, Window Rankings) • Power BI (`.pbip` / TMDL / DAX + Interactive HTML Preview)

---

## Project Objectives & Acceptance Criteria
- **End-to-End Star Schema ETL:** Clean raw Kaggle IPL `matches.csv` (`1,095` rows) and `deliveries.csv` (`260,920` rows) into Oracle-ready dimension and fact tables (`dim_player`, `dim_team`, `dim_venue`, `dim_match`, `fact_deliveries`).
- **Official Cricket Accounting & Edge Cases:**
  - **Not-Out Innings:** `Batting Average = Runs / NULLIF(Dismissals, 0)`, excluding `retired hurt` and Super Overs (`is_super_over = 0`).
  - **Ranking Ties:** Exposes both `RANK()` and `DENSE_RANK()` with deterministic cricket tie-breakers (`strike_rate DESC`, `economy_rate ASC`).
  - **Missing / Zero Balls Data:** `NULLIF` guards prevent division-by-zero errors (`ORA-01476` / `ZeroDivisionError`) when `balls_faced = 0` or `NULL`.
- **5-Player Benchmark Verification:** Verified `V Kohli`, `MS Dhoni`, `RG Sharma`, `DA Warner`, and `JJ Bumrah` against official 2008–2024 IPL stats.
- **Interactive Dashboard:** Player cards, season slicers (`2008–2024`), Orange/Purple Cap leaderboards, drill-down trajectories, and a head-to-head **Player Comparison** page.

---

## Repository Structure

```text
ipl-player-performance-dashboard/
├── data/
│   ├── raw/                         # Kaggle IPL CSVs (matches.csv, deliveries.csv)
│   └── cleaned/                     # Star Schema CSVs, aggregations & audit JSONs
├── docs/
│   ├── 01_problem_statement_and_kpis.md
│   ├── 02_star_schema_diagram.md    # Mermaid ER / Star Schema diagram
│   ├── 03_data_quality_report.md    # Raw defect metrics & remediation log
│   ├── 04_verification_5_players.md # Official stat reconciliation & edge-case tests
│   └── 05_insights_summary.md       # Key tournament & player takeaways
├── python/
│   ├── clean_ipl_data.py            # Production ETL & Star Schema builder
│   ├── verify_official_stats.py     # 5-player & SQLite relational verification suite
│   └── ipl_data_cleaning.ipynb      # Interactive Jupyter notebook
├── sql/
│   ├── 01_ddl_star_schema.sql       # Oracle DDL (PK/FK/Check constraints & indexes)
│   ├── 02_load_data.sql             # Oracle SQL*Loader invocation & load audit
│   ├── 03_views_batting_bowling.sql # Career, season, phase & player-card Oracle views
│   ├── 04_analytical_queries.sql    # Verification, Orange/Purple Cap & edge-case queries
│   └── ctl/                         # SQL*Loader control files (.ctl)
└── powerbi/
    ├── IPL_Player_Dashboard.pbip    # Power BI Project (open & Save As .pbix in Power BI Desktop)
    ├── IPL_Player_Dashboard.SemanticModel/ # TMDL Star Schema + DAX measures
    ├── IPL_Player_Dashboard.Report/        # PBIR multi-page report layout
    ├── dax_measures.dax             # Standalone documented DAX measure library
    ├── theme_ipl_dark.json          # Custom IPL dark theme JSON
    ├── POWER_BI_BUILD_GUIDE.md      # Step-by-step .pbip -> .pbix instructions
    └── preview_dashboard.html       # Self-contained interactive HTML dashboard preview
```

---

## Quick Start

### 1. Run Python Cleaning & Verification
```bash
python python/clean_ipl_data.py
python python/verify_official_stats.py
```

### 2. Deploy to Oracle Database
```sql
@sql/01_ddl_star_schema.sql
-- Load cleaned CSVs via SQL*Loader (see sql/02_load_data.sql)
@sql/03_views_batting_bowling.sql
@sql/04_analytical_queries.sql
```

### 3. Open Dashboard
- **Instant Interactive Preview:** Open `powerbi/preview_dashboard.html` in any browser to test season slicers, player cards, drill-down, and Player Comparison.
- **Power BI Desktop (`.pbix`):** Open `powerbi/IPL_Player_Dashboard.pbip` in Power BI Desktop (March 2024+), refresh data, and **File → Save As → `.pbix`** (see [powerbi/POWER_BI_BUILD_GUIDE.md](powerbi/POWER_BI_BUILD_GUIDE.md)).

---

## 5-Player Verification Summary (2008–2024)

| Player | Runs | Innings | Not Outs | Batting Avg | Strike Rate | Wickets |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Virat Kohli (`V Kohli`)** | 8,004 | 244 | 37 | 38.67 | 131.97 | 4 |
| **Rohit Sharma (`RG Sharma`)** | 6,628 | 252 | 29 | 29.72 | 131.14 | 15 |
| **David Warner (`DA Warner`)** | 6,565 | 184 | 22 | 40.52 | 139.77 | 0 |
| **MS Dhoni (`MS Dhoni`)** | 5,243 | 228 | 94 | 39.13 | 137.54 | 0 |
| **Jasprit Bumrah (`JJ Bumrah`)** | 68 | 27 | 20 | 9.71 | 87.18 | 165 |

*(See [docs/04_verification_5_players.md](docs/04_verification_5_players.md) for detailed reconciliation notes and edge-case test results.)*
