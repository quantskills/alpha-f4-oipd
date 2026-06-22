from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
ALPHA_DIR = SCRIPT_DIR.parent
PROJECT_ROOT = Path(os.environ.get("HERMES_FACTOR_LAB_ROOT", "/home/a666/workspace/hermes-factor-lab")).resolve()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from factors.f11_from_images import read_table  # noqa: E402
from factors.f12_institutional_concentration import normalize_f12_position_frame  # noqa: E402
from factors.f13_incremental import F13Incremental  # noqa: E402
from factors.f13_merged_concentration import F13MergedConcentration  # noqa: E402


FACTOR_ID = "F11_SEAT_ENSEMBLE_20d"
FACTOR_NAME = "席位集中度+增量ensemble-20d"
DATA_VERSION = "ens_dynamic_conc_v1"
DEFAULT_START = "2024-06-01"
DEFAULT_END = "2026-06-22"
DEFAULT_OUTPUT = ALPHA_DIR / "factor_f11_seat_ensemble_20d.parquet"
POSITION_CACHE_DIR = PROJECT_ROOT / "data" / "posi_cache_f12_institutional_concentration"
DEFAULT_COMPONENT_DETAIL = PROJECT_ROOT / "data" / "f13_inc_vs_old_detail.csv"
DEFAULT_SYMBOLS = [
    "IC",
    "PS",
    "SI",
    "IF",
    "LC",
    "AD",
    "AO",
    "JD",
    "AG",
    "CJ",
    "BR",
    "TS",
    "Y",
    "UR",
    "AU",
    "T",
    "PX",
    "V",
    "AP",
    "SP",
    "RS",
    "IH",
    "TF",
    "C",
    "PK",
    "PF",
    "M",
    "J",
    "LG",
    "PL",
    "TL",
    "TA",
    "NI",
    "I",
    "CS",
    "IM",
    "FU",
    "RB",
    "SF",
    "JM",
    "BU",
    "PB",
    "OP",
    "RU",
    "FG",
    "SS",
    "PR",
    "SR",
    "SM",
    "OI",
    "AL",
    "SA",
]
OUTPUT_COLUMNS = [
    "date",
    "symbol",
    "freq",
    "window",
    "factor_id",
    "factor_name",
    "factor_value",
    "score",
    "rank",
    "raw_signal",
    "signal",
    "confidence",
    "data_version",
    "conc_reversal_component",
    "inc_momentum_component",
    "conc_weight",
    "inc_weight",
    "signal_oi_accel",
    "signal_vol_gated",
    "signal_cs",
]


def parse_symbols(value: str | None) -> list[str]:
    if value and value.strip():
        return [item.strip().upper() for item in value.split(",") if item.strip()]
    return load_default_symbols()


def load_default_symbols() -> list[str]:
    comparison = PROJECT_ROOT / "data" / "f13_inc_vs_old_comparison.csv"
    if comparison.exists():
        table = pd.read_csv(comparison)
        selected = table[
            table["symbol"].ne("ALL")
            & table["variant"].eq("F13_INC_GATED")
            & table["horizon"].eq("20d")
        ].copy()
        if not selected.empty:
            selected = selected.sort_values(
                ["spearman_ic", "pearson_ic", "sharpe"],
                ascending=False,
            )
            symbols = selected["symbol"].dropna().astype(str).str.upper().head(52).tolist()
            if symbols:
                return symbols
    return list(DEFAULT_SYMBOLS)


def _latest_cache_file(symbol: str, start: str, end: str) -> Path | None:
    patterns = [
        f"rank_{symbol}_{start.replace('-', '')}_{end.replace('-', '')}_r20_*.parquet",
        f"rank_{symbol}_{start.replace('-', '')}_*_r20_*.parquet",
        f"rank_{symbol}_*_r20_*.parquet",
    ]
    candidates: list[Path] = []
    for pattern in patterns:
        candidates.extend(POSITION_CACHE_DIR.glob(pattern))
        if candidates:
            break
    return sorted(candidates, key=lambda path: path.stat().st_mtime, reverse=True)[0] if candidates else None


def load_position_data(
    input_posi_file: str = "",
    symbols: list[str] | None = None,
    start_date: str = DEFAULT_START,
    end_date: str = DEFAULT_END,
) -> pd.DataFrame:
    selected = symbols or load_default_symbols()
    if input_posi_file:
        frame = normalize_f12_position_frame(read_table(input_posi_file))
    else:
        frames: list[pd.DataFrame] = []
        missing: list[str] = []
        for symbol in selected:
            path = _latest_cache_file(symbol, start_date, end_date)
            if path is None:
                missing.append(symbol)
                continue
            normalized = normalize_f12_position_frame(pd.read_parquet(path), fallback_symbol=symbol)
            if not normalized.empty:
                frames.append(normalized)
        if missing:
            print(f"warning: missing position cache for symbols={missing}", file=sys.stderr)
        if not frames:
            raise FileNotFoundError("未找到席位持仓缓存，请传入 --input-posi-file")
        frame = pd.concat(frames, ignore_index=True, sort=False)

    out = normalize_f12_position_frame(frame)
    out["symbol"] = out["symbol"].astype(str).str.extract(r"^([A-Za-z]+)", expand=False).fillna(out["symbol"])
    out["symbol"] = out["symbol"].astype(str).str.upper()
    out["trade_date"] = pd.to_datetime(out["trade_date"], errors="coerce")
    out = out[out["symbol"].isin(selected)]
    out = out[out["trade_date"].between(pd.Timestamp(start_date), pd.Timestamp(end_date))]
    if out.empty:
        raise ValueError("席位持仓输入在指定品种和日期范围内为空")
    return out.sort_values(["symbol", "trade_date", "rank", "broker"]).reset_index(drop=True)


def _normalize_continuous(values: pd.Series) -> pd.Series:
    clean = pd.to_numeric(values, errors="coerce").replace([np.inf, -np.inf], np.nan)
    return np.tanh(clean.fillna(0.0) * 2.0)


def load_component_detail(path: str | Path = DEFAULT_COMPONENT_DETAIL) -> pd.DataFrame:
    component_path = Path(path)
    if not component_path.exists():
        raise FileNotFoundError(f"F11 组件明细不存在: {component_path}")
    return pd.read_csv(component_path)


def calculate_ensemble_from_components(
    components: pd.DataFrame,
    window: int = 20,
    symbols: list[str] | None = None,
    start_date: str = DEFAULT_START,
    end_date: str = DEFAULT_END,
) -> pd.DataFrame:
    required = {
        "symbol",
        "trade_date",
        "dominant_cr5",
        "control_quality",
        "f13_v3_raw",
        "f13_inc_raw",
        "change_consistency",
    }
    missing = required - set(components.columns)
    if missing:
        raise ValueError(f"F11 组件明细缺少字段: {sorted(missing)}")
    merged = components.copy()
    merged["symbol"] = merged["symbol"].astype(str).str.upper()
    merged["trade_date"] = pd.to_datetime(merged["trade_date"], errors="coerce")
    if symbols:
        merged = merged[merged["symbol"].isin(symbols)]
    merged = merged[merged["trade_date"].between(pd.Timestamp(start_date), pd.Timestamp(end_date))]
    if merged.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    control = pd.to_numeric(merged["control_quality"], errors="coerce").fillna(0.0).clip(0.0, 1.0)
    dominant_cr5 = pd.to_numeric(merged["dominant_cr5"], errors="coerce").fillna(0.0).clip(0.0, 1.0)
    merged["inc_weight"] = (0.30 + 0.45 * control + 0.25 * dominant_cr5).clip(0.20, 0.85)
    merged["conc_weight"] = 1.0 - merged["inc_weight"]
    merged["conc_reversal_component"] = -pd.to_numeric(merged["f13_v3_raw"], errors="coerce").fillna(0.0)
    merged["inc_momentum_component"] = pd.to_numeric(merged["f13_inc_raw"], errors="coerce").fillna(0.0)
    merged["raw_signal"] = (
        merged["conc_weight"] * merged["conc_reversal_component"]
        + merged["inc_weight"] * merged["inc_momentum_component"]
    )
    merged["signal"] = _normalize_continuous(merged["raw_signal"]).clip(-1.0, 1.0)
    merged["factor_value"] = merged["raw_signal"]
    merged["score"] = ((merged["signal"] + 1.0) * 50.0).clip(0.0, 100.0).round(6)
    merged["rank"] = pd.NA
    merged["confidence"] = (
        merged["signal"].abs()
        * (0.50 + 0.25 * control + 0.25 * pd.to_numeric(merged["change_consistency"], errors="coerce").fillna(0.0))
    ).clip(0.0, 1.0).round(6)
    merged["date"] = pd.to_datetime(merged["trade_date"]).dt.strftime("%Y-%m-%d")
    merged["freq"] = "daily"
    merged["window"] = int(window)
    merged["factor_id"] = FACTOR_ID
    merged["factor_name"] = FACTOR_NAME
    merged["data_version"] = DATA_VERSION
    merged["signal_oi_accel"] = np.nan
    merged["signal_vol_gated"] = np.nan
    merged["signal_cs"] = np.nan
    return merged[OUTPUT_COLUMNS].sort_values(["symbol", "date"]).reset_index(drop=True)


def calculate_factor(position_data: pd.DataFrame, window: int = 20) -> pd.DataFrame:
    v3 = F13MergedConcentration(quality_window=window).compute_factor(position_data)
    inc = F13Incremental(observation_window=window).compute_factor(position_data)
    if v3.empty or inc.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    merge_cols = ["symbol", "trade_date"]
    components = v3.merge(
        inc[
            [
                *merge_cols,
                "f13_inc_raw",
                "f13_inc_signal",
                "net_position_momentum",
                "change_consistency",
                "acceleration",
                "f13_inc_gated_signal",
            ]
        ],
        on=merge_cols,
        how="inner",
    ).sort_values(merge_cols)
    return calculate_ensemble_from_components(components, window=window)


def write_output(factor: pd.DataFrame, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.suffix.lower() == ".csv":
        factor.to_csv(output, index=False)
    else:
        factor.to_parquet(output, index=False)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="计算 F11 席位集中度+增量动态 ensemble 因子")
    parser.add_argument("--input-posi-file", default="", help="席位排名 CSV/parquet；默认读取本地 PandaAI 缓存")
    parser.add_argument("--symbols", default="", help="逗号分隔品种；默认取本地 20d 历史结果前 52 个")
    parser.add_argument("--start-date", default=DEFAULT_START)
    parser.add_argument("--end-date", default=DEFAULT_END)
    parser.add_argument("--window", type=int, default=20)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--component-detail", default=str(DEFAULT_COMPONENT_DETAIL), help="已有 F11 组件明细 CSV/parquet")
    parser.add_argument("--recompute", action="store_true", help="强制从席位数据重算 F11 V3 与 F11 incremental")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    symbols = parse_symbols(args.symbols)
    if args.recompute or args.input_posi_file:
        positions = load_position_data(args.input_posi_file, symbols, args.start_date, args.end_date)
        factor = calculate_factor(positions, window=args.window)
        source = "recomputed from position data through F11 modules"
    else:
        factor = calculate_ensemble_from_components(
            load_component_detail(args.component_detail),
            window=args.window,
            symbols=symbols,
            start_date=args.start_date,
            end_date=args.end_date,
        )
        source = str(args.component_detail)
    if factor.empty:
        raise RuntimeError("因子结果为空，请检查席位数据覆盖")
    output = Path(args.output)
    write_output(factor, output)
    summary: dict[str, Any] = {
        "factor_id": FACTOR_ID,
        "factor_name": FACTOR_NAME,
        "data_version": DATA_VERSION,
        "rows": int(len(factor)),
        "symbols": int(factor["symbol"].nunique()),
        "start": str(factor["date"].min()),
        "end": str(factor["date"].max()),
        "output": str(output),
        "symbol_universe": symbols,
        "source": source,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
