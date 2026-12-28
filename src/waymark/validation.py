"""Strict chronological walk-forward validation (zero future leakage)."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from waymark.models import GameRecord
from waymark.stats import brier_score, empirical_bayes_rate


def _verdict_brier(lift_pct: float) -> str:
    if lift_pct >= 1.5:
        return "POSITIVE LIFT"
    if lift_pct > 0.0:
        return "MARGINAL LIFT"
    return "REGRESSES TO LEAGUE MEAN"


def _verdict_recall(lift_pp: float) -> str:
    if lift_pp >= 3.0:
        return "STRONG POSITIVE LIFT"
    if lift_pp > 0.0:
        return "POSITIVE LIFT"
    return "REGRESSES TO LEAGUE MEAN"


def run_walk_forward_validation(
    games: list[GameRecord],
    min_prior_games: int = 6,
    num_folds: int = 5,
) -> dict[str, Any]:
    """Evaluate strictly out-of-sample chronological predictions against league baselines.

    Invariant: When predicting game i, ONLY games with index < i are visible in
    team, patch, series (Fearless Draft), or league state. Zero future leakage.
    """
    ordered = sorted(games, key=lambda rec: (rec.scheduled_start, rec.series_id, rec.game_number))

    team_ft: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    team_vg3: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    team_fd: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    team_conv15: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    team_champ_weights: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    team_games_seen: Counter[str] = Counter()

    series_used_champs: dict[str, set[str]] = defaultdict(set)
    patch_champ_counts: dict[str, Counter[str]] = defaultdict(Counter)
    league_champ_counts: Counter[str] = Counter()

    league_ft_blue = [0, 0]
    league_vg3_blue = [0, 0]
    league_fd_blue = [0, 0]
    league_conv15 = [0, 0]

    buckets: dict[str, tuple[list[float], list[float], list[int]]] = {
        k: ([], [], []) for k in ("ft", "vg", "fd", "c15")
    }
    ft_m, ft_b, ft_y = buckets["ft"]
    vg_m, vg_b, vg_y = buckets["vg"]
    fd_m, fd_b, fd_y = buckets["fd"]
    c15_m, c15_b, c15_y = buckets["c15"]

    draft_r5_model: list[float] = []
    draft_r5_base: list[float] = []
    draft_r10_model: list[float] = []
    draft_r10_base: list[float] = []

    fold_records: list[dict[str, Any]] = []

    for idx, g in enumerate(ordered):
        bt = g.blue_team
        rt = g.red_team

        prior_ft_base = league_ft_blue[0] / league_ft_blue[1] if league_ft_blue[1] >= 10 else 0.50
        prior_vg_base = (
            league_vg3_blue[0] / league_vg3_blue[1] if league_vg3_blue[1] >= 10 else 0.50
        )
        prior_fd_base = league_fd_blue[0] / league_fd_blue[1] if league_fd_blue[1] >= 10 else 0.50
        prior_c15_base = league_conv15[0] / league_conv15[1] if league_conv15[1] >= 10 else 0.78

        ft_m_err: float | None = None
        ft_b_err: float | None = None

        if team_games_seen[bt] >= min_prior_games and team_games_seen[rt] >= min_prior_games:
            # Task 1: First Tower Control (Blue vs Red)
            if g.first_tower_side in ("blue", "red"):
                b_ft = empirical_bayes_rate(team_ft[bt][0], team_ft[bt][1], 0.50, 16.0)
                r_ft = empirical_bayes_rate(team_ft[rt][0], team_ft[rt][1], 0.50, 16.0)
                p_ft = max(0.05, min(0.95, prior_ft_base + 0.5 * (b_ft - r_ft)))
                y_ft = 1 if g.first_tower_side == "blue" else 0
                ft_m.append(p_ft)
                ft_b.append(prior_ft_base)
                ft_y.append(y_ft)
                ft_m_err = (p_ft - y_ft) ** 2
                ft_b_err = (prior_ft_base - y_ft) ** 2

            # Task 2: Voidgrubs 3+ Control (Blue vs Red)
            b_vg = empirical_bayes_rate(team_vg3[bt][0], team_vg3[bt][1], 0.50, 16.0)
            r_vg = empirical_bayes_rate(team_vg3[rt][0], team_vg3[rt][1], 0.50, 16.0)
            p_vg = max(0.05, min(0.95, prior_vg_base + 0.5 * (b_vg - r_vg)))
            y_vg = 1 if g.blue_voidgrubs >= 3 else 0
            vg_m.append(p_vg)
            vg_b.append(prior_vg_base)
            vg_y.append(y_vg)

            # Task 3: First Dragon Control (Blue vs Red)
            if g.first_dragon_side in ("blue", "red"):
                b_fd = empirical_bayes_rate(team_fd[bt][0], team_fd[bt][1], 0.50, 10.0)
                r_fd = empirical_bayes_rate(team_fd[rt][0], team_fd[rt][1], 0.50, 10.0)
                p_fd = max(0.05, min(0.95, prior_fd_base + 0.5 * (b_fd - r_fd)))
                y_fd = 1 if g.first_dragon_side == "blue" else 0
                fd_m.append(p_fd)
                fd_b.append(prior_fd_base)
                fd_y.append(y_fd)

        # Task 4: Early-Lead Conversion (win given GD@15 >= +1500g)
        if g.gold_diff_15 is not None and abs(g.gold_diff_15) >= 1500.0:
            leader = bt if g.gold_diff_15 >= 1500.0 else rt
            leader_side = "blue" if leader == bt else "red"
            if team_games_seen[leader] >= min_prior_games:
                p_conv = empirical_bayes_rate(
                    team_conv15[leader][0], team_conv15[leader][1], prior_c15_base, 10.0
                )
                y_conv = 1 if g.winner_side == leader_side else 0
                c15_m.append(p_conv)
                c15_b.append(prior_c15_base)
                c15_y.append(y_conv)

        # Task 5: Fearless-Aware Patch + Team Priority Draft Prediction
        r5_val: float | None = None
        r5_bval: float | None = None
        used_in_series = series_used_champs[g.series_id]
        if league_champ_counts:
            meta_top5 = {c for c, _ in league_champ_counts.most_common(5)}
            meta_top10 = {c for c, _ in league_champ_counts.most_common(10)}
            p_cnt = patch_champ_counts[g.patch]
            p_tot = sum(p_cnt.values())
            g_tot = sum(league_champ_counts.values()) or 1
            for tm, picks in ((bt, g.blue_picks), (rt, g.red_picks)):
                if len(picks) == 5 and team_games_seen[tm] >= min_prior_games:
                    tw = team_champ_weights[tm]
                    tw_sum = sum(tw.values()) or 1.0
                    cands = [
                        c
                        for c in (
                            set(tw.keys()) | set(p_cnt.keys()) | set(league_champ_counts.keys())
                        )
                        if c not in used_in_series
                    ]
                    scored = sorted(
                        cands,
                        key=lambda c: -(
                            0.22 * (tw.get(c, 0.0) / tw_sum)
                            + 0.58
                            * (
                                p_cnt.get(c, 0) / p_tot
                                if p_tot >= 20
                                else league_champ_counts.get(c, 0) / g_tot
                            )
                            + 0.20 * (league_champ_counts.get(c, 0) / g_tot)
                        ),
                    )
                    actual = set(picks)
                    r5_m = len(actual & set(scored[:5])) / 5.0
                    r5_b = len(actual & meta_top5) / 5.0
                    r10_m = len(actual & set(scored[:10])) / 5.0
                    r10_b = len(actual & meta_top10) / 5.0
                    draft_r5_model.append(r5_m)
                    draft_r5_base.append(r5_b)
                    draft_r10_model.append(r10_m)
                    draft_r10_base.append(r10_b)
                    r5_val = r5_m
                    r5_bval = r5_b

        if ft_m_err is not None or r5_val is not None:
            fold_records.append(
                {
                    "idx": idx,
                    "date": g.scheduled_start[:10],
                    "ft_m_err": ft_m_err,
                    "ft_b_err": ft_b_err,
                    "r5_m": r5_val,
                    "r5_b": r5_bval,
                }
            )

        # ---- STRICTLY POST-PREDICTION STATE UPDATE ----
        team_games_seen[bt] += 1
        team_games_seen[rt] += 1

        if g.first_tower_side in ("blue", "red"):
            league_ft_blue[1] += 1
            if g.first_tower_side == "blue":
                league_ft_blue[0] += 1
                team_ft[bt][0] += 1
            else:
                team_ft[rt][0] += 1
            team_ft[bt][1] += 1
            team_ft[rt][1] += 1

        league_vg3_blue[1] += 1
        if g.blue_voidgrubs >= 3:
            league_vg3_blue[0] += 1
            team_vg3[bt][0] += 1
        if g.red_voidgrubs >= 3:
            team_vg3[rt][0] += 1
        team_vg3[bt][1] += 1
        team_vg3[rt][1] += 1

        if g.first_dragon_side in ("blue", "red"):
            league_fd_blue[1] += 1
            if g.first_dragon_side == "blue":
                league_fd_blue[0] += 1
                team_fd[bt][0] += 1
            else:
                team_fd[rt][0] += 1
            team_fd[bt][1] += 1
            team_fd[rt][1] += 1

        if g.gold_diff_15 is not None and abs(g.gold_diff_15) >= 1500.0:
            leader = bt if g.gold_diff_15 >= 1500.0 else rt
            leader_side = "blue" if leader == bt else "red"
            won = 1 if g.winner_side == leader_side else 0
            team_conv15[leader][0] += won
            team_conv15[leader][1] += 1
            league_conv15[0] += won
            league_conv15[1] += 1

        for tm, picks in ((bt, g.blue_picks), (rt, g.red_picks)):
            tw = team_champ_weights[tm]
            for c in list(tw.keys()):
                tw[c] *= 0.90
            for c in picks:
                tw[c] += 1.0
                patch_champ_counts[g.patch][c] += 1
                league_champ_counts[c] += 1
                series_used_champs[g.series_id].add(c)

    def _brier_task(
        name: str, m_p: list[float], b_p: list[float], y: list[int]
    ) -> dict[str, Any]:
        mb = brier_score(m_p, y)
        bb = brier_score(b_p, y)
        lift = ((bb - mb) / bb * 100.0) if bb > 0 else 0.0
        m_acc = (
            sum(1 for p, o in zip(m_p, y, strict=True) if (p >= 0.5) == bool(o)) / len(y)
            if y
            else 0.0
        )
        b_acc = (
            sum(1 for p, o in zip(b_p, y, strict=True) if (p >= 0.5) == bool(o)) / len(y)
            if y
            else 0.0
        )
        return {
            "task": name,
            "samples": len(y),
            "model_brier": round(mb, 5),
            "baseline_brier": round(bb, 5),
            "brier_lift_pct": round(lift, 2),
            "model_accuracy": round(m_acc, 4),
            "baseline_accuracy": round(b_acc, 4),
            "verdict": _verdict_brier(lift),
        }

    r5_m_avg = sum(draft_r5_model) / len(draft_r5_model) if draft_r5_model else 0.0
    r5_b_avg = sum(draft_r5_base) / len(draft_r5_base) if draft_r5_base else 0.0
    r10_m_avg = sum(draft_r10_model) / len(draft_r10_model) if draft_r10_model else 0.0
    r10_b_avg = sum(draft_r10_base) / len(draft_r10_base) if draft_r10_base else 0.0

    folds: list[dict[str, Any]] = []
    if fold_records:
        chunk = max(1, len(fold_records) // num_folds)
        for fi in range(num_folds):
            sub = fold_records[fi * chunk : (fi + 1) * chunk if fi < num_folds - 1 else None]
            if not sub:
                continue
            ft_errs_m = [r["ft_m_err"] for r in sub if r["ft_m_err"] is not None]
            ft_errs_b = [r["ft_b_err"] for r in sub if r["ft_b_err"] is not None]
            r5_ms = [r["r5_m"] for r in sub if r["r5_m"] is not None]
            r5_bs = [r["r5_b"] for r in sub if r["r5_b"] is not None]
            folds.append(
                {
                    "fold": fi + 1,
                    "window": f"{sub[0]['date']} -> {sub[-1]['date']}",
                    "evaluated_games": len(sub),
                    "ft_model_brier": round(sum(ft_errs_m) / len(ft_errs_m), 4)
                    if ft_errs_m
                    else None,
                    "ft_baseline_brier": round(sum(ft_errs_b) / len(ft_errs_b), 4)
                    if ft_errs_b
                    else None,
                    "draft_top5_model": round(sum(r5_ms) / len(r5_ms), 4) if r5_ms else None,
                    "draft_top5_baseline": round(sum(r5_bs) / len(r5_bs), 4) if r5_bs else None,
                }
            )

    return {
        "protocol": "Strict chronological walk-forward (zero future leakage)",
        "min_prior_games": min_prior_games,
        "total_games": len(ordered),
        "brier_tasks": [
            _brier_task("First Tower Control (Blue vs Red)", ft_m, ft_b, ft_y),
            _brier_task("Early-Lead Conversion (+1.5k Gold @ 15m)", c15_m, c15_b, c15_y),
            _brier_task("Voidgrubs 3+ Control (Blue vs Red)", vg_m, vg_b, vg_y),
            _brier_task("First Dragon Control (Blue vs Red)", fd_m, fd_b, fd_y),
        ],
        "draft_prediction": {
            "samples": len(draft_r5_model),
            "recall_at_5_model": round(r5_m_avg, 4),
            "recall_at_5_baseline": round(r5_b_avg, 4),
            "recall_at_5_lift_pp": round((r5_m_avg - r5_b_avg) * 100.0, 2),
            "recall_at_10_model": round(r10_m_avg, 4),
            "recall_at_10_baseline": round(r10_b_avg, 4),
            "recall_at_10_lift_pp": round((r10_m_avg - r10_b_avg) * 100.0, 2),
            "verdict": _verdict_recall((r5_m_avg - r5_b_avg) * 100.0),
        },
        "folds": folds,
    }
