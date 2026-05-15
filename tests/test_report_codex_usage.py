from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(SRC))

from codex_local_token_usage import cli, report


class ReportCodexUsageTests(unittest.TestCase):
    def test_json_output_keeps_zero_totals_for_empty_ranges(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            codex_home = Path(tmpdir) / ".codex"
            codex_home.mkdir(parents=True)

            payload = cli.run_report(
                [
                    "--codex-home",
                    str(codex_home),
                    "--month",
                    "2026-03",
                    "--json",
                ]
            )
            data = json.loads(payload)

            self.assertEqual(
                data["totals"],
                {
                    "input_tokens": 0,
                    "cached_input_tokens": 0,
                    "output_tokens": 0,
                    "reasoning_output_tokens": 0,
                    "total_tokens": 0,
                    "uncached_tokens": 0,
                },
            )

    def test_uses_archive_day_for_grouping_and_uncached_formula(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            codex_home = Path(tmpdir) / ".codex"
            session_dir = codex_home / "sessions" / "2026" / "03" / "31"
            session_dir.mkdir(parents=True)
            session_file = session_dir / "rollout.jsonl"
            entries = [
                {
                    "timestamp": "2026-03-31T15:59:59Z",
                    "type": "turn_context",
                    "payload": {"cwd": "D:\\github\\demo"},
                },
                {
                    "timestamp": "2026-04-01T00:00:01Z",
                    "type": "event_msg",
                    "payload": {
                        "type": "token_count",
                        "info": {
                            "last_token_usage": {
                                "input_tokens": 100,
                                "cached_input_tokens": 40,
                                "output_tokens": 10,
                                "reasoning_output_tokens": 5,
                                "total_tokens": 110,
                            }
                        },
                    },
                },
            ]
            session_file.write_text(
                "\n".join(json.dumps(item) for item in entries) + "\n",
                encoding="utf-8",
            )

            files = list(report.iter_session_files(codex_home, report.date(2026, 3, 31), report.date(2026, 3, 31)))
            summary = report.summarize(
                report.iter_usage_records(files),
                group_by="day",
            )

            self.assertIn("2026-03-31", summary["groups"])
            self.assertNotIn("2026-04-01", summary["groups"])
            self.assertEqual(summary["groups"]["2026-03-31"]["uncached_tokens"], 75)

    def test_cli_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            codex_home = Path(tmpdir) / ".codex"
            session_dir = codex_home / "sessions" / "2026" / "03" / "31"
            session_dir.mkdir(parents=True)
            session_file = session_dir / "rollout.jsonl"
            entries = [
                {
                    "timestamp": "2026-03-31T15:59:59Z",
                    "type": "turn_context",
                    "payload": {"cwd": "D:\\github\\demo"},
                },
                {
                    "timestamp": "2026-03-31T16:00:01Z",
                    "type": "event_msg",
                    "payload": {
                        "type": "token_count",
                        "info": {
                            "last_token_usage": {
                                "input_tokens": 50,
                                "cached_input_tokens": 10,
                                "output_tokens": 5,
                                "reasoning_output_tokens": 2,
                                "total_tokens": 55,
                            }
                        },
                    },
                },
            ]
            session_file.write_text(
                "\n".join(json.dumps(item) for item in entries) + "\n",
                encoding="utf-8",
            )

            payload = cli.run_report(
                [
                    "--codex-home",
                    str(codex_home),
                    "--month",
                    "2026-03",
                    "--group-by",
                    "day",
                    "--json",
                ]
            )
            data = json.loads(payload)
            self.assertEqual(data["totals"]["total_tokens"], 55)
            self.assertEqual(data["totals"]["uncached_tokens"], 47)
            self.assertIn("2026-03-31", data["groups"])

    def test_cli_text_output_formats_counts_with_thousands_separators(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            codex_home = Path(tmpdir) / ".codex"
            session_dir = codex_home / "sessions" / "2026" / "04" / "01"
            session_dir.mkdir(parents=True)
            session_file = session_dir / "rollout.jsonl"
            entries = [
                {
                    "timestamp": "2026-04-01T09:00:00Z",
                    "type": "event_msg",
                    "payload": {
                        "type": "token_count",
                        "info": {
                            "last_token_usage": {
                                "input_tokens": 1234567,
                                "cached_input_tokens": 234567,
                                "output_tokens": 3456,
                                "reasoning_output_tokens": 789,
                                "total_tokens": 1248023,
                            }
                        },
                    },
                },
            ]
            session_file.write_text(
                "\n".join(json.dumps(item) for item in entries) + "\n",
                encoding="utf-8",
            )

            output = cli.run_report(
                [
                    "--codex-home",
                    str(codex_home),
                    "--start",
                    "2026-04-01",
                    "--end",
                    "2026-04-01",
                    "--group-by",
                    "day",
                ]
            )

            self.assertIn(
                "统计区间: 2026-04-01 to 2026-04-01",
                output,
            )
            self.assertIn("record_count（使用记录条数）: 1", output)
            self.assertIn("active_days（有使用记录的天数）: 1", output)
            self.assertIn("total_tokens（总 token 数）: 1,248,023", output)
            self.assertIn("cached_input_tokens（缓存命中的输入 token）: 234,567", output)
            self.assertIn("uncached_tokens（未缓存 token，代表新增处理量）: 1,004,245", output)
            self.assertIn(
                "2026-04-01: total（总 token）=1,248,023, "
                "cached（缓存输入）=234,567, uncached（未缓存 token）=1,004,245",
                output,
            )

    def test_text_output_includes_readable_token_mix(self) -> None:
        output = report.render_text(
            {
                "record_count": 10,
                "active_days": 2,
                "totals": {
                    "total_tokens": 1000,
                    "cached_input_tokens": 750,
                    "uncached_tokens": 250,
                },
                "groups": {},
            },
            start=report.date(2026, 4, 1),
            end=report.date(2026, 4, 2),
            group_by="none",
        )

        self.assertIn("token_mix（token 构成）:", output)
        self.assertIn(
            "缓存输入占总量比例: 75.0% [###############.....]",
            output,
        )
        self.assertIn(
            "未缓存占总量比例: 25.0% [#####...............]",
            output,
        )
        self.assertIn(
            "缓存输入与未缓存比例: 3.0:1",
            output,
        )
        self.assertIn(
            "通俗理解: 缓存输入与未缓存比例约为 3.0:1，"
            "也就是每 10 个总 token 里，大约 7.5 个是缓存命中的输入，"
            "约 2.5 个是真正需要重新处理的新增工作量。",
            output,
        )
        self.assertIn(
            "未缓存占比评价: 正常 - 未缓存占比处于常见区间；",
            output,
        )
        self.assertIn(
            "缓存复用比例评价: 正常 - 缓存复用处于常见区间；",
            output,
        )

    def test_text_output_evaluates_token_mix_ranges(self) -> None:
        ideal_output = report.render_text(
            {
                "record_count": 10,
                "active_days": 2,
                "totals": {
                    "total_tokens": 1000,
                    "cached_input_tokens": 850,
                    "uncached_tokens": 100,
                },
                "groups": {},
            },
            start=report.date(2026, 4, 1),
            end=report.date(2026, 4, 2),
            group_by="none",
        )

        self.assertIn(
            "未缓存占比评价: 较理想 - 鼓励：未缓存占比较低",
            ideal_output,
        )
        self.assertIn(
            "缓存复用比例评价: 较理想 - 鼓励：缓存命中相对充足",
            ideal_output,
        )

        high_output = report.render_text(
            {
                "record_count": 10,
                "active_days": 2,
                "totals": {
                    "total_tokens": 1000,
                    "cached_input_tokens": 100,
                    "uncached_tokens": 500,
                },
                "groups": {},
            },
            start=report.date(2026, 4, 1),
            end=report.date(2026, 4, 2),
            group_by="none",
        )

        self.assertIn(
            "未缓存占比评价: 偏高 - 警示：未缓存占比偏高",
            high_output,
        )
        self.assertIn(
            "缓存复用比例评价: 偏高 - 警示：缓存相对未缓存不足",
            high_output,
        )

    def test_summarize_keeps_top_usage_records_for_hotspot_diagnosis(self) -> None:
        summary = report.summarize(
            [
                report.UsageRecord(
                    day="2026-04-01",
                    cwd="D:\\demo",
                    input_tokens=100,
                    cached_input_tokens=80,
                    output_tokens=5,
                    reasoning_output_tokens=5,
                    total_tokens=110,
                    timestamp="2026-04-01T09:00:00Z",
                    source="D:\\logs\\small.jsonl",
                    line_number=10,
                    step_label="工具调用: shell_command",
                ),
                report.UsageRecord(
                    day="2026-04-01",
                    cwd="D:\\demo",
                    input_tokens=1000,
                    cached_input_tokens=100,
                    output_tokens=50,
                    reasoning_output_tokens=50,
                    total_tokens=1100,
                    timestamp="2026-04-01T10:00:00Z",
                    source="D:\\logs\\large.jsonl",
                    line_number=20,
                    step_label="工具结果处理",
                ),
            ],
            group_by="none",
        )

        self.assertEqual(summary["top_usage_records"][0]["step_label"], "工具结果处理")
        self.assertEqual(summary["top_usage_records"][0]["uncached_tokens"], 1000)
        self.assertEqual(summary["top_usage_records"][0]["source"], "D:\\logs\\large.jsonl")
        self.assertEqual(summary["top_usage_records"][0]["line_number"], 20)

    def test_text_output_shows_hotspots_when_token_mix_is_high(self) -> None:
        output = report.render_text(
            {
                "record_count": 2,
                "active_days": 1,
                "totals": {
                    "total_tokens": 1000,
                    "cached_input_tokens": 100,
                    "uncached_tokens": 500,
                },
                "groups": {},
                "top_usage_records": [
                    {
                        "day": "2026-04-01",
                        "step_label": "工具结果处理",
                        "total_tokens": 900,
                        "cached_input_tokens": 100,
                        "uncached_tokens": 500,
                        "source": "D:\\logs\\rollout.jsonl",
                        "line_number": 42,
                    },
                ],
            },
            start=report.date(2026, 4, 1),
            end=report.date(2026, 4, 1),
            group_by="none",
        )

        self.assertIn(
            "token_hotspots（高消耗步骤定位，按未缓存 token 排序）:",
            output,
        )
        self.assertIn(
            "step（推断步骤）=工具结果处理",
            output,
        )
        self.assertIn(
            "uncached（未缓存 token）=500",
            output,
        )
        self.assertIn(
            "source（日志位置）=rollout.jsonl:42",
            output,
        )

    def test_group_by_cwd_supports_macos_style_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            codex_home = Path(tmpdir) / ".codex"
            session_dir = codex_home / "sessions" / "2026" / "04" / "01"
            session_dir.mkdir(parents=True)
            session_file = session_dir / "rollout.jsonl"
            entries = [
                {
                    "timestamp": "2026-04-01T09:00:00Z",
                    "type": "turn_context",
                    "payload": {"cwd": "/Users/ethan/myProject/demo"},
                },
                {
                    "timestamp": "2026-04-01T09:00:01Z",
                    "type": "event_msg",
                    "payload": {
                        "type": "token_count",
                        "info": {
                            "last_token_usage": {
                                "input_tokens": 20,
                                "cached_input_tokens": 5,
                                "output_tokens": 3,
                                "reasoning_output_tokens": 1,
                                "total_tokens": 23,
                            }
                        },
                    },
                },
            ]
            session_file.write_text(
                "\n".join(json.dumps(item) for item in entries) + "\n",
                encoding="utf-8",
            )

            payload = cli.run_report(
                [
                    "--codex-home",
                    str(codex_home),
                    "--start",
                    "2026-04-01",
                    "--end",
                    "2026-04-01",
                    "--group-by",
                    "cwd",
                    "--json",
                ]
            )
            data = json.loads(payload)
            self.assertIn("/Users/ethan/myProject/demo", data["groups"])
            self.assertEqual(data["groups"]["/Users/ethan/myProject/demo"]["total_tokens"], 23)

    def test_rejects_conflicting_month_and_date_range_arguments(self) -> None:
        with self.assertRaises(SystemExit) as exc:
            cli.parse_args(
                [
                    "--month",
                    "2026-03",
                    "--start",
                    "2026-04-01",
                    "--end",
                    "2026-04-30",
                ]
            )

        self.assertEqual(exc.exception.code, 2)

    def test_rejects_partial_date_range_arguments(self) -> None:
        with self.assertRaises(SystemExit) as exc:
            cli.parse_args(
                [
                    "--start",
                    "2026-04-01",
                ]
            )

        self.assertEqual(exc.exception.code, 2)

    def test_rejects_reversed_date_ranges(self) -> None:
        with self.assertRaises(ValueError):
            report.resolve_date_range("2026-04-30", "2026-04-01")

    def test_cli_rejects_reversed_date_ranges(self) -> None:
        with self.assertRaises(SystemExit) as exc:
            cli.parse_args(
                [
                    "--start",
                    "2026-04-30",
                    "--end",
                    "2026-04-01",
                ]
            )

        self.assertEqual(exc.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
