"""Parallel GRID LoL JSONL.ZST ingestion engine.

Reads strictly from GRID_LOL_DATA_DIR (kept outside the git repository).
"""

from __future__ import annotations

import csv
import json
import os
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

import zstandard as zstd

from waymark.models import GameRecord, KillEvent

DEFAULT_GRID_LOL_DIR = (
    "/workspace/tareas-pago/cloud9-jetbrains/raw/stl-hackathon-2026-grid-starter/lol"
)

DRAKE_TOKENS = (
    "slayDragon",
    "slayCloudDrake",
    "slayInfernalDrake",
    "slayMountainDrake",
    "slayOceanDrake",
    "slayHextechDrake",
    "slayChemtechDrake",
    "slayElderDrake",
)


def _parse_iso(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _lane_from_turret_id(turret_id: str) -> str:
    low = turret_id.lower()
    if "top" in low:
        return "top"
    if "mid" in low:
        return "mid"
    if "bot" in low:
        return "bot"
    return "other"


def _lane_from_plate_type(ev_type: str) -> str | None:
    low = ev_type.lower()
    if "platetop" in low:
        return "top"
    if "platemid" in low:
        return "mid"
    if "platebot" in low:
        return "bot"
    return None


def _record_draft_action(
    ev: dict[str, Any], blue_list: list[str], red_list: list[str]
) -> None:
    side = ((ev.get("actor") or {}).get("state") or {}).get("side")
    cname = ((ev.get("target") or {}).get("state") or {}).get("name")
    if side == "blue" and cname:
        blue_list.append(str(cname))
    elif side == "red" and cname:
        red_list.append(str(cname))


def _extract_team_networth(game_state: dict[str, Any]) -> dict[str, float]:
    out: dict[str, float] = {}
    for tm in game_state.get("teams") or []:
        tid = str(tm.get("id") or "")
        nw = tm.get("netWorth")
        if tid and isinstance(nw, (int, float)):
            out[tid] = float(nw)
    return out


def parse_series_file(meta: dict[str, str], zst_path: str) -> list[GameRecord]:
    """Parse a single GRID LoL .jsonl.zst series stream into GameRecords."""
    path = Path(zst_path)
    if not path.exists():
        return []

    records: list[GameRecord] = []
    cur: dict[str, Any] | None = None
    draft_bans_blue: list[str] = []
    draft_bans_red: list[str] = []
    draft_picks_blue: list[str] = []
    draft_picks_red: list[str] = []

    def _reset_draft() -> None:
        draft_bans_blue.clear()
        draft_bans_red.clear()
        draft_picks_blue.clear()
        draft_picks_red.clear()

    def _elapsed_s(ev_ts: str | None, game_snap: dict[str, Any] | None) -> float:
        if game_snap:
            game_clk = game_snap.get("clock") or {}
            cs = game_clk.get("currentSeconds")
            if isinstance(cs, (int, float)) and cs > 0:
                return float(cs)
        if cur is not None and cur["clock_start_ts"] is not None:
            t = _parse_iso(ev_ts)
            if t is not None:
                return max(0.0, t - cur["clock_start_ts"])
        return 0.0

    with path.open("rb") as fh:
        dctx = zstd.ZstdDecompressor()
        with dctx.stream_reader(fh) as reader:
            buf = b""
            while True:
                chunk = reader.read(1 << 20)
                if not chunk:
                    break
                buf += chunk
                lines = buf.split(b"\n")
                buf = lines.pop()
                for raw_line in lines:
                    if not raw_line:
                        continue
                    try:
                        envelope = json.loads(raw_line)
                    except json.JSONDecodeError:
                        continue
                    occurred_at = envelope.get("occurredAt")
                    for ev in envelope.get("events") or []:
                        ev_type = ev.get("type", "")

                        if ev_type == "team-banned-character":
                            _record_draft_action(ev, draft_bans_blue, draft_bans_red)
                            continue

                        if ev_type == "team-picked-character":
                            _record_draft_action(ev, draft_picks_blue, draft_picks_red)
                            continue

                        if ev_type == "series-started-game":
                            tgt = (ev.get("target") or {}).get("state") or {}
                            teams = tgt.get("teams") or []
                            if len(teams) < 2:
                                continue
                            blue_tm = next((t for t in teams if t.get("side") == "blue"), teams[0])
                            red_tm = next((t for t in teams if t.get("side") == "red"), teams[1])
                            blue_id = str(blue_tm.get("id") or "")
                            red_id = str(red_tm.get("id") or "")
                            blue_name = str(blue_tm.get("name") or "Blue").strip()
                            red_name = str(red_tm.get("name") or "Red").strip()
                            patch = str((tgt.get("titleVersion") or {}).get("name") or "unknown")
                            b_players = [
                                str(p.get("name") or "").strip()
                                for p in (blue_tm.get("players") or [])
                            ]
                            r_players = [
                                str(p.get("name") or "").strip()
                                for p in (red_tm.get("players") or [])
                            ]
                            b_champs = [
                                str((p.get("character") or {}).get("name") or "").strip()
                                for p in (blue_tm.get("players") or [])
                                if (p.get("character") or {}).get("name")
                            ]
                            r_champs = [
                                str((p.get("character") or {}).get("name") or "").strip()
                                for p in (red_tm.get("players") or [])
                                if (p.get("character") or {}).get("name")
                            ]
                            cur = {
                                "game_id": str(tgt.get("id") or ""),
                                "game_number": int(tgt.get("sequenceNumber") or (len(records) + 1)),
                                "patch": patch,
                                "clock_start_ts": _parse_iso(occurred_at),
                                "blue_id": blue_id,
                                "red_id": red_id,
                                "blue_team": blue_name,
                                "red_team": red_name,
                                "blue_picks": b_champs or list(draft_picks_blue),
                                "red_picks": r_champs or list(draft_picks_red),
                                "blue_players": b_players,
                                "red_players": r_players,
                                "blue_bans": list(draft_bans_blue),
                                "red_bans": list(draft_bans_red),
                                "gold_diff_10": None,
                                "gold_diff_15": None,
                                "final_gold_diff": 0.0,
                                "winner_side": None,
                                "duration_s": 0.0,
                                "first_blood_side": None,
                                "first_blood_time_s": None,
                                "first_dragon_side": None,
                                "first_dragon_time_s": None,
                                "blue_dragons": 0,
                                "red_dragons": 0,
                                "first_voidgrub_side": None,
                                "first_voidgrub_time_s": None,
                                "blue_voidgrubs": 0,
                                "red_voidgrubs": 0,
                                "first_herald_side": None,
                                "first_herald_time_s": None,
                                "blue_heralds": 0,
                                "red_heralds": 0,
                                "first_atakhan_side": None,
                                "first_atakhan_time_s": None,
                                "blue_atakhan": 0,
                                "red_atakhan": 0,
                                "first_baron_side": None,
                                "first_baron_time_s": None,
                                "blue_barons": 0,
                                "red_barons": 0,
                                "first_tower_side": None,
                                "first_tower_time_s": None,
                                "first_tower_lane": None,
                                "blue_plates": {"top": 0, "mid": 0, "bot": 0},
                                "red_plates": {"top": 0, "mid": 0, "bot": 0},
                                "seen_plates": set(),
                                "kills": [],
                            }
                            _reset_draft()
                            continue

                        if cur is None:
                            continue

                        if ev_type == "game-started-gameClock" and cur["clock_start_ts"] is None:
                            cur["clock_start_ts"] = _parse_iso(occurred_at)
                            continue

                        ss = ev.get("seriesState") or {}
                        ss_games = ss.get("games") or []
                        ss_game = ss_games[-1] if ss_games else None
                        t_s = _elapsed_s(occurred_at, ss_game)

                        # Sample team gold diff at 10:00 (600s) and 15:00 (900s)
                        if ss_game is not None and (
                            (cur["gold_diff_10"] is None and t_s >= 600.0)
                            or (cur["gold_diff_15"] is None and t_s >= 900.0)
                        ):
                            nw_map = _extract_team_networth(ss_game)
                            if cur["blue_id"] in nw_map and cur["red_id"] in nw_map:
                                gd = nw_map[cur["blue_id"]] - nw_map[cur["red_id"]]
                                if cur["gold_diff_10"] is None and t_s >= 600.0:
                                    cur["gold_diff_10"] = gd
                                if cur["gold_diff_15"] is None and t_s >= 900.0:
                                    cur["gold_diff_15"] = gd

                        if ev_type == "player-killed-player":
                            a_state = (ev.get("actor") or {}).get("state") or {}
                            k_side = a_state.get("side")
                            pos = (a_state.get("game") or {}).get("position") or {}
                            px = pos.get("x")
                            py = pos.get("y")
                            if k_side in ("blue", "red"):
                                if cur["first_blood_side"] is None:
                                    cur["first_blood_side"] = k_side
                                    cur["first_blood_time_s"] = t_s
                                if isinstance(px, (int, float)) and isinstance(py, (int, float)):
                                    cur["kills"].append(
                                        KillEvent(
                                            time_s=t_s,
                                            killer_side=k_side,
                                            x=float(px),
                                            y=float(py),
                                        )
                                    )
                            continue

                        if ev_type.startswith("player-completed-slay"):
                            a_side = ((ev.get("actor") or {}).get("state") or {}).get("side")
                            if a_side not in ("blue", "red"):
                                continue
                            if any(tok in ev_type for tok in DRAKE_TOKENS):
                                if cur["first_dragon_side"] is None:
                                    cur["first_dragon_side"] = a_side
                                    cur["first_dragon_time_s"] = t_s
                                cur[f"{a_side}_dragons"] += 1
                            elif "VoidGrub" in ev_type:
                                if cur["first_voidgrub_side"] is None:
                                    cur["first_voidgrub_side"] = a_side
                                    cur["first_voidgrub_time_s"] = t_s
                                cur[f"{a_side}_voidgrubs"] += 1
                            elif "RiftHerald" in ev_type:
                                if cur["first_herald_side"] is None:
                                    cur["first_herald_side"] = a_side
                                    cur["first_herald_time_s"] = t_s
                                cur[f"{a_side}_heralds"] += 1
                            elif "Atakhan" in ev_type:
                                if cur["first_atakhan_side"] is None:
                                    cur["first_atakhan_side"] = a_side
                                    cur["first_atakhan_time_s"] = t_s
                                cur[f"{a_side}_atakhan"] += 1
                            elif "Baron" in ev_type:
                                if cur["first_baron_side"] is None:
                                    cur["first_baron_side"] = a_side
                                    cur["first_baron_time_s"] = t_s
                                cur[f"{a_side}_barons"] += 1
                            continue

                        if ev_type in ("player-destroyed-tower", "team-destroyed-tower"):
                            a_side = ((ev.get("actor") or {}).get("state") or {}).get("side")
                            tid = str((ev.get("target") or {}).get("id") or "")
                            if a_side in ("blue", "red") and cur["first_tower_side"] is None:
                                cur["first_tower_side"] = a_side
                                cur["first_tower_time_s"] = t_s
                                cur["first_tower_lane"] = _lane_from_turret_id(tid)
                            continue

                        if ev_type.startswith("player-completed-destroyTurretPlate"):
                            a_side = ((ev.get("actor") or {}).get("state") or {}).get("side")
                            lane = _lane_from_plate_type(ev_type)
                            key = (a_side, ev_type, round(t_s, 1))
                            if a_side in ("blue", "red") and lane and key not in cur["seen_plates"]:
                                cur["seen_plates"].add(key)
                                cur[f"{a_side}_plates"][lane] += 1
                            continue

                        if ev_type == "team-won-game":
                            a_side = ((ev.get("actor") or {}).get("state") or {}).get("side")
                            if a_side in ("blue", "red"):
                                cur["winner_side"] = a_side
                            continue

                        if ev_type == "series-ended-game":
                            tgt = (ev.get("target") or {}).get("state") or {}
                            clk = tgt.get("clock") or {}
                            dur = clk.get("currentSeconds")
                            if isinstance(dur, (int, float)) and dur > 0:
                                cur["duration_s"] = float(dur)
                            else:
                                cur["duration_s"] = t_s
                            nw_map = _extract_team_networth(tgt)
                            if cur["blue_id"] in nw_map and cur["red_id"] in nw_map:
                                cur["final_gold_diff"] = (
                                    nw_map[cur["blue_id"]] - nw_map[cur["red_id"]]
                                )
                            if cur["winner_side"] is None:
                                for tm in tgt.get("teams") or []:
                                    if tm.get("won") is True and tm.get("side") in ("blue", "red"):
                                        cur["winner_side"] = tm["side"]
                            if cur["winner_side"] in ("blue", "red") and cur["duration_s"] >= 300.0:
                                records.append(
                                    GameRecord(
                                        series_id=meta["series_id"],
                                        game_id=cur["game_id"],
                                        game_number=cur["game_number"],
                                        scheduled_start=meta["scheduled_start"],
                                        event=meta["event"],
                                        stage=meta["stage"],
                                        patch=cur["patch"],
                                        duration_s=cur["duration_s"],
                                        blue_team=cur["blue_team"],
                                        red_team=cur["red_team"],
                                        winner_side=cur["winner_side"],
                                        blue_picks=cur["blue_picks"],
                                        red_picks=cur["red_picks"],
                                        blue_players=cur["blue_players"],
                                        red_players=cur["red_players"],
                                        blue_bans=cur["blue_bans"],
                                        red_bans=cur["red_bans"],
                                        gold_diff_10=cur["gold_diff_10"],
                                        gold_diff_15=cur["gold_diff_15"],
                                        final_gold_diff=cur["final_gold_diff"],
                                        first_blood_side=cur["first_blood_side"],
                                        first_blood_time_s=cur["first_blood_time_s"],
                                        first_dragon_side=cur["first_dragon_side"],
                                        first_dragon_time_s=cur["first_dragon_time_s"],
                                        blue_dragons=cur["blue_dragons"],
                                        red_dragons=cur["red_dragons"],
                                        first_voidgrub_side=cur["first_voidgrub_side"],
                                        first_voidgrub_time_s=cur["first_voidgrub_time_s"],
                                        blue_voidgrubs=cur["blue_voidgrubs"],
                                        red_voidgrubs=cur["red_voidgrubs"],
                                        first_herald_side=cur["first_herald_side"],
                                        first_herald_time_s=cur["first_herald_time_s"],
                                        blue_heralds=cur["blue_heralds"],
                                        red_heralds=cur["red_heralds"],
                                        first_atakhan_side=cur["first_atakhan_side"],
                                        first_atakhan_time_s=cur["first_atakhan_time_s"],
                                        blue_atakhan=cur["blue_atakhan"],
                                        red_atakhan=cur["red_atakhan"],
                                        first_baron_side=cur["first_baron_side"],
                                        first_baron_time_s=cur["first_baron_time_s"],
                                        blue_barons=cur["blue_barons"],
                                        red_barons=cur["red_barons"],
                                        first_tower_side=cur["first_tower_side"],
                                        first_tower_time_s=cur["first_tower_time_s"],
                                        first_tower_lane=cur["first_tower_lane"],
                                        blue_plates=cur["blue_plates"],
                                        red_plates=cur["red_plates"],
                                        kills=cur["kills"],
                                    )
                                )
                            cur = None

    return records


def _worker(args: tuple[dict[str, str], str]) -> list[GameRecord]:
    return parse_series_file(args[0], args[1])


def load_corpus(
    data_dir: str | Path | None = None,
    max_series: int | None = None,
    workers: int | None = None,
) -> tuple[list[GameRecord], dict[str, Any]]:
    """Load and chronologically sort all GRID LoL games from GRID_LOL_DATA_DIR."""
    root = Path(data_dir or os.environ.get("GRID_LOL_DATA_DIR", DEFAULT_GRID_LOL_DIR))
    csv_path = root / "series.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing GRID LoL series.csv at {csv_path}")

    tasks: list[tuple[dict[str, str], str]] = []
    with csv_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            fname = Path(row["file"]).name
            zst_path = root / fname
            if zst_path.exists():
                tasks.append((row, str(zst_path)))
            if max_series is not None and len(tasks) >= max_series:
                break

    games: list[GameRecord] = []
    n_workers = workers or min(8, os.cpu_count() or 4)
    if n_workers <= 1 or len(tasks) <= 4:
        for t in tasks:
            games.extend(_worker(t))
    else:
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            for batch in pool.map(_worker, tasks, chunksize=8):
                games.extend(batch)

    games.sort(key=lambda g: (g.scheduled_start, g.series_id, g.game_number))

    teams = sorted({g.blue_team for g in games} | {g.red_team for g in games})
    patches = sorted({g.patch for g in games if g.patch != "unknown"})
    events = sorted({g.event for g in games if g.event})
    meta = {
        "series_count": len(tasks),
        "games_count": len(games),
        "teams_count": len(teams),
        "patches": patches,
        "events_count": len(events),
        "date_min": games[0].scheduled_start if games else "",
        "date_max": games[-1].scheduled_start if games else "",
        "total_kills": sum(len(g.kills) for g in games),
    }
    return games, meta
