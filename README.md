# DataCraft — 7-Day Data Analytics Mastery Bootcamp

An interactive, local-first 1-week coding & analytics bootcamp designed to take you beyond beginner level in **SQL, Python (Pandas/NumPy), Excel Formulas, and DAX** while breaking AI-coding dependency.

## Quick Start

1. Double-click `start.bat` (Windows) **or** run:
   ```powershell
   python run.py
   ```
2. Open your browser to `http://127.0.0.1:8000`.

## Features
- **7-Day Structured Curriculum (2–3 hrs/day)**:
  - **Day 1**: Quick Revision & Baseline Diagnostic across all 4 tools
  - **Day 2**: Advanced SQL (CTEs, Window Functions, `LAG`, Anti-Joins, Deduplication, Fan-Out Debug)
  - **Day 3**: Advanced Python (Dirty Data ETL, `groupby().transform()`, `np.select`, `pivot_table`, Rolling Trends)
  - **Day 4**: Advanced Excel (`XLOOKUP`, 2D `INDEX`/`MATCH`, `SUMIFS`/`AVERAGEIFS`, `FILTER`/`SORT`/`UNIQUE`, `LET`/`IFS`) + **35-min Mid-Week Exam**
  - **Day 5**: Advanced DAX (`SUMX`+`RELATED`, `CALCULATE` overrides, `REMOVEFILTERS`, `RANKX`, `SAMEPERIODLASTYEAR`, `VAR` scoping)
  - **Day 6**: Cross-Tool Translation (same problem solved in SQL, Python, Excel & DAX) + Production Debugging
  - **Day 7**: **60-min Closed-Book Final Practical Exam** (8 mixed tasks) & Independence Scorecard
- **Live Engines & Auto-Grading**: Real DuckDB SQL, sandboxed Pandas/NumPy, interactive in-browser Excel Grid + `.xlsx` workbook verifier, and live Filter-Context DAX Pivot + Slicers simulator.
- **Anti-AI Discipline**: Independence Score (`Solo` vs `Hint 1` / `Hint 2` / `Solution Viewed`), Strict No-Paste Mode toggle, offline Quick Revision Cheat Sheet (locked during Timed Tests), and local SQLite persistence (`data/progress.db`).
- **Real Practice Exports**: Download `novacart_excel_practice.xlsx` and `novacart_powerbi_bundle.zip` directly from the app.

## Running Automated Tests
```powershell
python -m pytest tests/ -v
```
