from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from . import report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Summarize token usage from local Codex session archives."
    )
    parser.add_argument(
        "--codex-home",
        type=Path,
        default=Path.home() / ".codex",
        help="Path to the local Codex home directory. Default: ~/.codex",
    )
    parser.add_argument(
        "--month",
        help="Month to report in YYYY-MM format.",
    )
    parser.add_argument(
        "--start",
        help="Start date in YYYY-MM-DD format.",
    )
    parser.add_argument(
        "--end",
        help="End date in YYYY-MM-DD format, inclusive.",
    )
    parser.add_argument(
        "--group-by",
        choices=["day", "cwd", "none"],
        default="none",
        help="How to group the output after summarizing.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit JSON instead of plain text.",
    )
    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = build_parser()
    args = parser.parse_args(argv)
    has_month = bool(args.month)
    has_date_range = bool(args.start or args.end)
    if has_month and has_date_range:
        parser.error("Use either --month YYYY-MM or both --start and --end, not both.")
    if not has_month and has_date_range and not (args.start and args.end):
        parser.error("Provide both --start and --end together.")
    if not has_month and not (args.start and args.end):
        parser.error("Provide either --month YYYY-MM or both --start and --end.")
    if args.start and args.end:
        try:
            report.resolve_date_range(args.start, args.end)
        except ValueError as exc:
            parser.error(str(exc))
    return args


def run_report(argv: Sequence[str] | None = None) -> str:
    args = parse_args(argv)
    if args.month:
        start, end = report.resolve_month_range(args.month)
    else:
        start, end = report.resolve_date_range(args.start, args.end)
    files = list(report.iter_session_files(args.codex_home, start, end))
    summary = report.summarize(report.iter_usage_records(files), group_by=args.group_by)
    payload = {
        "source": "sessions",
        "codex_home": str(args.codex_home),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "group_by": args.group_by,
        **summary,
    }
    if args.json:
        return json.dumps(payload, indent=2, ensure_ascii=False)
    return report.render_text(payload, start=start, end=end, group_by=args.group_by)


def main(argv: Sequence[str] | None = None) -> int:
    print(run_report(argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
