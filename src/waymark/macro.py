"""Objective tempo, lane economy, early-lead conversion, and spatial Rift pressure."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from waymark.models import GameRecord
from waymark.stats import safe_mean, safe_median, wilson_interval

RIFT_MAX = 15000.0
GRID_SIZE = 10


def classify_rift_zone(x: float, y: float) -> str:
    """Map Summoner's Rift (x, y) coordinates into 6 coaching macro zones."""
    nx = max(0.0, min(1.0, x / RIFT_MAX))
    ny = max(0.0, min(1.0, y / RIFT_MAX))
    if (nx < 0.22 and ny < 0.22) or (nx > 0.78 and ny > 0.78):
        return "Base / Siege"
    if abs(nx - ny) <= 0.14:
        return "Mid Lane"
    if ny >= 0.74 or nx <= 0.24:
        return "Top Lane"
    if nx >= 0.74 or ny <= 0.24:
        return "Bot Lane"
    if abs((nx + ny) - 1.0) <= 0.20:
        return "Top River / Grubs" if ny > nx else "Bot River / Drake"
    return "Top Jungle" if ny > nx else "Bot Jungle"


def _phase_of(time_s: float) -> str:
    if time_s < 840.0:
        return "early"
    if time_s < 1500.0:
        return "mid"
    return "late"


def _empty_conversion_buckets() -> dict[str, list[int]]:
    return {
        "ahead_10m_1k": [0, 0],
        "ahead_15m_1500": [0, 0],
        "behind_15m_1500": [0, 0],
        "first_dragon": [0, 0],
        "voidgrubs_3plus": [0, 0],
        "first_tower": [0, 0],
        "first_baron": [0, 0],
    }


def _empty_spatial() -> dict[str, Any]:
    return {
        "zones": Counter(),
        "grid": [[0] * GRID_SIZE for _ in range(GRID_SIZE)],
        "total": 0,
    }


def _add_kill_point(bucket: dict[str, Any], x: float, y: float) -> None:
    zone = classify_rift_zone(x, y)
    bucket["zones"][zone] += 1
    gx = min(GRID_SIZE - 1, max(0, int((x / RIFT_MAX) * GRID_SIZE)))
    gy = min(GRID_SIZE - 1, max(0, int((y / RIFT_MAX) * GRID_SIZE)))
    bucket["grid"][gy][gx] += 1
    bucket["total"] += 1


def _finalize_spatial(bucket: dict[str, Any]) -> dict[str, Any]:
    total = bucket["total"] or 1
    zone_shares = {
        z: round(c / total, 4)
        for z, c in sorted(bucket["zones"].items(), key=lambda kv: -kv[1])
    }
    max_cell = max((max(row) for row in bucket["grid"]), default=0) or 1
    norm_grid = [
        [round(cell / max_cell, 3) for cell in row]
        for row in bucket["grid"]
    ]
    return {
        "total_kills": bucket["total"],
        "zone_counts": dict(bucket["zones"]),
        "zone_shares": zone_shares,
        "grid": norm_grid,
        "raw_grid": bucket["grid"],
    }


def compute_league_baseline(games: list[GameRecord]) -> dict[str, Any]:
    """Compute league-wide macro, tempo, economy, and conversion baselines."""
    n = len(games)
    blue_wins = sum(1 for g in games if g.winner_side == "blue")

    fd_times = [g.first_dragon_time_s for g in games if g.first_dragon_time_s is not None]
    vg_times = [g.first_voidgrub_time_s for g in games if g.first_voidgrub_time_s is not None]
    hr_times = [g.first_herald_time_s for g in games if g.first_herald_time_s is not None]
    ak_times = [g.first_atakhan_time_s for g in games if g.first_atakhan_time_s is not None]
    br_times = [g.first_baron_time_s for g in games if g.first_baron_time_s is not None]
    ft_times = [g.first_tower_time_s for g in games if g.first_tower_time_s is not None]
    fb_times = [g.first_blood_time_s for g in games if g.first_blood_time_s is not None]
    durations = [g.duration_s for g in games]

    blue_fd = sum(1 for g in games if g.first_dragon_side == "blue")
    fd_trials = sum(1 for g in games if g.first_dragon_side is not None)
    blue_vg3 = sum(1 for g in games if g.blue_voidgrubs >= 3)
    blue_hr = sum(1 for g in games if g.first_herald_side == "blue")
    hr_trials = sum(1 for g in games if g.first_herald_side is not None)
    blue_ft = sum(1 for g in games if g.first_tower_side == "blue")
    ft_trials = sum(1 for g in games if g.first_tower_side is not None)

    vg_first_count = 0
    both_obj_count = 0
    for g in games:
        if g.first_voidgrub_time_s is not None and g.first_dragon_time_s is not None:
            both_obj_count += 1
            if g.first_voidgrub_time_s < g.first_dragon_time_s:
                vg_first_count += 1

    conv_counts = _empty_conversion_buckets()
    plates_total = {"top": 0, "mid": 0, "bot": 0}
    for g in games:
        for lane in ("top", "mid", "bot"):
            plates_total[lane] += g.blue_plates.get(lane, 0) + g.red_plates.get(lane, 0)
        for side in ("blue", "red"):
            won = 1 if g.winner_side == side else 0
            sign = 1.0 if side == "blue" else -1.0
            if g.gold_diff_10 is not None and sign * g.gold_diff_10 >= 1000.0:
                conv_counts["ahead_10m_1k"][0] += won
                conv_counts["ahead_10m_1k"][1] += 1
            if g.gold_diff_15 is not None:
                gd15 = sign * g.gold_diff_15
                if gd15 >= 1500.0:
                    conv_counts["ahead_15m_1500"][0] += won
                    conv_counts["ahead_15m_1500"][1] += 1
                elif gd15 <= -1500.0:
                    conv_counts["behind_15m_1500"][0] += won
                    conv_counts["behind_15m_1500"][1] += 1
            if g.first_dragon_side == side:
                conv_counts["first_dragon"][0] += won
                conv_counts["first_dragon"][1] += 1
            vg_c = g.blue_voidgrubs if side == "blue" else g.red_voidgrubs
            if vg_c >= 3:
                conv_counts["voidgrubs_3plus"][0] += won
                conv_counts["voidgrubs_3plus"][1] += 1
            if g.first_tower_side == side:
                conv_counts["first_tower"][0] += won
                conv_counts["first_tower"][1] += 1
            if g.first_baron_side == side:
                conv_counts["first_baron"][0] += won
                conv_counts["first_baron"][1] += 1

    pt_sum = sum(plates_total.values()) or 1
    return {
        "games": n,
        "blue_win_rate": wilson_interval(blue_wins, n).to_dict(),
        "avg_duration_s": round(safe_mean(durations) or 0.0, 1),
        "median_timings_s": {
            "first_blood": round(safe_median(fb_times) or 0.0, 1),
            "first_dragon": round(safe_median(fd_times) or 0.0, 1),
            "first_voidgrub": round(safe_median(vg_times) or 0.0, 1),
            "first_herald": round(safe_median(hr_times) or 0.0, 1),
            "first_tower": round(safe_median(ft_times) or 0.0, 1),
            "first_atakhan": round(safe_median(ak_times) or 0.0, 1),
            "first_baron": round(safe_median(br_times) or 0.0, 1),
        },
        "blue_side_control": {
            "first_dragon": wilson_interval(blue_fd, fd_trials).to_dict(),
            "voidgrubs_3plus": wilson_interval(blue_vg3, n).to_dict(),
            "first_herald": wilson_interval(blue_hr, hr_trials).to_dict(),
            "first_tower": wilson_interval(blue_ft, ft_trials).to_dict(),
        },
        "voidgrubs_before_dragon": wilson_interval(vg_first_count, both_obj_count).to_dict(),
        "plate_lane_share": {
            lane: round(plates_total[lane] / pt_sum, 4) for lane in ("top", "mid", "bot")
        },
        "conversion": {
            k: wilson_interval(v[0], v[1]).to_dict() for k, v in conv_counts.items()
        },
    }


def _classify_conversion_archetype(
    ahead_rate: float,
    league_ahead: float,
    behind_rate: float,
    league_behind: float,
) -> str:
    ahead_delta = ahead_rate - league_ahead
    behind_delta = behind_rate - league_behind
    if ahead_delta >= 0.04 and behind_delta >= 0.03:
        return "CLOSER + RESILIENT"
    if ahead_delta >= 0.04:
        return "SNOWBALLER"
    if ahead_delta <= -0.05:
        return "THROW-PRONE"
    if behind_delta >= 0.05:
        return "COMEBACK SPECIALIST"
    return "BALANCED"


def compute_team_macro_profile(
    team: str,
    games: list[GameRecord],
    baseline: dict[str, Any],
) -> dict[str, Any]:
    """Build complete objective tempo, economy, conversion, and spatial profile for a team."""
    t_games = [g for g in games if g.side_for_team(team) is not None]
    n = len(t_games)
    if n == 0:
        return {"team": team, "games": 0}

    wins = sum(1 for g in t_games if g.team_won(team))
    side_stats: dict[str, dict[str, int]] = {
        "blue": {"games": 0, "wins": 0, "fd": 0, "vg3": 0, "hr": 0, "ft": 0, "br": 0, "ak": 0},
        "red": {"games": 0, "wins": 0, "fd": 0, "vg3": 0, "hr": 0, "ft": 0, "br": 0, "ak": 0},
    }

    gd10_vals: list[float] = []
    gd15_vals: list[float] = []
    durations: list[float] = []
    fd_times: list[float] = []
    vg_times: list[float] = []
    hr_times: list[float] = []
    ak_times: list[float] = []
    br_times: list[float] = []
    ft_times: list[float] = []
    fb_wins = 0
    fd_wins = 0
    fd_trials = 0
    vg3_wins = 0
    hr_wins = 0
    hr_trials = 0
    ak_wins = 0
    ak_trials = 0
    br_wins = 0
    br_trials = 0
    ft_wins = 0
    ft_trials = 0
    vg_first = 0
    vg_first_trials = 0
    ft_lanes = Counter()
    plates = {"top": 0, "mid": 0, "bot": 0}
    opp_plates = {"top": 0, "mid": 0, "bot": 0}

    conv = _empty_conversion_buckets()

    spatial_raw: dict[str, dict[str, Any]] = {}
    for sf in ("all", "blue", "red"):
        for pf in ("all", "early", "mid", "late"):
            spatial_raw[f"{sf}_{pf}"] = _empty_spatial()

    patch_buckets: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])

    for g in t_games:
        side = g.side_for_team(team)
        assert side is not None
        won = 1 if g.winner_side == side else 0
        durations.append(g.duration_s)

        st = side_stats[side]
        st["games"] += 1
        st["wins"] += won

        pb = patch_buckets[g.patch]
        pb[0] += 1
        pb[1] += won

        gd10 = g.team_gold_diff_10(team)
        gd15 = g.team_gold_diff_15(team)
        if gd10 is not None:
            gd10_vals.append(gd10)
            if gd10 >= 1000.0:
                conv["ahead_10m_1k"][0] += won
                conv["ahead_10m_1k"][1] += 1
        if gd15 is not None:
            gd15_vals.append(gd15)
            if gd15 >= 1500.0:
                conv["ahead_15m_1500"][0] += won
                conv["ahead_15m_1500"][1] += 1
            elif gd15 <= -1500.0:
                conv["behind_15m_1500"][0] += won
                conv["behind_15m_1500"][1] += 1

        if g.first_blood_side == side:
            fb_wins += 1

        if g.first_dragon_side is not None:
            fd_trials += 1
            if g.first_dragon_side == side:
                fd_wins += 1
                st["fd"] += 1
                pb[2] += 1
                if g.first_dragon_time_s is not None:
                    fd_times.append(g.first_dragon_time_s)
                conv["first_dragon"][0] += won
                conv["first_dragon"][1] += 1

        my_vg = g.blue_voidgrubs if side == "blue" else g.red_voidgrubs
        if my_vg >= 3:
            vg3_wins += 1
            st["vg3"] += 1
            pb[3] += 1
            conv["voidgrubs_3plus"][0] += won
            conv["voidgrubs_3plus"][1] += 1
        if g.first_voidgrub_side == side and g.first_voidgrub_time_s is not None:
            vg_times.append(g.first_voidgrub_time_s)

        my_fd_t = g.first_dragon_time_s if g.first_dragon_side == side else None
        my_vg_t = g.first_voidgrub_time_s if g.first_voidgrub_side == side else None
        if my_fd_t is not None or my_vg_t is not None:
            vg_first_trials += 1
            if my_vg_t is not None and (my_fd_t is None or my_vg_t < my_fd_t):
                vg_first += 1

        if g.first_herald_side is not None:
            hr_trials += 1
            if g.first_herald_side == side:
                hr_wins += 1
                st["hr"] += 1
                if g.first_herald_time_s is not None:
                    hr_times.append(g.first_herald_time_s)

        if g.first_atakhan_side is not None:
            ak_trials += 1
            if g.first_atakhan_side == side:
                ak_wins += 1
                st["ak"] += 1
                if g.first_atakhan_time_s is not None:
                    ak_times.append(g.first_atakhan_time_s)

        if g.first_baron_side is not None:
            br_trials += 1
            if g.first_baron_side == side:
                br_wins += 1
                st["br"] += 1
                if g.first_baron_time_s is not None:
                    br_times.append(g.first_baron_time_s)
                conv["first_baron"][0] += won
                conv["first_baron"][1] += 1

        if g.first_tower_side is not None:
            ft_trials += 1
            if g.first_tower_side == side:
                ft_wins += 1
                st["ft"] += 1
                if g.first_tower_time_s is not None:
                    ft_times.append(g.first_tower_time_s)
                if g.first_tower_lane:
                    ft_lanes[g.first_tower_lane] += 1
                conv["first_tower"][0] += won
                conv["first_tower"][1] += 1

        my_pl = g.blue_plates if side == "blue" else g.red_plates
        op_pl = g.red_plates if side == "blue" else g.blue_plates
        for lane in ("top", "mid", "bot"):
            plates[lane] += my_pl.get(lane, 0)
            opp_plates[lane] += op_pl.get(lane, 0)

        for k in g.kills:
            if k.killer_side == side:
                ph = _phase_of(k.time_s)
                _add_kill_point(spatial_raw["all_all"], k.x, k.y)
                _add_kill_point(spatial_raw[f"all_{ph}"], k.x, k.y)
                _add_kill_point(spatial_raw[f"{side}_all"], k.x, k.y)
                _add_kill_point(spatial_raw[f"{side}_{ph}"], k.x, k.y)

    conv_out = {k: wilson_interval(v[0], v[1]).to_dict() for k, v in conv.items()}
    lg_ahead = baseline["conversion"]["ahead_15m_1500"]["rate"]
    lg_behind = baseline["conversion"]["behind_15m_1500"]["rate"]
    archetype = _classify_conversion_archetype(
        conv_out["ahead_15m_1500"]["rate"],
        lg_ahead,
        conv_out["behind_15m_1500"]["rate"],
        lg_behind,
    )

    pl_total = sum(plates.values()) or 1
    recent_patches = [
        {
            "patch": p,
            "games": vals[0],
            "win_rate": round(vals[1] / vals[0], 3),
            "first_dragon_rate": round(vals[2] / vals[0], 3),
            "voidgrubs_3plus_rate": round(vals[3] / vals[0], 3),
        }
        for p, vals in sorted(patch_buckets.items(), key=lambda kv: -kv[1][0])[:6]
    ]

    return {
        "team": team,
        "games": n,
        "wins": wins,
        "win_rate": wilson_interval(wins, n).to_dict(),
        "avg_duration_s": round(safe_mean(durations) or 0.0, 1),
        "economy": {
            "avg_gd10": round(safe_mean(gd10_vals) or 0.0, 1),
            "avg_gd15": round(safe_mean(gd15_vals) or 0.0, 1),
            "plates_per_game": round(sum(plates.values()) / n, 2),
            "plate_diff_per_game": round((sum(plates.values()) - sum(opp_plates.values())) / n, 2),
            "plate_lane_share": {
                lane: round(plates[lane] / pl_total, 4) for lane in ("top", "mid", "bot")
            },
            "first_tower_lanes": dict(ft_lanes),
        },
        "objectives": {
            "first_blood": wilson_interval(fb_wins, n).to_dict(),
            "first_dragon": wilson_interval(fd_wins, fd_trials).to_dict(),
            "voidgrubs_3plus": wilson_interval(vg3_wins, n).to_dict(),
            "first_herald": wilson_interval(hr_wins, hr_trials).to_dict(),
            "first_atakhan": wilson_interval(ak_wins, ak_trials).to_dict(),
            "first_baron": wilson_interval(br_wins, br_trials).to_dict(),
            "first_tower": wilson_interval(ft_wins, ft_trials).to_dict(),
            "voidgrubs_priority": wilson_interval(vg_first, vg_first_trials).to_dict(),
        },
        "median_timings_s": {
            "first_dragon": round(safe_median(fd_times) or 0.0, 1),
            "first_voidgrub": round(safe_median(vg_times) or 0.0, 1),
            "first_herald": round(safe_median(hr_times) or 0.0, 1),
            "first_tower": round(safe_median(ft_times) or 0.0, 1),
            "first_atakhan": round(safe_median(ak_times) or 0.0, 1),
            "first_baron": round(safe_median(br_times) or 0.0, 1),
        },
        "side_splits": {
            side: {
                "games": st["games"],
                "win_rate": wilson_interval(st["wins"], st["games"]).to_dict(),
                "first_dragon": wilson_interval(st["fd"], st["games"]).to_dict(),
                "voidgrubs_3plus": wilson_interval(st["vg3"], st["games"]).to_dict(),
                "first_herald": wilson_interval(st["hr"], st["games"]).to_dict(),
                "first_tower": wilson_interval(st["ft"], st["games"]).to_dict(),
                "first_baron": wilson_interval(st["br"], st["games"]).to_dict(),
            }
            for side, st in side_stats.items()
        },
        "conversion": conv_out,
        "conversion_archetype": archetype,
        "patches": recent_patches,
        "spatial": {k: _finalize_spatial(v) for k, v in spatial_raw.items()},
    }
