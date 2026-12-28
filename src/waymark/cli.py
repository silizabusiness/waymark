"""Command-line interface for Waymark LoL Macro Scouting Workbench."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from waymark.export import build_bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="waymark",
        description="Waymark: League of Legends Macro Scouting & Draft Intelligence",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build", help="Ingest GRID LoL corpus and build web JSON bundle")
    p_build.add_argument("--data-dir", default=None, help="Override GRID_LOL_DATA_DIR")
    p_build.add_argument(
        "--out",
        default="docs/data/waymark-bundle.json",
        help="Output JSON bundle path",
    )

    p_brief = sub.add_parser("brief", help="Print Cloud9 Kia vs Opponent Markdown brief")
    p_brief.add_argument("--opponent", required=True, help="Opponent team name (e.g. FlyQuest)")
    p_brief.add_argument("--bundle", default="docs/data/waymark-bundle.json")

    args = parser.parse_args(argv)

    if args.cmd == "build":
        bundle = build_bundle(data_dir=args.data_dir, output_path=args.out)
        m = bundle["meta"]
        v = bundle["validation"]
        print(
            f"Waymark bundle built: {m['series_count']} series, {m['games_count']} games, "
            f"{m['teams_count']} teams, {m['total_kills']} spatial kills -> {args.out}"
        )
        for task in v["brier_tasks"]:
            print(
                f"  [Walk-Forward] {task['task']}: model={task['model_brier']:.4f} "
                f"base={task['baseline_brier']:.4f} lift={task['brier_lift_pct']:+.2f}% "
                f"({task['verdict']}, n={task['samples']})"
            )
        dp = v["draft_prediction"]
        print(
            f"  [Walk-Forward] Priority Draft Recall@5: {dp['recall_at_5_model']*100:.1f}% vs "
            f"{dp['recall_at_5_baseline']*100:.1f}% ({dp['recall_at_5_lift_pp']:+.2f} pp) | "
            f"Recall@10: {dp['recall_at_10_model']*100:.1f}% vs "
            f"{dp['recall_at_10_baseline']*100:.1f}% ({dp['recall_at_10_lift_pp']:+.2f} pp) "
            f"({dp['verdict']}, n={dp['samples']})"
        )
        return 0

    if args.cmd == "brief":
        data = json.loads(Path(args.bundle).read_text(encoding="utf-8"))
        matchup = data["matchups"].get(args.opponent)
        if not matchup:
            avail = ", ".join(sorted(data["matchups"].keys()))
            print(f"Opponent '{args.opponent}' not found. Available: {avail}", file=sys.stderr)
            return 1
        print(matchup["markdown_brief"])
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
