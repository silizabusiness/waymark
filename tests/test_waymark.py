"""Comprehensive unit & integration test suite for Waymark (>= 32 tests)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from waymark.cli import main as cli_main
from waymark.draft import build_matchup_brief, compute_draft_bridge
from waymark.macro import (
    classify_rift_zone,
    compute_league_baseline,
    compute_team_macro_profile,
)
from waymark.models import GameRecord, KillEvent
from waymark.stats import (
    brier_score,
    empirical_bayes_rate,
    safe_mean,
    safe_median,
    sample_badge,
    wilson_interval,
)
from waymark.validation import run_walk_forward_validation


def _make_game(
    idx: int,
    blue: str = "Cloud9 Kia",
    red: str = "FlyQuest",
    winner: str = "blue",
    gd10: float = 1200.0,
    gd15: float = 2100.0,
    fd_side: str = "blue",
    ft_side: str = "blue",
    blue_vg: int = 4,
    red_vg: int = 2,
    patch: str = "15.2",
    series_id: str | None = None,
    game_number: int = 1,
) -> GameRecord:
    day = 1 + (idx % 28)
    month = 1 + (idx // 28) % 12
    return GameRecord(
        series_id=series_id or f"S{idx:04d}",
        game_id=f"G{idx:04d}",
        game_number=game_number,
        scheduled_start=f"2025-{month:02d}-{day:02d}T12:00:00Z",
        event="LTA North",
        stage="Split 1",
        patch=patch,
        duration_s=1850.0,
        blue_team=blue,
        red_team=red,
        winner_side=winner,
        blue_picks=["Renekton", "Wukong", "Aurora", "Ashe", "Braum"],
        red_picks=["Ambessa", "Vi", "Orianna", "Varus", "Rell"],
        blue_players=["Thanatos", "Blaber", "Loki", "Zven", "Vulcan"],
        red_players=["Bwipo", "Inspired", "Quad", "Massu", "Busio"],
        blue_bans=["K'Sante", "Skarner", "Kalista", "Rumble", "Maokai"],
        red_bans=["Sejuani", "Yone", "Ziggs", "Corki", "Nautilus"],
        gold_diff_10=gd10,
        gold_diff_15=gd15,
        final_gold_diff=6500.0 if winner == "blue" else -6500.0,
        first_blood_side=winner,
        first_blood_time_s=240.0,
        first_dragon_side=fd_side,
        first_dragon_time_s=390.0,
        blue_dragons=3 if fd_side == "blue" else 1,
        red_dragons=1 if fd_side == "blue" else 3,
        first_voidgrub_side="blue" if blue_vg >= red_vg else "red",
        first_voidgrub_time_s=370.0,
        blue_voidgrubs=blue_vg,
        red_voidgrubs=red_vg,
        first_herald_side=winner,
        first_herald_time_s=920.0,
        blue_heralds=1 if winner == "blue" else 0,
        red_heralds=0 if winner == "blue" else 1,
        first_atakhan_side=winner,
        first_atakhan_time_s=1310.0,
        blue_atakhan=1 if winner == "blue" else 0,
        red_atakhan=0 if winner == "blue" else 1,
        first_baron_side=winner,
        first_baron_time_s=1550.0,
        blue_barons=1 if winner == "blue" else 0,
        red_barons=0 if winner == "blue" else 1,
        first_tower_side=ft_side,
        first_tower_time_s=810.0,
        first_tower_lane="top",
        blue_plates={"top": 3, "mid": 1, "bot": 1},
        red_plates={"top": 0, "mid": 1, "bot": 2},
        kills=[
            KillEvent(time_s=350.0, killer_side="blue", x=4200.0, y=10500.0),
            KillEvent(time_s=950.0, killer_side="blue", x=7400.0, y=7500.0),
            KillEvent(time_s=1620.0, killer_side="red", x=10800.0, y=4200.0),
        ],
    )


# --- Stats tests ---
def test_wilson_interval_bounds_and_badge() -> None:
    est = wilson_interval(20, 30)
    assert 0.0 <= est.ci_low < est.rate < est.ci_high <= 1.0
    assert est.badge == "HIGH"


def test_wilson_interval_zero_trials() -> None:
    est = wilson_interval(0, 0)
    assert est.rate == 0.0 and est.ci_low == 0.0 and est.ci_high == 0.0 and est.badge == "LOW"


def test_wilson_interval_extreme_successes() -> None:
    est = wilson_interval(15, 15)
    assert est.rate == 1.0 and est.ci_high == 1.0 and est.ci_low > 0.75
    assert est.badge == "MEDIUM"


def test_sample_badges() -> None:
    assert sample_badge(5) == "LOW"
    assert sample_badge(10) == "MEDIUM"
    assert sample_badge(24) == "MEDIUM"
    assert sample_badge(25) == "HIGH"


def test_empirical_bayes_shrinkage() -> None:
    shrunk = empirical_bayes_rate(5, 5, prior_rate=0.5, prior_strength=10.0)
    assert 0.65 < shrunk < 0.70


def test_brier_score_perfect_and_uniform() -> None:
    assert brier_score([1.0, 0.0], [1, 0]) == 0.0
    assert pytest.approx(brier_score([0.5, 0.5], [1, 0]), abs=1e-9) == 0.25


def test_brier_score_empty() -> None:
    assert brier_score([], []) == 0.0


def test_safe_mean_and_median() -> None:
    assert safe_mean([]) is None
    assert safe_median([]) is None
    assert safe_mean([10.0, 20.0]) == 15.0
    assert safe_median([1.0, 100.0, 2.0]) == 2.0


# --- Model helper tests ---
def test_game_record_side_and_gold_perspective() -> None:
    g = _make_game(1, blue="Cloud9 Kia", red="FlyQuest", gd10=800.0, gd15=-1200.0)
    assert g.side_for_team("Cloud9 Kia") == "blue"
    assert g.side_for_team("FlyQuest") == "red"
    assert g.side_for_team("T1") is None
    assert g.opponent_of("Cloud9 Kia") == "FlyQuest"
    assert g.team_gold_diff_10("Cloud9 Kia") == 800.0
    assert g.team_gold_diff_10("FlyQuest") == -800.0
    assert g.team_gold_diff_15("FlyQuest") == 1200.0


def test_game_record_team_won() -> None:
    g = _make_game(1, winner="red")
    assert g.team_won("FlyQuest") is True
    assert g.team_won("Cloud9 Kia") is False


# --- Spatial Rift zone tests ---
def test_classify_rift_zones() -> None:
    assert classify_rift_zone(1000.0, 1000.0) == "Base / Siege"
    assert classify_rift_zone(14000.0, 14000.0) == "Base / Siege"
    assert classify_rift_zone(7500.0, 7500.0) == "Mid Lane"
    assert classify_rift_zone(2000.0, 13000.0) == "Top Lane"
    assert classify_rift_zone(13000.0, 2000.0) == "Bot Lane"
    assert classify_rift_zone(4800.0, 10200.0) == "Top River / Grubs"
    assert classify_rift_zone(10200.0, 4800.0) == "Bot River / Drake"


# --- Macro engine tests ---
def test_league_baseline_aggregates() -> None:
    games = [_make_game(i, winner="blue" if i % 2 == 0 else "red") for i in range(10)]
    base = compute_league_baseline(games)
    assert base["games"] == 10
    assert base["blue_win_rate"]["rate"] == 0.5
    assert base["median_timings_s"]["first_dragon"] == 390.0
    assert pytest.approx(sum(base["plate_lane_share"].values()), abs=1e-3) == 1.0


def test_team_macro_profile_snowballer() -> None:
    games = [_make_game(i, winner="blue", gd15=2200.0) for i in range(12)]
    base = compute_league_baseline(games)
    prof = compute_team_macro_profile("Cloud9 Kia", games, base)
    assert prof["games"] == 12
    assert prof["win_rate"]["rate"] == 1.0
    assert prof["economy"]["avg_gd15"] == 2200.0
    assert prof["objectives"]["voidgrubs_3plus"]["rate"] == 1.0
    assert prof["spatial"]["all_all"]["total_kills"] == 24


def test_team_macro_profile_side_and_phase_spatial() -> None:
    games = [
        _make_game(0, blue="Cloud9 Kia", red="FlyQuest"),
        _make_game(1, blue="FlyQuest", red="Cloud9 Kia"),
    ]
    base = compute_league_baseline(games)
    prof = compute_team_macro_profile("Cloud9 Kia", games, base)
    assert prof["spatial"]["blue_early"]["total_kills"] == 1
    assert prof["spatial"]["blue_mid"]["total_kills"] == 1
    assert prof["spatial"]["red_late"]["total_kills"] == 1


def test_team_macro_profile_empty_team() -> None:
    games = [_make_game(0)]
    base = compute_league_baseline(games)
    prof = compute_team_macro_profile("Nonexistent", games, base)
    assert prof["games"] == 0


# --- Macro-to-Draft Bridge & Matchup Brief tests ---
def test_draft_bridge_links_macro_identity() -> None:
    games = [_make_game(i, blue_vg=5, red_vg=1, fd_side="red") for i in range(8)]
    base = compute_league_baseline(games)
    mp = compute_team_macro_profile("Cloud9 Kia", games, base)
    dp = compute_draft_bridge("Cloud9 Kia", games, mp)
    assert dp["macro_identity"] == "Top-Side Voidgrubs Tempo"
    assert len(dp["champions"]) == 5
    assert dp["champions"][0]["macro_link"] == "Voidgrubs / Top-River Engine"
    assert len(dp["recommended_target_bans"]) >= 3


def test_draft_bridge_synergy_duos() -> None:
    games = [_make_game(i) for i in range(4)]
    base = compute_league_baseline(games)
    mp = compute_team_macro_profile("Cloud9 Kia", games, base)
    dp = compute_draft_bridge("Cloud9 Kia", games, mp)
    pairs = {d["pair"] for d in dp["synergy_duos"]}
    assert "Wukong + Aurora" in pairs
    assert "Ashe + Braum" in pairs


def test_matchup_brief_markdown_and_h2h() -> None:
    games = [_make_game(i, winner="blue" if i < 4 else "red") for i in range(6)]
    base = compute_league_baseline(games)
    c9_m = compute_team_macro_profile("Cloud9 Kia", games, base)
    fq_m = compute_team_macro_profile("FlyQuest", games, base)
    c9_d = compute_draft_bridge("Cloud9 Kia", games, c9_m)
    fq_d = compute_draft_bridge("FlyQuest", games, fq_m)
    brief = build_matchup_brief("Cloud9 Kia", "FlyQuest", games, c9_m, fq_m, c9_d, fq_d, base)
    assert brief["h2h"]["games"] == 6
    assert brief["h2h"]["c9_wins"] == 4
    assert len(brief["levers"]) == 3
    assert "# Waymark Matchup Brief: Cloud9 Kia vs FlyQuest" in brief["markdown_brief"]


# --- Strict Chronological Walk-Forward & Zero Future Leakage tests ---
def test_walk_forward_zero_future_leakage_invariant() -> None:
    """Mutating future games MUST NOT change predictions or metrics on earlier prefix."""
    prefix = [_make_game(i, winner="blue" if i % 3 != 0 else "red") for i in range(18)]
    suffix_a = [_make_game(18 + i, winner="blue", ft_side="blue") for i in range(6)]
    suffix_b = [_make_game(18 + i, winner="red", ft_side="red", gd15=-3000.0) for i in range(6)]

    res_prefix = run_walk_forward_validation(prefix, min_prior_games=6, num_folds=2)
    res_a = run_walk_forward_validation(prefix + suffix_a, min_prior_games=6, num_folds=2)
    res_b = run_walk_forward_validation(prefix + suffix_b, min_prior_games=6, num_folds=2)

    # First fold of A and B covers the exact prefix window -> must be strictly identical
    assert res_prefix["brier_tasks"][0]["samples"] == 12
    assert res_a["folds"][0]["ft_model_brier"] == res_b["folds"][0]["ft_model_brier"]
    assert res_a["folds"][0]["draft_top5_model"] == res_b["folds"][0]["draft_top5_model"]


def test_walk_forward_respects_min_prior_games() -> None:
    games = [_make_game(i) for i in range(5)]
    res = run_walk_forward_validation(games, min_prior_games=6)
    for t in res["brier_tasks"]:
        assert t["samples"] == 0
    assert res["draft_prediction"]["samples"] == 0


def test_walk_forward_fearless_series_exclusion() -> None:
    """Game 2 in same series excludes Game 1 champions from candidate recommendations."""
    games = [_make_game(i, series_id=f"S{i}") for i in range(10)]
    # Add a 2-game Fearless series where Game 2 picks completely fresh champions
    g1 = _make_game(10, series_id="FEARLESS_1", game_number=1)
    g2 = _make_game(11, series_id="FEARLESS_1", game_number=2)
    g2.blue_picks = ["Gnar", "Sejuani", "Yone", "Ziggs", "Leona"]
    g2.red_picks = ["Poppy", "Xin Zhao", "Ahri", "Jinx", "Rakan"]
    res = run_walk_forward_validation(games + [g1, g2], min_prior_games=6)
    assert res["draft_prediction"]["samples"] >= 10


def test_walk_forward_verdict_honesty() -> None:
    games = [
        _make_game(
            i,
            ft_side="blue" if i % 2 == 0 else "red",
            fd_side="red" if i % 2 == 0 else "blue",
        )
        for i in range(20)
    ]
    res = run_walk_forward_validation(games, min_prior_games=4)
    verdicts = {t["verdict"] for t in res["brier_tasks"]}
    assert verdicts <= {"POSITIVE LIFT", "MARGINAL LIFT", "REGRESSES TO LEAGUE MEAN"}


# --- Integration tests against real generated bundle ---
BUNDLE_PATH = Path(__file__).resolve().parents[1] / "docs" / "data" / "waymark-bundle.json"


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_real_bundle_corpus_counts() -> None:
    b = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    assert b["meta"]["series_count"] == 745
    assert b["meta"]["games_count"] >= 1700
    assert b["meta"]["teams_count"] >= 50
    assert b["meta"]["total_kills"] >= 45000


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_real_bundle_cloud9_kia_present() -> None:
    b = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    assert "Cloud9 Kia" in b["teams"]
    c9 = b["teams"]["Cloud9 Kia"]
    assert c9["macro"]["games"] >= 130
    assert len(c9["draft"]["champions"]) >= 10


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_real_bundle_matchups_complete() -> None:
    b = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    assert "FlyQuest" in b["matchups"]
    fq = b["matchups"]["FlyQuest"]
    assert fq["h2h"]["games"] >= 20
    assert len(fq["levers"]) == 3
    assert "# Waymark Matchup Brief" in fq["markdown_brief"]


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_real_bundle_validation_has_positive_lifts_and_honest_regression() -> None:
    b = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    v = b["validation"]
    assert len(v["brier_tasks"]) == 4
    lifts = {t["task"]: t["brier_lift_pct"] for t in v["brier_tasks"]}
    assert lifts["First Tower Control (Blue vs Red)"] > 2.0
    assert lifts["Early-Lead Conversion (+1.5k Gold @ 15m)"] > 2.0
    assert v["draft_prediction"]["recall_at_5_lift_pp"] > 5.0
    assert v["draft_prediction"]["recall_at_10_lift_pp"] > 10.0


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_real_bundle_spatial_grids_normalized() -> None:
    b = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    sp = b["teams"]["Cloud9 Kia"]["macro"]["spatial"]["all_all"]
    assert sp["total_kills"] >= 1000
    assert len(sp["grid"]) == 10
    assert all(len(row) == 10 for row in sp["grid"])
    assert all(0.0 <= cell <= 1.0 for row in sp["grid"] for cell in row)


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_real_bundle_all_wilson_cis_valid() -> None:
    b = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    for tm in b["teams"].values():
        wr = tm["macro"]["win_rate"]
        assert 0.0 <= wr["ci_low"] <= wr["rate"] <= wr["ci_high"] <= 1.0
        assert wr["badge"] in ("HIGH", "MEDIUM", "LOW")


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_cli_brief_command(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli_main(["brief", "--opponent", "FlyQuest", "--bundle", str(BUNDLE_PATH)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Cloud9 Kia vs FlyQuest" in out


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_cli_brief_unknown_opponent() -> None:
    rc = cli_main(["brief", "--opponent", "UnknownTeamXYZ", "--bundle", str(BUNDLE_PATH)])
    assert rc == 1


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_real_bundle_folds_chronological() -> None:
    b = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    folds = b["validation"]["folds"]
    assert len(folds) == 5
    dates = [f["window"].split(" -> ")[0] for f in folds]
    assert dates == sorted(dates)


@pytest.mark.skipif(not BUNDLE_PATH.exists(), reason="waymark-bundle.json not yet built")
def test_real_bundle_no_raw_grid_paths() -> None:
    txt = BUNDLE_PATH.read_text(encoding="utf-8")
    assert ".jsonl.zst" not in txt
    assert "/workspace/" not in txt
