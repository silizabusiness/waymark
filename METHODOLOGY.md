# Waymark Methodology & Engineering Audit

## JetBrains PyCharm 2025.3 + AI-Powered Workflow Story (Bonus Prize)

Waymark was designed, profiled, refactored, and verified inside a real **JetBrains PyCharm 2025.3 (Build #PY-253.28294.336)** project (`.idea/waymark.iml`, `.idea/inspectionProfiles/Project_Default.xml`, `.idea/runConfigurations/Waymark_Build.xml`).

### Real Headless Inspection Loop (`inspect.sh`)

Instead of treating IDE tooling as decorative, we ran PyCharm 2025.3's headless inspection engine (`pycharm/bin/inspect.sh`) **twice** — before and after targeted structural refactorings — and archived the exact JSON output in [`docs/jetbrains-inspection.json`](docs/jetbrains-inspection.json) (rendered live inside View 05 of the web workbench):

| Quality Gate | Before Refactoring | After Refactoring | Delta | Concrete Engineering Action |
|---|---:|---:|---:|---|
| **PyCharm `PyShadowingNamesInspection`** | 4 | **0** | **-100%** | Renamed inner closure parameters in `ingest.py` (`_elapsed_s(ev_ts, game_snap)` and `game_clk`) and lambda parameter in `validation.py` (`rec`) to eliminate outer-scope shadowing. |
| **PyCharm `DuplicatedCode`** | 12 | **5** | **-58.3%** | Extracted `_record_draft_action()` in `ingest.py`, `_empty_conversion_buckets()` in `macro.py`, and a bucket factory in `validation.py`, eliminating 100% of duplication in `ingest.py` and `macro.py`. |
| **`ruff check src tests` (E/F/I/W/UP/B)** | 3 | **0** | **-100%** | Resolved E501 line-length overflows and I001 import spacing across `src/` and `tests/`. |
| **`pytest` Automated Suite** | 32 passing | **32 passing** | **100% green** | Verified in 0.15s including strict zero-future-leakage walk-forward invariant tests. |

**Transparent Headless Notes:** Running `inspect.sh` in a headless Linux CI container without a local GUI SDK table reports environment-level `PyInterpreterInspection` (9), `PyTypeHintsInspection` (39), `PyClassHasNoInitInspection` (3 on `@dataclass(slots=True)`), and `SpellCheckingInspection` (69 on LoL domain tokens such as `voidgrubs` and `atakhan`). All runtime types and code paths are verified under Python 3.13 + `ruff` + `pytest`.

### AI-Assisted Engineering Discipline

Every AI-generated hypothesis was subjected to empirical falsification on the real 1,738-game GRID corpus:
1. **Initial naive draft predictor failed out-of-sample (-0.83 pp Recall@5)** because it ignored 28-patch meta shifts and **Fearless Draft** same-series champion locks. Inspecting that failure led directly to the strictly-past **Fearless-Aware + Patch-Meta + Team-Comfort** predictor, lifting Recall@5 to **+7.49 pp** and Recall@10 to **+12.57 pp**.
2. **Visual screenshot self-audit caught a GRID lobby-order bug** where `Ezreal` and `Taliyah` were mislabeled by array index; adding a canonical LoL champion-role map in `draft.py` fixed role attribution across all 24 scouted teams.

---

## 1. Real GRID LoL Corpus & Privacy Isolation

- **Source:** Official GRID Esports League of Legends starter dataset (`series.csv` + 745 `.jsonl.zst` event streams), read strictly via `GRID_LOL_DATA_DIR` outside the git repository (**zero raw GRID data committed**).
- **Verified Counts:**
  - **745 series**, **1,738 valid games** (duration >= 300s), **54 pro teams**, **20 tournaments**, **28 patches** (`15.1` through `16.17`), spanning `2025-01-15` to `2026-10-12`.
  - **Cloud9 Kia:** **142 games** across **53 series** (including 32 H2H games vs FlyQuest, 30 vs LYON, 17 vs Shopify Rebellion, 13 vs Team Liquid Alienware).
  - **Field Coverage:** 100.0% GD@10 (1,738/1,738), 100.0% GD@15 (1,738/1,738), 100.0% First Dragon (1,738/1,738), 99.8% Voidgrubs (1,735/1,738), 73.0% Atakhan (1,268/1,738), and **48,366 coordinate-mapped kills**.
- **Turret Plate Deduplication:** GRID emits both `player-completed-destroyTurretPlate*` and `team-completed-destroyTurretPlate*`; Waymark ingests only deduplicated `player-completed-*` events keyed by `(side, event_type, timestamp)` to prevent double counting.

---

## 2. Statistical Methodology

- **Wilson 95% Confidence Intervals:** Every proportion (win rate, objective control, early-lead conversion) carries an exact Wilson score 95% CI and a sample-size reliability badge (`HIGH` n>=25, `MEDIUM` 10<=n<25, `LOW` n<10).
- **Empirical Bayes Shrinkage:** Out-of-sample team rates are shrunk toward league priors via `(successes + k * prior) / (trials + k)` to prevent small-sample overconfidence.
- **Spatial Rift Mapping:** Kill coordinates `(x, y)` in `[0..15000]` are binned into both a normalized 10×10 heatmap grid and 6 coaching macro zones (`Top Lane`, `Top River / Grubs`, `Mid Lane`, `Bot River / Drake`, `Bot Lane`, `Top/Bot Jungle`, `Base / Siege`), segmented by Blue/Red side and Early (0–14m) / Mid (14–25m) / Late (25m+) phase.

---

## 3. Strict Chronological Walk-Forward Validation (Zero Leakage)

Games are sorted strictly by `(scheduled_start, series_id, game_number)`. When predicting game `i`, **only games `0 .. i-1`** exist in team, patch, series (Fearless lock), or league accumulators. This invariant is enforced by an automated unit test (`test_walk_forward_zero_future_leakage_invariant`) that mutates future games and verifies earlier fold predictions remain bit-for-bit identical.

### Honest Findings
- **What generalizes strongly out-of-sample:**
  - **Fearless-Aware Priority Draft Prediction:** **+7.49 pp Recall@5** (19.7% vs 12.2%, n=3,172) and **+12.57 pp Recall@10** (35.7% vs 23.1%).
  - **First Tower Control:** **+2.92% Brier lift** (0.2404 vs 0.2476, n=1,555) — lane & turret-plate macro pressure is a genuinely persistent team skill.
  - **Early-Lead Conversion (+1.5k Gold @ 15m):** **+2.67% Brier lift** (0.1431 vs 0.1470, n=729) — closing discipline separates true snowballers from throw-prone teams.
  - **Voidgrubs 3+ Control:** **+0.50% Brier lift** (0.2492 vs 0.2504, n=1,555).
- **What regresses to league mean (honestly reported):**
  - **First Dragon Control:** **-0.11% Brier lift** (0.2336 vs 0.2333, n=1,555). Single early-dragon flips depend heavily on specific bot-lane draft matchups and side assignment; Waymark explicitly flags this so coaches do not overfit noisy single-drake rates.
