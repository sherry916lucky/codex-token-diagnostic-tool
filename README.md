# codex-local-token-usage

English | [简体中文](README.zh-CN.md)

`codex-local-token-usage` is a **local Codex token diagnostic tool**.

It reads local Codex session archives, summarizes token usage, separates cached input from uncached work, evaluates whether the token mix looks healthy, and points to the heaviest local log records when usage looks abnormal.

It is designed to answer practical questions:

- How many tokens did Codex use on this machine?
- How much of that usage was cached input?
- How much was uncached work?
- Is cache reuse healthy?
- Is uncached usage too high?
- If usage is abnormal, which local log stage appears to be the heaviest?

The default data source is:

```text
~/.codex/sessions/YYYY/MM/DD/*.jsonl
```

On Windows this is typically:

```text
C:\Users\<your-user>\.codex\sessions\YYYY\MM\DD\*.jsonl
```

## What It Is For

- Auditing local Codex token usage.
- Separating `cached_input_tokens` from `uncached_tokens`.
- Understanding whether cache reuse is effective.
- Detecting repeated large-file reads, frequent project switching, or frequent fresh-context work.
- Locating the heaviest inferred stage when token usage is abnormal.
- Grouping usage by day or project directory.

## Important Boundaries

- This is a **local archive diagnostic tool**, not an official OpenAI or ChatGPT billing source.
- It only reads the local `--codex-home` archive you point it at.
- It does not aggregate usage across multiple machines.
- If multiple ChatGPT accounts write into the same local `~/.codex/sessions`, this tool will count all of those local records together.
- Codex archive formats may change across Codex versions.

## Quick Start

Windows:

```powershell
python scripts\report_codex_usage.py --month 2026-05
```

macOS/Linux:

```bash
python3 scripts/report_codex_usage.py --month 2026-05
```

Date range:

```powershell
python scripts\report_codex_usage.py --start 2026-05-01 --end 2026-05-15
```

Custom Codex home:

```powershell
python scripts\report_codex_usage.py --codex-home C:\Users\daixu\.codex --month 2026-05
```

Group by day:

```powershell
python scripts\report_codex_usage.py --month 2026-05 --group-by day
```

Group by project directory:

```powershell
python scripts\report_codex_usage.py --month 2026-05 --group-by cwd
```

Emit JSON:

```powershell
python scripts\report_codex_usage.py --month 2026-05 --json
```

## Installation

To install an editable command from the repository root:

```powershell
python -m pip install -e .
```

Then run:

```powershell
codex-local-token-usage --month 2026-05
```

You can also run the module directly:

```powershell
python -m codex_local_token_usage --month 2026-05
```

## Example Output

Plain text output is currently Chinese-first because the tool is optimized for the author's local workflow. JSON output remains machine-readable and language-neutral.

```text
统计区间: 2026-05-01 to 2026-05-31
record_count（使用记录条数）: 2,221
active_days（有使用记录的天数）: 12
total_tokens（总 token 数）: 169,594,948
cached_input_tokens（缓存命中的输入 token）: 150,328,960
uncached_tokens（未缓存 token，代表新增处理量）: 19,572,653
average_total_per_calendar_day（按自然日平均总 token）: 5,470,805
average_uncached_per_calendar_day（按自然日平均未缓存 token）: 631,376
average_total_per_active_day（按活跃日平均总 token）: 14,132,912
average_uncached_per_active_day（按活跃日平均未缓存 token）: 1,631,054
token_mix（token 构成）:
  缓存输入占总量比例: 88.6% [##################..]
  未缓存占总量比例: 11.5% [##..................]
  缓存输入与未缓存比例: 7.7:1
  通俗理解: 缓存输入与未缓存比例约为 7.7:1，也就是每 10 个总 token 里，大约 8.9 个是缓存命中的输入，约 1.2 个是真正需要重新处理的新增工作量。
  未缓存占比评价: 较理想 - 鼓励：未缓存占比较低，缓存复用有效，继续保持当前工作方式。
  缓存复用比例评价: 较理想 - 鼓励：缓存命中相对充足，上下文复用效果好。
```

## Output Fields

| Field | Meaning |
|---|---|
| `统计区间` | Report date range. |
| `record_count` | Number of token usage records found. This is not the same as session count. |
| `active_days` | Number of days with local Codex usage records. |
| `total_tokens` | Total tokens recorded in local Codex logs. |
| `cached_input_tokens` | Input tokens that were cache hits. |
| `uncached_tokens` | Fresh input, model output, and reasoning output. This is the main pressure metric. |
| `average_total_per_calendar_day` | Average total tokens across all calendar days in the range. |
| `average_uncached_per_calendar_day` | Average uncached tokens across all calendar days in the range. |
| `average_total_per_active_day` | Average total tokens across days that had usage. |
| `average_uncached_per_active_day` | Average uncached tokens across days that had usage. |

## Uncached Token Definition

This project does not define uncached usage as:

```text
total_tokens - cached_input_tokens
```

Instead it uses:

```text
uncached_tokens = input_tokens - cached_input_tokens + output_tokens + reasoning_output_tokens
```

That means:

- `input_tokens - cached_input_tokens`: fresh input that was not cache-hit
- `output_tokens`: model output
- `reasoning_output_tokens`: reasoning output

Therefore, `cached_input_tokens + uncached_tokens` is not guaranteed to equal `total_tokens`.

## Token Mix Diagnostics

`token_mix` is the diagnostic core of this tool.

| Metric | Meaning |
|---|---|
| 缓存输入占总量比例 | `cached_input_tokens / total_tokens`. Higher usually means more reuse. |
| 未缓存占总量比例 | `uncached_tokens / total_tokens`. Higher usually means more fresh processing pressure. |
| 缓存输入与未缓存比例 | `cached_input_tokens : uncached_tokens`. Higher usually means better cache reuse. |
| 通俗理解 | Converts the ratio into an approximate “out of every 10 tokens” explanation. |

## Evaluation Bands

### Uncached Share Evaluation

| Uncached share of total | Evaluation | Meaning |
|---:|---|---|
| `<= 15%` | Ideal | Low uncached share; cache reuse appears effective. |
| `> 15%` and `<= 35%` | Normal | Common range, still worth optimizing if usage is large. |
| `> 35%` | High | Fresh processing pressure is high; reduce repeated large-file reads or narrow task scope. |

### Cache Reuse Ratio Evaluation

| Cached-to-uncached ratio | Evaluation | Meaning |
|---:|---|---|
| `>= 5:1` | Ideal | Cache hits are strong relative to uncached work. |
| `>= 2:1` and `< 5:1` | Normal | Cache reuse is in a common range. |
| `< 2:1` | High-risk | Cached input is low relative to uncached work; fresh compute pressure is high. |

## Hotspot Diagnosis

When either diagnostic is `偏高` / high-risk, the report includes `token_hotspots`.

Example:

```text
token_hotspots（高消耗步骤定位，按未缓存 token 排序）:
  说明（定位精度）: 基于 token_count 前最近的本地日志事件推断，适合定位最重阶段，不等同于人工命名步骤。
  1. step（推断步骤）=工具结果处理, day（日期）=2026-05-02, total（总 token）=40,000, cached（缓存输入）=15,000, uncached（未缓存 token）=20,000, source（日志位置）=rollout-simulated-low-cached.jsonl:6
```

The step name is inferred from the closest preceding local log event. It is useful for locating the heavy phase, but it is not an official human-written step name.

Possible inferred stages include:

- user message
- assistant message
- tool call
- tool output processing
- web search call
- web search completion
- model reasoning

## Grouping

Group by day:

```powershell
python scripts\report_codex_usage.py --month 2026-05 --group-by day
```

Group by project directory:

```powershell
python scripts\report_codex_usage.py --month 2026-05 --group-by cwd
```

Grouped output includes:

- total tokens
- cached input tokens
- uncached tokens

## JSON Output

Use `--json` for downstream scripts:

```powershell
python scripts\report_codex_usage.py --month 2026-05 --json
```

JSON output keeps raw field names and numeric values. It does not use Chinese display labels or thousands separators.

## Codex Skill Integration

The repository includes a Codex skill:

```text
skills/codex-local-token-usage/SKILL.md
```

The skill is not the core logic. It is an integration layer that tells Codex:

- when to use the tool
- which local data source to read
- which token accounting rules to apply
- how to explain the report

## Project Layout

```text
codex-local-token-usage/
  README.md
  README.zh-CN.md
  pyproject.toml
  scripts/
    report_codex_usage.py
  skills/
    codex-local-token-usage/
      SKILL.md
  src/
    codex_local_token_usage/
      __init__.py
      __main__.py
      cli.py
      report.py
  tests/
    test_report_codex_usage.py
```

## Testing

Run:

```powershell
python -m unittest tests.test_report_codex_usage -v
```

If your environment restricts the system temp directory, run tests with a temp directory inside the workspace.

## Practical Tips

- Keep related work in the same project and thread when possible.
- Avoid repeatedly asking Codex to reread full large files.
- For PDF, Word, Excel, and PowerPoint work, extract text, tables, summaries, or page ranges first.
- If uncached share is high, reduce fresh input size.
- If cache reuse ratio is high-risk, avoid frequent new sessions, repeated large-file ingestion, and cross-project mixing.
