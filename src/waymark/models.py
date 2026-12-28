"""Typed domain models for Waymark LoL macro scouting and draft intelligence."""

from __future__ import annotations

from dataclasses import dataclass, field

ROLES: tuple[str, ...] = ("Top", "Jungle", "Mid", "Bot", "Support")


@dataclass(slots=True)
class KillEvent:
    """Spatial kill coordinate on Summoner's Rift."""

    time_s: float
    killer_side: str
    x: float
    y: float


@dataclass(slots=True)
class GameRecord:
    """Normalized per-game telemetry extracted from a GRID LoL series stream."""

    series_id: str
    game_id: str
    game_number: int
    scheduled_start: str
    event: str
    stage: str
    patch: str
    duration_s: float
    blue_team: str
    red_team: str
    winner_side: str  # "blue" or "red"
    blue_picks: list[str] = field(default_factory=list)
    red_picks: list[str] = field(default_factory=list)
    blue_players: list[str] = field(default_factory=list)
    red_players: list[str] = field(default_factory=list)
    blue_bans: list[str] = field(default_factory=list)
    red_bans: list[str] = field(default_factory=list)
    gold_diff_10: float | None = None  # blue - red at ~10:00
    gold_diff_15: float | None = None  # blue - red at ~15:00
    final_gold_diff: float = 0.0
    first_blood_side: str | None = None
    first_blood_time_s: float | None = None
    first_dragon_side: str | None = None
    first_dragon_time_s: float | None = None
    blue_dragons: int = 0
    red_dragons: int = 0
    first_voidgrub_side: str | None = None
    first_voidgrub_time_s: float | None = None
    blue_voidgrubs: int = 0
    red_voidgrubs: int = 0
    first_herald_side: str | None = None
    first_herald_time_s: float | None = None
    blue_heralds: int = 0
    red_heralds: int = 0
    first_atakhan_side: str | None = None
    first_atakhan_time_s: float | None = None
    blue_atakhan: int = 0
    red_atakhan: int = 0
    first_baron_side: str | None = None
    first_baron_time_s: float | None = None
    blue_barons: int = 0
    red_barons: int = 0
    first_tower_side: str | None = None
    first_tower_time_s: float | None = None
    first_tower_lane: str | None = None
    blue_plates: dict[str, int] = field(
        default_factory=lambda: {"top": 0, "mid": 0, "bot": 0}
    )
    red_plates: dict[str, int] = field(
        default_factory=lambda: {"top": 0, "mid": 0, "bot": 0}
    )
    kills: list[KillEvent] = field(default_factory=list)

    def side_for_team(self, team: str) -> str | None:
        if self.blue_team == team:
            return "blue"
        if self.red_team == team:
            return "red"
        return None

    def opponent_of(self, team: str) -> str | None:
        if self.blue_team == team:
            return self.red_team
        if self.red_team == team:
            return self.blue_team
        return None

    def team_won(self, team: str) -> bool:
        side = self.side_for_team(team)
        return side is not None and side == self.winner_side

    def team_gold_diff_10(self, team: str) -> float | None:
        if self.gold_diff_10 is None:
            return None
        side = self.side_for_team(team)
        if side == "blue":
            return self.gold_diff_10
        if side == "red":
            return -self.gold_diff_10
        return None

    def team_gold_diff_15(self, team: str) -> float | None:
        if self.gold_diff_15 is None:
            return None
        side = self.side_for_team(team)
        if side == "blue":
            return self.gold_diff_15
        if side == "red":
            return -self.gold_diff_15
        return None


@dataclass(slots=True)
class RateEstimate:
    """Proportion estimate with Wilson 95% confidence interval and sample badge."""

    successes: int
    trials: int
    rate: float
    ci_low: float
    ci_high: float
    badge: str  # "HIGH", "MEDIUM", "LOW"

    def to_dict(self) -> dict[str, object]:
        return {
            "successes": self.successes,
            "trials": self.trials,
            "rate": round(self.rate, 4),
            "ci_low": round(self.ci_low, 4),
            "ci_high": round(self.ci_high, 4),
            "badge": self.badge,
        }
