# codex-local-token-usage

[English](README.md) | 简体中文

`codex-local-token-usage` 是一个面向 Codex 本地会话归档的 **token 诊断工具**。

它不是只把 token 数字加总，而是帮助你回答这些问题：

- 这个月 Codex 一共用了多少 token？
- 有多少是缓存命中的输入，有多少是真正新增处理量？
- 缓存复用是否健康？
- 未缓存 token 是否偏高？
- 如果消耗异常，最重的本地日志步骤大概发生在哪里？

工具默认读取本机 Codex 归档：

```text
~/.codex/sessions/YYYY/MM/DD/*.jsonl
```

在 Windows 上通常对应：

```text
C:\Users\<你的用户名>\.codex\sessions\YYYY\MM\DD\*.jsonl
```

## 适用场景

- 你想知道本机 Codex 的 token 使用规模。
- 你想区分 `cached_input_tokens` 和 `uncached_tokens`。
- 你想判断上下文缓存是否有效。
- 你想发现是否频繁重复读取大文件、频繁切换项目、频繁新开会话。
- 你想定位一次高消耗任务中最重的记录或阶段。
- 你想按天或按项目目录查看 token 分布。

## 重要边界

- 这是 **本地归档诊断工具**，不是 OpenAI 或 ChatGPT 官方账单。
- 它统计的是当前机器指定 `--codex-home` 下的本地 Codex 归档。
- 同一个 ChatGPT 账号在两台机器上使用，默认不会跨机器汇总。
- 同一台机器上多个账号的记录如果写进同一个 `~/.codex/sessions`，会被一起统计。
- 本地归档格式可能随着 Codex 版本变化。

## 快速开始

Windows：

```powershell
python scripts\report_codex_usage.py --month 2026-05
```

macOS/Linux：

```bash
python3 scripts/report_codex_usage.py --month 2026-05
```

统计指定日期范围：

```powershell
python scripts\report_codex_usage.py --start 2026-05-01 --end 2026-05-15
```

指定 Codex home：

```powershell
python scripts\report_codex_usage.py --codex-home C:\Users\daixu\.codex --month 2026-05
```

按天分组：

```powershell
python scripts\report_codex_usage.py --month 2026-05 --group-by day
```

按项目目录分组：

```powershell
python scripts\report_codex_usage.py --month 2026-05 --group-by cwd
```

输出 JSON：

```powershell
python scripts\report_codex_usage.py --month 2026-05 --json
```

## 安装为命令

如果想使用 `codex-local-token-usage` 命令，可以在项目根目录执行：

```powershell
python -m pip install -e .
```

然后运行：

```powershell
codex-local-token-usage --month 2026-05
```

也可以用模块方式：

```powershell
python -m codex_local_token_usage --month 2026-05
```

## 输出示例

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

## 字段解释

| 字段 | 含义 |
|---|---|
| `统计区间` | 本次报告覆盖的日期范围。 |
| `record_count` | 统计到的 token 使用记录条数，不等同于会话数。 |
| `active_days` | 统计区间内有 Codex 使用记录的天数。 |
| `total_tokens` | 本地日志记录的总 token 数。 |
| `cached_input_tokens` | 输入中被缓存命中的 token。通常说明上下文、历史内容或重复材料被复用了。 |
| `uncached_tokens` | 未缓存输入、模型输出和 reasoning 输出的合计，更接近新增处理压力。 |
| `average_total_per_calendar_day` | 按统计区间自然日平均的总 token。 |
| `average_uncached_per_calendar_day` | 按统计区间自然日平均的未缓存 token。 |
| `average_total_per_active_day` | 只按实际使用日平均的总 token。 |
| `average_uncached_per_active_day` | 只按实际使用日平均的未缓存 token。 |

## uncached 的定义

本项目不会简单使用：

```text
total_tokens - cached_input_tokens
```

而是使用：

```text
uncached_tokens = input_tokens - cached_input_tokens + output_tokens + reasoning_output_tokens
```

含义是：

- `input_tokens - cached_input_tokens`：没有缓存命中的新增输入
- `output_tokens`：模型输出
- `reasoning_output_tokens`：模型推理输出

因此 `cached_input_tokens + uncached_tokens` 不保证严格等于 `total_tokens`。

## token_mix 诊断

`token_mix` 是本项目作为诊断工具的核心输出。

| 指标 | 含义 |
|---|---|
| 缓存输入占总量比例 | `cached_input_tokens / total_tokens`，越高通常说明复用越多。 |
| 未缓存占总量比例 | `uncached_tokens / total_tokens`，越高通常说明新增处理压力越大。 |
| 缓存输入与未缓存比例 | `cached_input_tokens : uncached_tokens`，越高通常说明缓存复用越好。 |
| 通俗理解 | 把比例翻译成“每 10 个 token 里大约多少是缓存、多少是新增工作量”。 |

## 评价区间

### 未缓存占比评价

| 未缓存占总量比例 | 评价 | 含义 |
|---:|---|---|
| `<= 15%` | 较理想 | 未缓存占比较低，缓存复用有效。 |
| `> 15%` 且 `<= 35%` | 正常 | 处于常见区间，仍可继续优化。 |
| `> 35%` | 偏高 | 新增处理压力较大，应减少重复读取大文件或限定处理范围。 |

### 缓存复用比例评价

| 缓存输入与未缓存比例 | 评价 | 含义 |
|---:|---|---|
| `>= 5:1` | 较理想 | 缓存命中相对充足，上下文复用效果好。 |
| `>= 2:1` 且 `< 5:1` | 正常 | 缓存复用处于常见区间。 |
| `< 2:1` | 偏高 | 缓存相对未缓存不足，新增计算压力偏高。 |

## 高消耗步骤定位

当以下任意评价为 `偏高` 时，工具会自动输出 `token_hotspots`：

- 未缓存占比评价
- 缓存复用比例评价

示例：

```text
token_hotspots（高消耗步骤定位，按未缓存 token 排序）:
  说明（定位精度）: 基于 token_count 前最近的本地日志事件推断，适合定位最重阶段，不等同于人工命名步骤。
  1. step（推断步骤）=工具结果处理, day（日期）=2026-05-02, total（总 token）=40,000, cached（缓存输入）=15,000, uncached（未缓存 token）=20,000, source（日志位置）=rollout-simulated-low-cached.jsonl:6
```

注意：这不是 Codex 官方的“步骤名称”，而是工具根据 `token_count` 前最近的本地日志事件推断出来的阶段，例如：

- 用户消息
- 助手回复
- 工具调用
- 工具结果处理
- 网页搜索调用
- 网页搜索完成
- 模型思考

## 分组分析

按天：

```powershell
python scripts\report_codex_usage.py --month 2026-05 --group-by day
```

按项目目录：

```powershell
python scripts\report_codex_usage.py --month 2026-05 --group-by cwd
```

分组输出会展示每个日期或项目目录下的：

- 总 token
- 缓存输入 token
- 未缓存 token

## JSON 输出

`--json` 适合后续脚本处理：

```powershell
python scripts\report_codex_usage.py --month 2026-05 --json
```

JSON 会保留原始字段名和数值类型，不会使用中文展示标签或千分位格式。

## Skill 集成

仓库中包含 Codex skill：

```text
skills/codex-local-token-usage/SKILL.md
```

这个 skill 不是核心逻辑，而是 Codex 的适配层，用来告诉 Codex：

- 什么时候应该调用这个工具
- 默认读取哪个本地归档目录
- 使用什么 token 统计口径
- 应该如何解释输出结果

## 项目结构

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

## 测试

运行：

```powershell
python -m unittest tests.test_report_codex_usage -v
```

如果你的环境限制了系统临时目录，可以把测试临时目录显式放到项目工作区内，或使用项目内可写目录运行测试。

## 使用建议

- 长任务尽量围绕同一个项目目录连续处理，减少频繁切换上下文。
- 大 PDF、Word、Excel、PPT 先提取文本、表格摘要或页码范围，再交给 Codex 分析。
- 不要反复让 Codex 重新读取完整大文件。
- 如果 `未缓存占比评价` 偏高，优先减少新增输入量。
- 如果 `缓存复用比例评价` 偏高，优先改善上下文复用方式，例如避免频繁新开会话、跨项目混用、重复塞入大文件。
