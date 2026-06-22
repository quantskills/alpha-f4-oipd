---
name: skill-f11-seat-ensemble
description: "Seat concentration + incremental position-change ensemble alpha factor for futures. Computes F11_SEAT_ENSEMBLE_20d using V3 reversal (concentration level) + INC momentum (net position change rate) with dynamic concentration-driven weighting. Use when an agent needs to compute seat-level microstructure alpha, evaluate futures position concentration signals, or integrate position-ranking features into multi-factor models on portable agent platforms such as Claude Code, OpenClaw, or Codex-style skill systems."
quantSkills:
  organization: https://github.com/quantskills
  repository: quantskills/skill-f11-seat-ensemble
  repository_url: https://github.com/quantskills/skill-f11-seat-ensemble
  project_type: skill
  collection: factor
  license: GPL-3.0
  category: factor
  tags: [seat-concentration, futures, position-ranking, ensemble, alpha-factor, microstructure, china-futures]
  platforms: [claude-code, codex]
  language: zh-en
  status: stable
  validation_level: runnable
  maintainer_type: community
  requires: []
  summary_zh: 席位集中度+增量动态ensemble alpha因子：V3反转(集中度水平) + INC动量(净持仓变化率)，集中度驱动动态加权，52品种IC+0.046/Sharpe+0.217
  summary_en: "Seat concentration + incremental position-change dynamic ensemble alpha factor for Chinese futures: V3 reversal + INC momentum with concentration-driven weighting, 52 symbols, IC +0.046, Sharpe +0.217"
---

# F11 席位集中度+增量 Ensemble 因子

## 因子逻辑

- factor_id: `F11_SEAT_ENSEMBLE_20d`
- factor_name: `席位集中度+增量ensemble-20d`
- asset_type: `future`
- 频率与窗口: daily, 20 天观察窗口
- 核心假设: 席位集中度水平过高后存在反转压力，净持仓增量若持续同向则提供动量确认。
- 组件来源: `factors/f13_merged_concentration.py` 提供 V3 集中度水平信号；`factors/f13_incremental.py` 提供 top-seat 净持仓变化率动量。
- ensemble: `ENS_DYNAMIC_CONC = conc_weight * (-F11_v3_raw) + inc_weight * F11_inc_raw`。
- 动态权重: 由 `control_quality` 和 `dominant_cr5` 驱动，集中度/控盘质量越高，增量动量确认权重越高；其余权重给集中度反转组件。
- 品种池: 默认从本地 `data/f13_inc_vs_old_comparison.csv` 的 20d 结果筛选前 52 个品种；可用 `--symbols` 显式覆盖。

该因子是品种内时序因子，不做横截面排序，不输出横截面 signal。

## 输入数据

正式计算使用 PandAI/PandaAI 席位持仓排名数据缓存：

`data/posi_cache_f12_institutional_concentration/rank_{SYMBOL}_20240601_20260622_r20_*.parquet`

必需字段：

| 字段 | 说明 |
|---|---|
| symbol | 期货品种代码 |
| trade_date | 交易日期 |
| broker | 席位/会员名称 |
| rank | 排名 |
| long_position | 多头持仓 |
| long_change | 多头持仓变化 |
| short_position | 空头持仓 |
| short_change | 空头持仓变化 |

脚本默认从 `/home/a666/workspace/hermes-factor-lab` 查找 `factors/`、席位缓存、组件明细和 daily 行情。若部署路径不同，设置环境变量：

```bash
export HERMES_FACTOR_LAB_ROOT=/path/to/hermes-factor-lab
```

## 输出字段

开发因子 parquet: `factor_f11_seat_ensemble_20d.parquet`

开发输出包含标准字段：

`date, symbol, freq, window, factor_id, factor_name, factor_value, score, rank, raw_signal, signal, confidence, data_version`

并保留诊断字段：

`conc_reversal_component, inc_momentum_component, conc_weight, inc_weight, signal_oi_accel, signal_vol_gated, signal_cs`

生产 parquet: `数据库.parquet`

生产文件严格使用 15 列：

`trade_date, asset_type, symbol, factor_id, factor_name, factor_value, score, rank, signal, confidence, data_version, signal_oi_accel, signal_vol_gated, signal_cs, update_time`

其中 `signal` 限制在 `[-1, 1]`，`confidence` 限制在 `[0, 1]`。由于无 OI 二阶、波动率门控和横截面信号，三个增强 signal 列固定为 NaN。

## 使用方式

在 skill 根目录执行：

```bash
python3 scripts/factor.py
python3 scripts/validate.py
python3 scripts/backtest.py
python3 scripts/build_parquet.py
```

自定义输入：

```bash
python3 scripts/factor.py \
  --input-posi-file /path/to/positions.parquet \
  --symbols IC,IF,IM \
  --output factor_f11_seat_ensemble_20d.parquet
```

若已有 F11 组件明细，可直接从组件生成 ensemble：

```bash
python3 scripts/factor.py \
  --component-detail /home/a666/workspace/hermes-factor-lab/data/f13_inc_vs_old_detail.csv
```

## 回测摘要

回测口径来自 `backtest_report.json` 源报告：`T close -> T+20 close` forward return；IC/RankIC 为品种内时序相关；ICIR 为按日期横截面 RankIC 序列的诊断指标；组合为等权诊断组合，未扣手续费、滑点、容量和换月成本。

| 指标 | 值 |
|---|---:|
| 样本区间 | 2024-06-03 到 2026-06-17 |
| 样本行数 | 28,614 |
| 品种数 | 52 |
| IC | 0.0222 |
| RankIC | 0.0177 |
| ICIR | -0.0757 |
| 正 RankIC 品种占比 | 55.77% |
| Sharpe | 0.3389 |
| WinRate | 48.33% |
| 累计收益 | 61.58% |
| MDD | -45.54% |
| Turnover | 0.1892 |
| L5-L1 分层收益差 | 0.9046% |

## 评价标准

- IC: 品种内时序 Pearson IC，使用 `T close -> T+20 close` forward return。
- RankIC: 品种内时序 Spearman IC。
- ICIR: 按日期横截面 RankIC 序列计算的诊断性均值/标准差，不替代品种内时序 IC。
- Sharpe/WinRate: 等权诊断组合，未扣手续费、滑点、容量和换月成本，不能直接视作可交易策略收益。
- 分层收益: 按每个品种自己的历史因子值分层，不使用股票式日期横截面分层。

## 限制

- 必须复用 `factors/f13_incremental.py` 与 `factors/f13_merged_concentration.py`，不在本 skill 中复制已有 F13 因子主体逻辑。
- 默认依赖外部 hermes-factor-lab 数据目录提供 PandAI 席位缓存、F11 组件明细和 daily 行情。
- 因子是品种内时序信号，不做横截面排序。
- 生产文件中的 `signal_oi_accel`、`signal_vol_gated`、`signal_cs` 当前无独立信号，保留为 NaN。

## Agent 执行规则

1. 先运行 `factor.py`，必须确认输出非空、品种数与日期范围符合任务要求。
2. 再运行 `validate.py`，检查字段、时间顺序、主键唯一、信号范围和截断重算一致性。
3. 再运行 `backtest.py`，报告 `IC/ICIR/Sharpe/WinRate/分层收益/品种内时序IC`。
4. 最后运行 `build_parquet.py`，生成 `数据库.parquet`。
5. 若任何一步失败，记录命令、错误信息、样本日期和数据源路径，不得直接进入生产。

## 生产使用

读取根目录 `数据库.parquet`。适用场景：席位微观结构 alpha，适合作为多因子模型的独立维度补充。

生产文件的主键为 `trade_date, factor_id, symbol`，字段严格为上述 15 列。该因子输出的是品种内时序信号，生产消费方不应把 `rank` 或 `signal_cs` 解释为横截面排序结果。
