"""Bundle exporter for Waymark static GitHub Pages workbench."""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from waymark.draft import build_matchup_brief, compute_draft_bridge
from waymark.ingest import load_corpus
from waymark.macro import compute_league_baseline, compute_team_macro_profile
from waymark.validation import run_walk_forward_validation

C9_TEAM = "Cloud9 Kia"


def build_bundle(
    data_dir: str | Path | None = None,
    output_path: str | Path = "docs/data/waymark-bundle.json",
    top_n_teams: int = 24,
) -> dict[str, Any]:
    """Run full Waymark pipeline and write compact JSON bundle for the web workbench."""
    games, meta = load_corpus(data_dir=data_dir)
    baseline = compute_league_baseline(games)

    team_counts: Counter[str] = Counter()
    c9_opponents: Counter[str] = Counter()
    for g in games:
        team_counts[g.blue_team] += 1
        team_counts[g.red_team] += 1
        opp = g.opponent_of(C9_TEAM)
        if opp:
            c9_opponents[opp] += 1

    selected: list[str] = [C9_TEAM]
    for opp, _ in c9_opponents.most_common():
        if opp not in selected and team_counts[opp] >= 3:
            selected.append(opp)
    for tm, _ in team_counts.most_common(top_n_teams):
        if tm not in selected:
            selected.append(tm)
    selected = selected[:top_n_teams]

    teams_out: dict[str, dict[str, Any]] = {}
    for tm in selected:
        macro_p = compute_team_macro_profile(tm, games, baseline)
        draft_p = compute_draft_bridge(tm, games, macro_p)
        teams_out[tm] = {
            "macro": macro_p,
            "draft": draft_p,
            "is_c9_opponent": tm in c9_opponents,
            "h2h_games_vs_c9": c9_opponents.get(tm, 0),
        }

    matchups_out: dict[str, dict[str, Any]] = {}
    c9_macro = teams_out[C9_TEAM]["macro"]
    c9_draft = teams_out[C9_TEAM]["draft"]
    for tm in selected:
        if tm == C9_TEAM:
            continue
        matchups_out[tm] = build_matchup_brief(
            C9_TEAM,
            tm,
            games,
            c9_macro,
            teams_out[tm]["macro"],
            c9_draft,
            teams_out[tm]["draft"],
            baseline,
        )

    validation = run_walk_forward_validation(games)

    bundle = {
        "version": "1.0.0",
        "generated_at": datetime.now(UTC).isoformat(),
        "c9_team": C9_TEAM,
        "meta": meta,
        "league_baseline": baseline,
        "team_order": selected,
        "teams": teams_out,
        "matchups": matchups_out,
        "validation": validation,
    }

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(bundle, separators=(",", ":")), encoding="utf-8")
    return bundle
