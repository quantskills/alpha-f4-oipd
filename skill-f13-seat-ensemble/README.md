# skill-f13-seat-ensemble

Seat concentration + incremental position-change ensemble alpha factor for Chinese futures. The skill computes `F13_SEAT_ENSEMBLE_20d` from V3 concentration-level reversal and incremental net-position momentum, using concentration-driven dynamic weights.

## 因子特性

| 项目 | 内容 |
|---|---|
| factor_id | `F13_SEAT_ENSEMBLE_20d` |
| factor_name | `席位集中度+增量ensemble-20d` |
| 资产类型 | 中国期货 |
| 频率 | daily |
| 窗口 | 20d |
| 数据来源 | PandAI/PandaAI 席位持仓排名 |
| 信号类型 | 品种内时序 alpha |
| 组合逻辑 | V3 反转 + INC 动量 |
| 动态权重 | `control_quality` + `dominant_cr5` 驱动 |
| 生产文件 | `数据库.parquet` |
| 生产字段 | 15 列标准 schema |

## 快速开始

```bash
cd /home/a666/workspace/quantskills/skill-f13-seat-ensemble

python3 scripts/factor.py
python3 scripts/validate.py
python3 scripts/backtest.py
python3 scripts/build_parquet.py
```

若 hermes-factor-lab 不在默认路径，先设置：

```bash
export HERMES_FACTOR_LAB_ROOT=/path/to/hermes-factor-lab
```

自定义品种或输入文件：

```bash
python3 scripts/factor.py \
  --input-posi-file /path/to/positions.parquet \
  --symbols IC,IF,IM \
  --output factor_f13_seat_ensemble_20d.parquet
```

## 文件结构

```text
skill-f13-seat-ensemble/
├── SKILL.md
├── README.md
├── LICENSE
├── factor_f13_seat_ensemble_20d.parquet
├── 数据库.parquet
├── scripts/
│   ├── factor.py
│   ├── validate.py
│   ├── backtest.py
│   └── build_parquet.py
└── references/
    └── data_guide.md
```

## 说明

`scripts/factor.py` 默认读取外部 hermes-factor-lab 的 F13 组件明细或席位缓存，并在 skill 根目录生成开发因子 parquet。`scripts/build_parquet.py` 将开发因子转换为生产 15 列 `数据库.parquet`。
