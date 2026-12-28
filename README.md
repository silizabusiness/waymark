# WAYMARK

**League of Legends Macro Scouting & Draft Intelligence Workbench**  
Built for the **Cloud9 × JetBrains Hackathon — Category 2 (League of Legends)**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-E5B95C?style=for-the-badge)](https://silizabusiness.github.io/waymark/)
[![License: MIT](https://img.shields.io/badge/License-MIT-2DD4BF?style=for-the-badge)](LICENSE)
[![Tests: 32 Passing](https://img.shields.io/badge/pytest-32%20passing-2DD4BF?style=for-the-badge)](tests/test_waymark.py)
[![Ruff: 0 Errors](https://img.shields.io/badge/ruff-0%20errors-E5B95C?style=for-the-badge)](pyproject.toml)

---

## Why Waymark?

Most League of Legends hackathon tools stop at static Fearless Draft pick/ban boards. Coaches preparing **Cloud9 Kia** for a series need to know *why* a rival drafts a composition and *how* it translates into Summoner's Rift macro execution:

- **1,738 real pro games** across **745 official GRID series** (54 teams, 28 patches `15.1–16.17`, **142 Cloud9 Kia games**, **48,366 coordinate-mapped kills**).
- **Macro-to-Draft Bridge:** Connects verified objective tempo, 10m/15m lane economy, and early-lead conversion directly to the exact champion picks, Jungle+Mid / Bot+Support synergy duos, and priority target bans that power them.
- **Strict Zero-Leakage Walk-Forward Validation:** Every out-of-sample prediction uses strictly prior games, honestly reporting both verified positive lifts and metrics that regress to league mean.

---

## Live Interactive Workbench (5 Complete Views)

Open the live zero-backend workbench at **[https://silizabusiness.github.io/waymark/](https://silizabusiness.github.io/waymark/)**:

1. **Matchup Brief** — Executive **Cloud9 Kia vs Rival** scouting card (Head-to-Head record, rival macro identity, closing archetype, 6 KPI delta cards, Top 3 actionable coaching levers, target bans, Cloud9 Kia comfort counters, plus **Copy Markdown Brief** and **Export JSON Brief**).
2. **Objective & Tempo** — Median capture timestamp timeline (Voidgrubs, Dragon, Tower, Herald, Atakhan, Baron), Blue/Red side splits, Top/Mid/Bot turret plate distribution, and the **Early-Lead Conversion Matrix** with Wilson 95% confidence intervals.
3. **Rift Pressure Map** — Interactive **Summoner's Rift 10×10 spatial kill-density heatmap** with live toggles for Team, Side (All / Blue / Red), and Game Phase (All / Early 0–14m / Mid 14–25m / Late 25m+).
4. **Macro-to-Draft Bridge** — Role-accurate champion pool linked to First Dragon %, Voidgrubs 3+ %, Avg GD@15, Blue/Red side priority, ban pressure, and high-synergy Jungle+Mid & Bot+Support duos.
5. **Validation & PyCharm** — 5-fold strict chronological walk-forward proof + live **JetBrains PyCharm 2025.3** `inspect.sh` before/after telemetry.

---

## Verified Walk-Forward Results (Zero Future Leakage)

| Out-of-Sample Task | Samples | Waymark Model | League Baseline | Lift | Verdict |
|---|---:|---:|---:|---:|---|
| **Fearless-Aware Priority Draft Recall@5** | 3,172 | **19.7%** | 12.2% | **+7.49 pp** | STRONG POSITIVE LIFT |
| **Fearless-Aware Priority Draft Recall@10** | 3,172 | **35.7%** | 23.1% | **+12.57 pp** | STRONG POSITIVE LIFT |
| **First Tower Control (Blue vs Red)** | 1,555 | **0.2404** Brier | 0.2476 Brier | **+2.92%** | POSITIVE LIFT |
| **Early-Lead Conversion (+1.5k Gold @ 15m)** | 729 | **0.1431** Brier | 0.1470 Brier | **+2.67%** | POSITIVE LIFT |
| **Voidgrubs 3+ Control (Blue vs Red)** | 1,555 | **0.2492** Brier | 0.2504 Brier | **+0.50%** | MARGINAL LIFT |
| **First Dragon Control (Blue vs Red)** | 1,555 | 0.2336 Brier | 0.2333 Brier | -0.11% | REGRESSES TO LEAGUE MEAN |

---

## Quickstart

Raw GRID `.jsonl.zst` files are kept strictly outside this repository and referenced via `GRID_LOL_DATA_DIR`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Point to your local GRID LoL directory containing series.csv + events_*_grid.jsonl.zst
export GRID_LOL_DATA_DIR=/path/to/grid/lol

# Ingest all 745 series (~15.5s parallel) and build docs/data/waymark-bundle.json
waymark build

# Generate an executive Markdown brief in the terminal
waymark brief --opponent "FlyQuest"

# Run test suite (32 tests including zero-leakage invariant) & linter
pytest -q
ruff check src tests
```

---

## Documentation & Artifacts

- **Methodology & JetBrains PyCharm 2025.3 AI Workflow Story:** [`METHODOLOGY.md`](METHODOLOGY.md)
- **PyCharm 2025.3 Inspection JSON Archive:** [`docs/jetbrains-inspection.json`](docs/jetbrains-inspection.json)
- **6-Page Studio Pitch Deck PDF:** [`docs/profile/waymark-pitch-deck.pdf`](docs/profile/waymark-pitch-deck.pdf)
- **License:** [MIT](LICENSE)
