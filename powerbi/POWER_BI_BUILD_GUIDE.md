# Power BI Dashboard (`.pbip` → `.pbix`) Build & Usage Guide

> **Note:** Because Power BI `.pbix` is a proprietary binary container compiled by Power BI Desktop, this repository ships a complete **Power BI Project (`.pbip`)** in `powerbi/` (plus TMDL semantic model, DAX measure library, custom theme JSON, and an instant browser preview at `powerbi/preview_dashboard.html`). Opening `IPL_Player_Dashboard.pbip` in Power BI Desktop and clicking **File → Save As → `.pbix`** produces the compiled `.pbix` artifact in one step.

---

## 1. Prerequisites
1. **Power BI Desktop** (March 2024 or newer — supports PBIP/TMDL).
2. Run `python python/clean_ipl_data.py` so `data/cleaned/*.csv` is populated.
   *(If you moved the project folder, update the `DataFolder` Power Query parameter inside Power BI Desktop: **Transform Data → Edit Parameters** → set `DataFolder` to your local `data\cleaned\` path.)*

---

## 2. Opening & Exporting to `.pbix`
1. Double-click `powerbi/IPL_Player_Dashboard.pbip` in Windows Explorer (or open from Power BI Desktop via **File → Open**).
2. Click **Refresh** in the Home ribbon to load `dim_player`, `dim_team`, `dim_venue`, `dim_match`, `fact_deliveries`, and pre-aggregated season/phase tables.
3. Import `powerbi/theme_ipl_dark.json` via **View → Themes → Browse for themes** (if not auto-applied).
4. Click **File → Save As** and choose **Power BI Desktop files (*.pbix)** to save `IPL_Player_Dashboard.pbix`.

---

## 3. Dashboard Page Architecture & Visuals

### Page 1: Executive Overview & Top Performers by Season
- **Slicers:** `dim_match[season]` (dropdown/tile), `dim_team[team_name]`, `dim_venue[country]`.
- **KPI Cards:** Total Matches, Total Runs, Total Wickets, Overall Boundary %.
- **Orange Cap Leaderboard (Table/Bar):** `dim_player[player_name]`, `[Total Runs]`, `[Batting Average]`, `[Batting Strike Rate]`, `[Season Runs Rank (Dense)]`.
- **Purple Cap Leaderboard (Table/Bar):** `dim_player[player_name]`, `[Wickets]`, `[Economy Rate]`, `[Bowling Average]`, `[Season Wickets Rank (Dense)]`.
- **Drill-Through / Drill-Down:** Season → Match Date → Venue → Player Innings.

### Page 2: Player Cards & Career Drill-Down
- **Player Slicer:** Single-select search slicer on `dim_player[player_name]`.
- **Batting Player Card:** Matches, Innings, Not-Outs, Total Runs, Batting Average, Strike Rate, High Score, 50s / 100s, Boundary %.
- **Bowling Player Card:** Bowling Innings, Overs Bowled, Runs Conceded, Wickets, Economy Rate, Bowling Average, Bowling Strike Rate.
- **Season Trajectory Line/Column Chart:** Axis = `dim_match[season]`, Values = `[Total Runs]` (or `[Wickets]`) with drill-down into `dim_match[match_date]` & `dim_venue[venue_name]`.

### Page 3: Player Comparison (Head-to-Head)
- **Dual Slicers:**
  - Left Slicer: `dim_player[player_name]` (**Player A**)
  - Right Slicer: `dim_player_compare[player_name]` (**Player B** — disconnected comparison table driven via `TREATAS`)
- **Comparison Matrix:** Side-by-side Runs, Batting Avg, Strike Rate, Wickets, Economy Rate.
- **Phase-Wise Comparison Clustered Bar:** Powerplay (Overs 1–6) vs. Middle (7–15) vs. Death (16–20) Strike Rate & Economy.
