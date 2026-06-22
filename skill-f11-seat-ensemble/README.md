# skill-f11-seat-ensemble

Seat concentration + incremental position-change ensemble alpha factor for Chinese futures. Computes `F11_SEAT_ENSEMBLE_20d` from V3 concentration-level reversal and incremental net-position momentum, using concentration-driven dynamic weights.

## 因子特性

| 项目 | 内容 |
|---|---|
| factor_id | `F11_SEAT_ENSEMBLE_20d` |
| factor_name | `席位集中度+增量ensemble-20d` |
| 资产类型 | 中国期货 |
| 频率 | daily |
| 窗口 | 20d |
| 数据来源 | PandAI/PandaAI 席位持仓排名 (`get_future_netposi_rank`) |
| 信号类型 | 品种内时序 alpha |
| 组合逻辑 | V3 反转 + INC 动量 |
| 动态权重 | `control_quality` + `dominant_cr5` 驱动 |
| 生产文件 | `数据库.parquet` (15列标准schema) |

## 快速开始

```bash
# 传入席位排名数据
python3 scripts/factor.py --input-posi-file /path/to/position_data.parquet

# 完整流程
python3 scripts/factor.py --input-posi-file posi.parquet
python3 scripts/validate.py
python3 scripts/backtest.py
python3 scripts/build_parquet.py
```

## 文件结构

```text
skill-f11-seat-ensemble/
├── SKILL.md
├── README.md
├── LICENSE
├── factor_f11_seat_ensemble_20d.parquet
├── 数据库.parquet
├── scripts/
│   ├── factor.py
│   ├── validate.py
│   ├── backtest.py
│   └── build_parquet.py
└── references/
    └── data_guide.md
```

## 适用场景

席位微观结构 alpha，适合作为多因子模型的独立维度补充。任何支持 Python 脚本执行的 Agent 平台均可使用。
