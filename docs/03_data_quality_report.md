# Data Quality Report — IPL Dataset (2008–2024)

## 1. Executive Summary
Raw IPL match and ball-by-ball CSVs (`data/raw/matches.csv` and `data/raw/deliveries.csv`) covering **1,095 matches** and **260,920 deliveries** across **2008–2024** were audited and cleaned via `python/clean_ipl_data.py`. Every data-quality defect identified during profiling was deterministically resolved and validated against relational constraints and official tournament records.

---

## 2. Raw Dataset Profiling & Remediation Summary

| Quality Dimension | Raw Finding | Remediation Applied | Post-Clean Result |
| :--- | :--- | :--- | :--- |
| **Fixed-Width Whitespace Padding** | `deliveries.csv` contained leading/trailing padding on **16 of 17 column headers** and **4,174,720 string cells** | Stripped all headers and string columns via `.str.strip()` | `0` padded headers or cells |
| **String `"NA"` & Blank Placeholders** | **1,160** cells in `matches.csv` and **994,301** cells in `deliveries.csv` held literal `"NA"` or whitespace blanks | Converted `"NA"`, `"na"`, `"N/A"`, `"null"`, `""` to true `NULL`/`pd.NA` | Clean SQL/Oracle `NULL` semantics |
| **Franchise Renames & Aliases** | Historical names (*Delhi Daredevils*, *Kings XI Punjab*, *Royal Challengers Bangalore*, *Rising Pune Supergiants*) fragmented career/team filters across **143,564** cell values | Canonicalized to current franchise identities in `DIM_TEAM` (`15` rows) | Unified franchise continuity across 17 seasons |
| **Venue & City Duplication** | **58** raw venue strings (e.g., `M.Chinnaswamy Stadium` vs `M Chinnaswamy Stadium`, `Feroz Shah Kotla` vs `Arun Jaitley Stadium`) | Standardized via `VENUE_CANONICAL_MAP` & normalized `Bangalore` → `Bengaluru` | Consolidated to **36** canonical stadiums |
| **Missing Cities** | **51** matches had `NULL` city (primarily UAE COVID-era venues) | Imputed city & country (`UAE`, `South Africa`, `India`) from canonical venue map | `0` unresolved venue countries |
| **Missing Match Winners / POM** | **5** matches had `NULL` `winner` and `player_of_match` (abandoned/no-result games) and **19** had `NULL` `result_margin` | Preserved as nullable `FK` (`Int64`) in `DIM_MATCH` with `ON` joins | Referential integrity preserved |
| **Duplicate Delivery Rows** | Checked exact row duplicates across all 17 raw delivery attributes | Audited with `deliveries.duplicated().sum()` | **0** exact duplicate deliveries |
| **Super Over Contamination** | **161** deliveries occurred in Super Overs (`inning > 2`) | Tagged with `is_super_over = 1`; excluded from official career/season batting & bowling aggregates | Official IPL career totals preserved |

---

## 3. Cricket Accounting & Edge-Case Controls

### A. Extras & Bowler Responsibility
- **Wides (`extras_type = 'wides'`)**: Excluded from `is_batter_ball` (`0`) and `is_legal_ball` (`0`), but charged to `bowler_runs_conceded`.
- **No-Balls (`extras_type = 'noballs'`)**: Included in `is_batter_ball` (`1`), excluded from `is_legal_ball` (`0`), and charged to `bowler_runs_conceded`.
- **Byes / Leg-Byes / Penalty**: Included in `is_batter_ball` (`1`) and `is_legal_ball` (`1`), but **excluded** from `bowler_runs_conceded`.
- **Dismissal Credit**: Only `bowled`, `caught`, `lbw`, `stumped`, `caught and bowled`, and `hit wicket` set `is_bowler_wicket = 1`. `run out`, `retired hurt`, `retired out`, and `obstructing the field` are excluded from bowler wicket totals.

### B. Edge Cases Verified in Pipeline & SQL Views
1. **Not-Out Innings & `retired hurt`**:
   - Found **253** season-level batting records where `dismissals = 0` (e.g., `JR Hazlewood`: 19 runs, 0 outs; `AJ Hosein`: 16 runs, 0 outs).
   - `retired hurt` is excluded from dismissals; `Batting Average` returns `NULL` via `NULLIF(dismissals, 0)`.
2. **Missing / Zero Balls Data**:
   - Found **3** season-level batting rows (`A Nel` in career audit: 1 inning, 0 runs, 0 balls faced — dismissed at non-striker's end / faced 0 legal deliveries) where `balls_faced = 0`.
   - Protected Strike Rate and Economy with `NULLIF(balls, 0)` so zero or missing ball counts return `NULL` rather than raising `ORA-01476` / `ZeroDivisionError`.
3. **Ties in Season Rankings**:
   - Identified **19** Top-15 season batting tie rows (e.g., IPL 2024: `PD Salt` & `YBK Jaiswal` tied on `435` runs at Rank 14; IPL 2016: `G Gambhir` & `S Dhawan` tied on `501` runs at Rank 4) and **262** Top-10 season bowling tie rows (e.g., IPL 2024: 5 bowlers tied on `19` wickets at Rank 4).
   - Both `RANK()` and `DENSE_RANK()` plus deterministic cricket tie-breakers (`strike_rate DESC`, `economy_rate ASC`) are exposed in SQL views.
