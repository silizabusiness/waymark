"""Macro-to-Draft Bridge & Cloud9 Kia Matchup Brief Generator."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from waymark.models import ROLES, GameRecord
from waymark.stats import safe_mean, wilson_interval

CHAMPION_PRIMARY_ROLE: dict[str, str] = {
    # Top
    "Aatrox": "Top", "Ambessa": "Top", "Camille": "Top", "Cho'Gath": "Top",
    "Darius": "Top", "Fiora": "Top", "Gangplank": "Top", "Gnar": "Top",
    "Gragas": "Top", "Gwen": "Top", "Jax": "Top", "Jayce": "Top",
    "K'Sante": "Top", "Kennen": "Top", "Mordekaiser": "Top", "Ornn": "Top",
    "Poppy": "Top", "Renekton": "Top", "Rumble": "Top", "Sett": "Top",
    "Shen": "Top", "Sion": "Top", "Udyr": "Top", "Urgot": "Top",
    "Vladimir": "Top", "Yorick": "Top", "Aurora": "Mid",
    # Jungle
    "Amumu": "Jungle", "Bel'Veth": "Jungle", "Brand": "Jungle", "Diana": "Jungle",
    "Elise": "Jungle", "Graves": "Jungle", "Ivern": "Jungle", "Jarvan IV": "Jungle",
    "Karthus": "Jungle", "Kindred": "Jungle", "Lee Sin": "Jungle", "Lillia": "Jungle",
    "Maokai": "Jungle", "Nidalee": "Jungle", "Nocturne": "Jungle", "Pantheon": "Jungle",
    "Sejuani": "Jungle", "Skarner": "Jungle", "Vi": "Jungle", "Viego": "Jungle",
    "Volibear": "Jungle", "Wukong": "Jungle", "Xin Zhao": "Jungle", "Zac": "Jungle",
    "Zyra": "Jungle", "Naafiri": "Jungle", "Zed": "Jungle",
    # Mid
    "Ahri": "Mid", "Akali": "Mid", "Anivia": "Mid", "Annie": "Mid",
    "Aurelion Sol": "Mid", "Azir": "Mid", "Cassiopeia": "Mid", "Corki": "Mid",
    "Galio": "Mid", "Hwei": "Mid", "Kassadin": "Mid", "LeBlanc": "Mid",
    "Lissandra": "Mid", "Mel": "Mid", "Neeko": "Mid", "Orianna": "Mid",
    "Ryze": "Mid", "Smolder": "Mid", "Sylas": "Mid", "Syndra": "Mid",
    "Taliyah": "Mid", "Tristana": "Mid", "Twisted Fate": "Mid", "Viktor": "Mid",
    "Xerath": "Mid", "Yasuo": "Mid", "Yone": "Mid", "Zoe": "Mid",
    # Bot
    "Aphelios": "Bot", "Ashe": "Bot", "Caitlyn": "Bot", "Draven": "Bot",
    "Ezreal": "Bot", "Jhin": "Bot", "Jinx": "Bot", "Kai'Sa": "Bot",
    "Kalista": "Bot", "Kog'Maw": "Bot", "Lucian": "Bot", "Miss Fortune": "Bot",
    "Nilah": "Bot", "Samira": "Bot", "Senna": "Bot", "Sivir": "Bot",
    "Varus": "Bot", "Vayne": "Bot", "Xayah": "Bot", "Yunara": "Bot",
    "Zeri": "Bot", "Ziggs": "Bot",
    # Support
    "Alistar": "Support", "Bard": "Support", "Blitzcrank": "Support", "Braum": "Support",
    "Janna": "Support", "Karma": "Support", "Leona": "Support", "Lulu": "Support",
    "Milio": "Support", "Nami": "Support", "Nautilus": "Support", "Pyke": "Support",
    "Rakan": "Support", "Rell": "Support", "Renata Glasc": "Support", "Seraphine": "Support",
    "Soraka": "Support", "Tahm Kench": "Support", "Thresh": "Support", "Yuumi": "Support",
}


def _macro_identity_label(macro_profile: dict[str, Any]) -> str:
    obj = macro_profile["objectives"]
    econ = macro_profile["economy"]
    vg_r = obj["voidgrubs_3plus"]["rate"]
    fd_r = obj["first_dragon"]["rate"]
    ft_r = obj["first_tower"]["rate"]
    gd15 = econ["avg_gd15"]
    if vg_r >= 0.56 and vg_r >= fd_r + 0.04:
        return "Top-Side Voidgrubs Tempo"
    if fd_r >= 0.56 and fd_r >= vg_r + 0.04:
        return "Bot-Side Dragon Stacking"
    if gd15 >= 650.0 and ft_r >= 0.55:
        return "Early Lane & Plate Snowball"
    if obj["first_baron"]["rate"] >= 0.56 and gd15 < 450.0:
        return "Mid-to-Late Baron Teamfight"
    return "Balanced Dual-Objective"


def compute_draft_bridge(
    team: str,
    games: list[GameRecord],
    macro_profile: dict[str, Any],
) -> dict[str, Any]:
    """Link a team's verified macro tendencies to concrete picks, duos, and bans."""
    t_games = [g for g in games if g.side_for_team(team) is not None]
    n = len(t_games)
    if n == 0:
        return {"team": team, "macro_identity": "Insufficient Data", "champions": []}

    champ_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "picks": 0,
            "wins": 0,
            "blue_picks": 0,
            "red_picks": 0,
            "fd": 0,
            "vg3": 0,
            "ft": 0,
            "gd15": [],
            "roles": Counter(),
        }
    )
    bans_against = Counter()
    bans_by = Counter()
    jg_mid_duos: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    bot_sup_duos: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    side_priorities: dict[str, Counter[str]] = {"blue": Counter(), "red": Counter()}

    for g in t_games:
        side = g.side_for_team(team)
        assert side is not None
        won = 1 if g.winner_side == side else 0
        picks = g.blue_picks if side == "blue" else g.red_picks
        my_bans = g.blue_bans if side == "blue" else g.red_bans
        opp_bans = g.red_bans if side == "blue" else g.blue_bans
        fd = 1 if g.first_dragon_side == side else 0
        vg3 = 1 if (g.blue_voidgrubs if side == "blue" else g.red_voidgrubs) >= 3 else 0
        ft = 1 if g.first_tower_side == side else 0
        gd15 = g.team_gold_diff_15(team)

        for b in opp_bans:
            bans_against[b] += 1
        for b in my_bans:
            bans_by[b] += 1

        for idx, champ in enumerate(picks):
            role = CHAMPION_PRIMARY_ROLE.get(champ, ROLES[idx] if idx < len(ROLES) else "Flex")
            st = champ_stats[champ]
            st["picks"] += 1
            st["wins"] += won
            if side == "blue":
                st["blue_picks"] += 1
            else:
                st["red_picks"] += 1
            st["fd"] += fd
            st["vg3"] += vg3
            st["ft"] += ft
            if gd15 is not None:
                st["gd15"].append(gd15)
            st["roles"][role] += 1
            side_priorities[side][champ] += 1

        if len(picks) >= 5:
            jm = (picks[1], picks[2])
            jg_mid_duos[jm][0] += 1
            jg_mid_duos[jm][1] += won
            jg_mid_duos[jm][2] += vg3
            jg_mid_duos[jm][3] += fd

            bs = (picks[3], picks[4])
            bot_sup_duos[bs][0] += 1
            bot_sup_duos[bs][1] += won
            bot_sup_duos[bs][2] += vg3
            bot_sup_duos[bs][3] += fd

    champions_out = []
    for champ, st in sorted(champ_stats.items(), key=lambda kv: (-kv[1]["picks"], -kv[1]["wins"]))[
        :18
    ]:
        p = st["picks"]
        primary_role = st["roles"].most_common(1)[0][0] if st["roles"] else "Flex"
        fd_rate = st["fd"] / p
        vg_rate = st["vg3"] / p
        avg_gd15 = safe_mean(st["gd15"]) or 0.0
        if vg_rate >= 0.6 and vg_rate >= fd_rate + 0.08:
            macro_link = "Voidgrubs / Top-River Engine"
        elif fd_rate >= 0.6 and fd_rate >= vg_rate + 0.08:
            macro_link = "Dragon / Bot-River Anchor"
        elif avg_gd15 >= 750.0:
            macro_link = "Early Lane Snowball"
        else:
            macro_link = "Balanced Macro Core"

        champions_out.append(
            {
                "champion": champ,
                "role": primary_role,
                "picks": p,
                "pick_rate": round(p / n, 4),
                "win_rate": wilson_interval(st["wins"], p).to_dict(),
                "blue_picks": st["blue_picks"],
                "red_picks": st["red_picks"],
                "first_dragon_rate": round(fd_rate, 3),
                "voidgrubs_3plus_rate": round(vg_rate, 3),
                "first_tower_rate": round(st["ft"] / p, 3),
                "avg_gd15": round(avg_gd15, 1),
                "macro_link": macro_link,
            }
        )

    def _format_duos(dmap: dict[tuple[str, str], list[int]], label: str) -> list[dict[str, Any]]:
        out = []
        for (c1, c2), vals in sorted(dmap.items(), key=lambda kv: (-kv[1][0], -kv[1][1]))[:6]:
            if vals[0] < 2:
                continue
            out.append(
                {
                    "pair": f"{c1} + {c2}",
                    "lane_pair": label,
                    "games": vals[0],
                    "win_rate": round(vals[1] / vals[0], 3),
                    "voidgrubs_3plus_rate": round(vals[2] / vals[0], 3),
                    "first_dragon_rate": round(vals[3] / vals[0], 3),
                }
            )
        return out

    target_bans = []
    for c in champions_out:
        if c["picks"] >= 3:
            leverage = c["pick_rate"] * (0.55 + 0.45 * c["win_rate"]["rate"])
            target_bans.append(
                {
                    "champion": c["champion"],
                    "role": c["role"],
                    "picks": c["picks"],
                    "win_rate": c["win_rate"]["rate"],
                    "macro_link": c["macro_link"],
                    "priority_score": round(leverage * 100.0, 1),
                }
            )
    target_bans.sort(key=lambda x: -x["priority_score"])

    return {
        "team": team,
        "games": n,
        "macro_identity": _macro_identity_label(macro_profile),
        "champions": champions_out,
        "top_bans_against": [
            {"champion": c, "count": cnt, "rate": round(cnt / n, 3)}
            for c, cnt in bans_against.most_common(8)
        ],
        "top_bans_by": [
            {"champion": c, "count": cnt, "rate": round(cnt / n, 3)}
            for c, cnt in bans_by.most_common(8)
        ],
        "side_priority_picks": {
            "blue": [
                {"champion": c, "picks": cnt} for c, cnt in side_priorities["blue"].most_common(6)
            ],
            "red": [
                {"champion": c, "picks": cnt} for c, cnt in side_priorities["red"].most_common(6)
            ],
        },
        "synergy_duos": _format_duos(jg_mid_duos, "Jungle + Mid")
        + _format_duos(bot_sup_duos, "Bot + Support"),
        "recommended_target_bans": target_bans[:5],
    }


def build_matchup_brief(
    c9_team: str,
    opponent: str,
    games: list[GameRecord],
    c9_macro: dict[str, Any],
    opp_macro: dict[str, Any],
    c9_draft: dict[str, Any],
    opp_draft: dict[str, Any],
    baseline: dict[str, Any],
) -> dict[str, Any]:
    """Generate an executive Cloud9 Kia vs Opponent coaching brief (JSON + Markdown)."""
    h2h_games = [
        g
        for g in games
        if {g.blue_team, g.red_team} == {c9_team, opponent}
    ]
    c9_h2h_wins = sum(1 for g in h2h_games if g.team_won(c9_team))
    c9_h2h_blue = sum(1 for g in h2h_games if g.blue_team == c9_team)
    c9_h2h_blue_wins = sum(
        1 for g in h2h_games if g.blue_team == c9_team and g.winner_side == "blue"
    )
    h2h_series = len({g.series_id for g in h2h_games})

    c9_obj = c9_macro["objectives"]
    op_obj = opp_macro["objectives"]
    c9_ec = c9_macro["economy"]
    op_ec = opp_macro["economy"]

    deltas = {
        "win_rate_pp": round(
            (c9_macro["win_rate"]["rate"] - opp_macro["win_rate"]["rate"]) * 100.0, 1
        ),
        "gd10": round(c9_ec["avg_gd10"] - op_ec["avg_gd10"], 1),
        "gd15": round(c9_ec["avg_gd15"] - op_ec["avg_gd15"], 1),
        "first_dragon_pp": round(
            (c9_obj["first_dragon"]["rate"] - op_obj["first_dragon"]["rate"]) * 100.0, 1
        ),
        "voidgrubs_3plus_pp": round(
            (c9_obj["voidgrubs_3plus"]["rate"] - op_obj["voidgrubs_3plus"]["rate"]) * 100.0, 1
        ),
        "first_tower_pp": round(
            (c9_obj["first_tower"]["rate"] - op_obj["first_tower"]["rate"]) * 100.0, 1
        ),
        "ahead_15m_conversion_pp": round(
            (
                c9_macro["conversion"]["ahead_15m_1500"]["rate"]
                - opp_macro["conversion"]["ahead_15m_1500"]["rate"]
            )
            * 100.0,
            1,
        ),
    }

    levers: list[dict[str, str]] = []
    if op_obj["voidgrubs_3plus"]["rate"] >= 0.55:
        levers.append(
            {
                "title": "Contest 06:00 Top-River Voidgrubs Spawn",
                "detail": (
                    f"{opponent} secures 3+ Voidgrubs in "
                    f"{op_obj['voidgrubs_3plus']['rate']*100:.1f}% of games "
                    f"(median first grub {opp_macro['median_timings_s']['first_voidgrub']:.0f}s). "
                    "Draft push priority in Top/Mid or trade cleanly for Bot plates + First Drake."
                ),
            }
        )
    elif deltas["voidgrubs_3plus_pp"] >= 0:
        levers.append(
            {
                "title": "Accelerate Cloud9 Top-Side Voidgrubs Tempo",
                "detail": (
                    f"Cloud9 Kia holds a {deltas['voidgrubs_3plus_pp']:+.1f} pp edge on 3+ "
                    f"Voidgrubs ({c9_obj['voidgrubs_3plus']['rate']*100:.1f}% vs "
                    f"{op_obj['voidgrubs_3plus']['rate']*100:.1f}%). Force 2v2 skirmishes "
                    "around Top River before 08:00."
                ),
            }
        )
    else:
        levers.append(
            {
                "title": "Neutralize Rival Voidgrubs Edge or Trade Cross-Map",
                "detail": (
                    f"{opponent} leads 3+ Voidgrubs control "
                    f"({op_obj['voidgrubs_3plus']['rate']*100:.1f}% vs Cloud9 Kia "
                    f"{c9_obj['voidgrubs_3plus']['rate']*100:.1f}%, "
                    f"{deltas['voidgrubs_3plus_pp']:+.1f} pp). Either draft Top/Mid push "
                    "priority for 06:00 spawn or trade cleanly for Bot plates + First Drake."
                ),
            }
        )

    if op_obj["first_dragon"]["rate"] >= 0.54:
        levers.append(
            {
                "title": "Break Rival Bot-River First Dragon Setup",
                "detail": (
                    f"{opponent} claims First Dragon in "
                    f"{op_obj['first_dragon']['rate']*100:.1f}% of games "
                    f"(median {opp_macro['median_timings_s']['first_dragon']:.0f}s). "
                    "Establish Bot River vision 45s prior or punish cross-map on Top turret plates."
                ),
            }
        )
    else:
        levers.append(
            {
                "title": "Stack Early Dragons on Bot Priority",
                "detail": (
                    f"Cloud9 Kia leads First Dragon control ({deltas['first_dragon_pp']:+.1f} pp). "
                    "Convert Bot lane wave priority into early Soul Point pressure."
                ),
            }
        )

    op_conv = opp_macro["conversion"]["ahead_15m_1500"]["rate"]
    lg_conv = baseline["conversion"]["ahead_15m_1500"]["rate"]
    levers.append(
        {
            "title": f"15-Minute Economy & Conversion ({opp_macro['conversion_archetype']})",
            "detail": (
                f"GD@15 edge: Cloud9 Kia {c9_ec['avg_gd15']:+.0f}g vs {opponent} "
                f"{op_ec['avg_gd15']:+.0f}g. When ahead +1.5k at 15m, {opponent} closes out "
                f"{op_conv*100:.1f}% of games (league baseline {lg_conv*100:.1f}%)."
            ),
        }
    )

    bans_list = [b["champion"] for b in opp_draft.get("recommended_target_bans", [])[:3]]
    c9_comfort = [c["champion"] for c in c9_draft.get("champions", [])[:4]]

    md_lines = [
        f"# Waymark Matchup Brief: {c9_team} vs {opponent}",
        "",
        f"- **Rival Macro Identity:** {opp_draft['macro_identity']} "
        f"({opp_macro['conversion_archetype']})",
        f"- **Corpus Sample:** {c9_team} ({c9_macro['games']} games) vs "
        f"{opponent} ({opp_macro['games']} games) | "
        f"Head-to-Head: {c9_h2h_wins}-{len(h2h_games) - c9_h2h_wins} "
        f"across {h2h_series} series",
        "",
        "## Key Macro Deltas (Cloud9 Kia vs Rival)",
        f"- Win Rate: {c9_macro['win_rate']['rate']*100:.1f}% vs "
        f"{opp_macro['win_rate']['rate']*100:.1f}% ({deltas['win_rate_pp']:+.1f} pp)",
        f"- Avg GD@10 / GD@15: {c9_ec['avg_gd10']:+.0f}g / {c9_ec['avg_gd15']:+.0f}g vs "
        f"{op_ec['avg_gd10']:+.0f}g / {op_ec['avg_gd15']:+.0f}g",
        f"- First Dragon: {c9_obj['first_dragon']['rate']*100:.1f}% vs "
        f"{op_obj['first_dragon']['rate']*100:.1f}% ({deltas['first_dragon_pp']:+.1f} pp)",
        f"- Voidgrubs 3+: {c9_obj['voidgrubs_3plus']['rate']*100:.1f}% vs "
        f"{op_obj['voidgrubs_3plus']['rate']*100:.1f}% ({deltas['voidgrubs_3plus_pp']:+.1f} pp)",
        f"- First Tower: {c9_obj['first_tower']['rate']*100:.1f}% vs "
        f"{op_obj['first_tower']['rate']*100:.1f}% ({deltas['first_tower_pp']:+.1f} pp)",
        "",
        "## Macro-to-Draft Recommendations",
        f"- **Priority Target Bans vs {opponent}:** {', '.join(bans_list) or 'N/A'}",
        f"- **Cloud9 Kia Core Comfort Picks:** {', '.join(c9_comfort) or 'N/A'}",
        "",
        "## Coaching Action Levers",
    ]
    for lv in levers:
        md_lines.append(f"- **{lv['title']}:** {lv['detail']}")

    return {
        "c9_team": c9_team,
        "opponent": opponent,
        "h2h": {
            "series": h2h_series,
            "games": len(h2h_games),
            "c9_wins": c9_h2h_wins,
            "opp_wins": len(h2h_games) - c9_h2h_wins,
            "c9_blue_games": c9_h2h_blue,
            "c9_blue_wins": c9_h2h_blue_wins,
        },
        "deltas": deltas,
        "levers": levers,
        "priority_target_bans": opp_draft.get("recommended_target_bans", [])[:5],
        "c9_counter_comfort": c9_draft.get("champions", [])[:5],
        "markdown_brief": "\n".join(md_lines),
    }
