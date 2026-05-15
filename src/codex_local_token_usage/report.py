from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, Iterable, Iterator, Tuple


TOTAL_FIELDS = (
    "input_tokens",
    "cached_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "total_tokens",
    "uncached_tokens",
)


@dataclass(frozen=True)
class UsageRecord:
    day: str
    cwd: str
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    reasoning_output_tokens: int
    total_tokens: int
    timestamp: str = ""
    source: str = ""
    line_number: int = 0
    step_label: str = ""

    @property
    def uncached_tokens(self) -> int:
        return (
            self.input_tokens
            - self.cached_input_tokens
            + self.output_tokens
            + self.reasoning_output_tokens
        )


def resolve_month_range(month: str) -> Tuple[date, date]:
    start = date.fromisoformat(f"{month}-01")
    if start.month == 12:
        next_month = date(start.year + 1, 1, 1)
    else:
        next_month = date(start.year, start.month + 1, 1)
    return start, next_month - timedelta(days=1)


def resolve_date_range(start: str, end: str) -> Tuple[date, date]:
    start_date = date.fromisoformat(start)
    end_date = date.fromisoformat(end)
    if start_date > end_date:
        raise ValueError("start date must be on or before end date")
    return start_date, end_date


def iter_session_files(codex_home: Path, start: date, end: date) -> Iterator[Path]:
    sessions_root = codex_home / "sessions"
    current = start
    while current <= end:
        day_dir = sessions_root / f"{current.year:04d}" / f"{current.month:02d}" / f"{current.day:02d}"
        if day_dir.exists():
            yield from sorted(day_dir.glob("*.jsonl"))
        current += timedelta(days=1)


def extract_cwd_from_turn_context(obj: Dict) -> str | None:
    if obj.get("type") != "turn_context":
        return None
    payload = obj.get("payload") or {}
    cwd = payload.get("cwd")
    return str(cwd) if cwd else None


def describe_event_step(obj: Dict) -> str | None:
    payload = obj.get("payload") or {}
    payload_type = payload.get("type")
    if obj.get("type") == "event_msg":
        if payload_type == "user_message":
            return "用户消息"
        if payload_type == "agent_message":
            return "助手回复"
        if payload_type == "web_search_end":
            return "网页搜索完成"
        if payload_type == "task_started":
            return "任务开始"
        if payload_type and payload_type != "token_count":
            return f"事件: {payload_type}"
    if obj.get("type") == "response_item":
        if payload_type == "function_call":
            name = payload.get("name") or "<unknown>"
            return f"工具调用: {name}"
        if payload_type == "function_call_output":
            return "工具结果处理"
        if payload_type == "message":
            role = payload.get("role") or "assistant"
            return f"模型消息: {role}"
        if payload_type == "reasoning":
            return "模型思考"
        if payload_type == "web_search_call":
            return "网页搜索调用"
        if payload_type:
            return f"响应项: {payload_type}"
    return None


def extract_usage_record(
    obj: Dict,
    day: str,
    cwd: str,
    source: str = "",
    line_number: int = 0,
    step_label: str = "",
) -> UsageRecord | None:
    if obj.get("type") != "event_msg":
        return None
    payload = obj.get("payload") or {}
    if payload.get("type") != "token_count":
        return None
    info = payload.get("info") or {}
    last = info.get("last_token_usage") or {}
    if not last:
        return None
    return UsageRecord(
        day=day,
        cwd=cwd,
        input_tokens=int(last.get("input_tokens", 0) or 0),
        cached_input_tokens=int(last.get("cached_input_tokens", 0) or 0),
        output_tokens=int(last.get("output_tokens", 0) or 0),
        reasoning_output_tokens=int(last.get("reasoning_output_tokens", 0) or 0),
        total_tokens=int(last.get("total_tokens", 0) or 0),
        timestamp=str(obj.get("timestamp") or ""),
        source=source,
        line_number=line_number,
        step_label=step_label,
    )


def iter_usage_records(files: Iterable[Path]) -> Iterator[UsageRecord]:
    for path in files:
        cwd = ""
        current_step = ""
        archive_day = f"{path.parent.parent.parent.name}-{path.parent.parent.name}-{path.parent.name}"
        with path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                obj = json.loads(line)
                maybe_cwd = extract_cwd_from_turn_context(obj)
                if maybe_cwd is not None:
                    cwd = maybe_cwd
                    current_step = describe_event_step(obj) or current_step
                    continue
                record = extract_usage_record(
                    obj,
                    day=archive_day,
                    cwd=cwd,
                    source=str(path),
                    line_number=line_number,
                    step_label=current_step,
                )
                if record is not None:
                    yield record
                    continue
                current_step = describe_event_step(obj) or current_step


def summarize_usage_record(record: UsageRecord) -> Dict:
    return {
        "day": record.day,
        "timestamp": record.timestamp,
        "cwd": record.cwd,
        "source": record.source,
        "line_number": record.line_number,
        "step_label": record.step_label or "<unknown>",
        "input_tokens": record.input_tokens,
        "cached_input_tokens": record.cached_input_tokens,
        "output_tokens": record.output_tokens,
        "reasoning_output_tokens": record.reasoning_output_tokens,
        "total_tokens": record.total_tokens,
        "uncached_tokens": record.uncached_tokens,
    }


def summarize(records: Iterable[UsageRecord], group_by: str) -> Dict:
    totals = Counter({field: 0 for field in TOTAL_FIELDS})
    grouped: Dict[str, Counter] = defaultdict(Counter)
    top_usage_records = []
    active_days = set()
    count = 0

    for record in records:
        count += 1
        active_days.add(record.day)
        totals["input_tokens"] += record.input_tokens
        totals["cached_input_tokens"] += record.cached_input_tokens
        totals["output_tokens"] += record.output_tokens
        totals["reasoning_output_tokens"] += record.reasoning_output_tokens
        totals["total_tokens"] += record.total_tokens
        top_usage_records.append(summarize_usage_record(record))
        key = None
        if group_by == "day":
            key = record.day
        elif group_by == "cwd":
            key = record.cwd or "<unknown>"
        if key is not None:
            grouped[key]["total_tokens"] += record.total_tokens
            grouped[key]["cached_input_tokens"] += record.cached_input_tokens
            grouped[key]["uncached_tokens"] += record.uncached_tokens

    totals["uncached_tokens"] = (
        totals["input_tokens"]
        - totals["cached_input_tokens"]
        + totals["output_tokens"]
        + totals["reasoning_output_tokens"]
    )
    top_usage_records.sort(
        key=lambda item: (item["uncached_tokens"], item["total_tokens"]),
        reverse=True,
    )
    return {
        "record_count": count,
        "active_days": len(active_days),
        "totals": dict(totals),
        "groups": {key: dict(value) for key, value in sorted(grouped.items())},
        "top_usage_records": top_usage_records[:3],
    }


def format_count(value: int) -> str:
    return f"{value:,}"


def format_percent(numerator: int, denominator: int) -> str:
    if denominator <= 0:
        return "0.0%"
    return f"{numerator / denominator * 100:.1f}%"


def format_decimal(value: float) -> str:
    return f"{value:,.1f}"


def render_share_bar(numerator: int, denominator: int, width: int = 20) -> str:
    if denominator <= 0:
        filled = 0
    else:
        ratio = max(0.0, min(1.0, numerator / denominator))
        filled = round(ratio * width)
    return "[" + "#" * filled + "." * (width - filled) + "]"


def evaluate_uncached_share(uncached_tokens: int, total_tokens: int) -> Tuple[str, str]:
    if total_tokens <= 0:
        return "无数据", "本周期没有 token 记录，暂时无法评价未缓存占比。"
    share = uncached_tokens / total_tokens * 100
    if share <= 15:
        return "较理想", "鼓励：未缓存占比较低，缓存复用有效，继续保持当前工作方式。"
    if share <= 35:
        return "正常", "未缓存占比处于常见区间；如需进一步降耗，优先减少重复读取大文件和频繁切换项目。"
    return "偏高", "警示：未缓存占比偏高，新增处理压力较大；建议先提取摘要或限定范围，再让 Codex 处理重点内容。"


def evaluate_cached_to_uncached_ratio(
    cached_input_tokens: int, uncached_tokens: int
) -> Tuple[str, str]:
    if cached_input_tokens <= 0 and uncached_tokens <= 0:
        return "无数据", "本周期没有 token 记录，暂时无法评价缓存复用比例。"
    if uncached_tokens <= 0:
        return "较理想", "鼓励：未缓存消耗为 0，缓存复用表现很好。"
    ratio = cached_input_tokens / uncached_tokens
    if ratio >= 5:
        return "较理想", "鼓励：缓存命中相对充足，上下文复用效果好。"
    if ratio >= 2:
        return "正常", "缓存复用处于常见区间；连续处理同一项目、同一批文件通常会更省。"
    return "偏高", "警示：缓存相对未缓存不足，新增计算压力偏高；建议避免频繁新开会话、重复塞入大文件或跨项目混用。"


def should_show_token_hotspots(uncached_share_level: str, ratio_level: str) -> bool:
    return "偏高" in {uncached_share_level, ratio_level}


def format_hotspot_source(record: Dict) -> str:
    source = Path(record.get("source") or "").name
    line_number = record.get("line_number") or 0
    if source and line_number:
        return f"{source}:{line_number}"
    return source or "<unknown>"


def render_text(summary: Dict, start: date, end: date, group_by: str) -> str:
    total_days = (end - start).days + 1
    totals = summary["totals"]
    total_tokens = totals.get("total_tokens", 0)
    cached_input_tokens = totals.get("cached_input_tokens", 0)
    uncached_tokens = totals.get("uncached_tokens", 0)
    active_days = summary["active_days"]
    cached_per_10 = cached_input_tokens / total_tokens * 10 if total_tokens else 0.0
    uncached_per_10 = uncached_tokens / total_tokens * 10 if total_tokens else 0.0
    cached_to_uncached = (
        f"{format_decimal(cached_input_tokens / uncached_tokens)}:1"
        if uncached_tokens
        else "n/a"
    )
    uncached_share_level, uncached_share_message = evaluate_uncached_share(
        uncached_tokens,
        total_tokens,
    )
    ratio_level, ratio_message = evaluate_cached_to_uncached_ratio(
        cached_input_tokens,
        uncached_tokens,
    )

    lines = [
        f"统计区间: {start.isoformat()} to {end.isoformat()}",
        f"record_count（使用记录条数）: {format_count(summary['record_count'])}",
        f"active_days（有使用记录的天数）: {format_count(active_days)}",
        f"total_tokens（总 token 数）: {format_count(total_tokens)}",
        f"cached_input_tokens（缓存命中的输入 token）: {format_count(cached_input_tokens)}",
        f"uncached_tokens（未缓存 token，代表新增处理量）: {format_count(uncached_tokens)}",
        "average_total_per_calendar_day（按自然日平均总 token）: "
        f"{format_count(round(total_tokens / total_days) if total_days else 0)}",
        "average_uncached_per_calendar_day（按自然日平均未缓存 token）: "
        f"{format_count(round(uncached_tokens / total_days) if total_days else 0)}",
    ]
    if active_days:
        lines.append(
            "average_total_per_active_day（按活跃日平均总 token）: "
            f"{format_count(round(total_tokens / active_days))}"
        )
        lines.append(
            "average_uncached_per_active_day（按活跃日平均未缓存 token）: "
            f"{format_count(round(uncached_tokens / active_days))}"
        )
    lines.extend(
        [
            "token_mix（token 构成）:",
            "  缓存输入占总量比例: "
            f"{format_percent(cached_input_tokens, total_tokens)} "
            f"{render_share_bar(cached_input_tokens, total_tokens)}",
            "  未缓存占总量比例: "
            f"{format_percent(uncached_tokens, total_tokens)} "
            f"{render_share_bar(uncached_tokens, total_tokens)}",
            f"  缓存输入与未缓存比例: {cached_to_uncached}",
            f"  通俗理解: 缓存输入与未缓存比例约为 {cached_to_uncached}，也就是每 10 个总 token 里，大约 "
            f"{format_decimal(cached_per_10)} 个是缓存命中的输入，约 "
            f"{format_decimal(uncached_per_10)} 个是真正需要重新处理的新增工作量。",
            f"  未缓存占比评价: {uncached_share_level} - {uncached_share_message}",
            f"  缓存复用比例评价: {ratio_level} - {ratio_message}",
        ]
    )
    top_usage_records = summary.get("top_usage_records") or []
    if should_show_token_hotspots(uncached_share_level, ratio_level) and top_usage_records:
        lines.extend(
            [
                "token_hotspots（高消耗步骤定位，按未缓存 token 排序）:",
                "  说明（定位精度）: 基于 token_count 前最近的本地日志事件推断，适合定位最重阶段，不等同于人工命名步骤。",
            ]
        )
        for index, record in enumerate(top_usage_records, start=1):
            lines.append(
                f"  {index}. step（推断步骤）={record.get('step_label') or '<unknown>'}, "
                f"day（日期）={record.get('day') or '<unknown>'}, "
                f"total（总 token）={format_count(record.get('total_tokens', 0))}, "
                f"cached（缓存输入）={format_count(record.get('cached_input_tokens', 0))}, "
                f"uncached（未缓存 token）={format_count(record.get('uncached_tokens', 0))}, "
                f"source（日志位置）={format_hotspot_source(record)}"
            )
    if group_by != "none":
        lines.append(f"group_by（分组方式）: {group_by}")
        for key, values in summary["groups"].items():
            lines.append(
                f"{key}: total（总 token）={format_count(values.get('total_tokens', 0))}, "
                f"cached（缓存输入）={format_count(values.get('cached_input_tokens', 0))}, "
                f"uncached（未缓存 token）={format_count(values.get('uncached_tokens', 0))}"
            )
    return "\n".join(lines)
