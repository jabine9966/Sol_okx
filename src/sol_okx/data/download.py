"""Download 180 days of OKX SOL-USDT-SWAP public market data."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import yaml

from .okx_client import OKXPublicClient


def write_candles(path: Path, rows: list[list[str]]) -> None:
    columns = ["ts", "open", "high", "low", "close", "volume",
               "volume_currency", "volume_quote", "confirm"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/research.yaml")
    parser.add_argument("--days", type=int, default=None)
    parser.add_argument("--interval", action="append", default=None,
                        help="Optional interval override; can be repeated.")
    args = parser.parse_args()

    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    project = config["project"]
    data_cfg = config["data"]
    storage = config["storage"]
    days = args.days or int(project["lookback_days"])
    intervals = args.interval or data_cfg["candle_intervals"]
    out_dir = Path(storage["temporary_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    client = OKXPublicClient(
        base_url=data_cfg["base_url"],
        request_interval=data_cfg["request_interval_seconds"],
        timeout=data_cfg["timeout_seconds"],
        max_retries=data_cfg["max_retries"],
        backoff_seconds=data_cfg["backoff_seconds"],
    )
    inst_id = project["instrument_id"]
    manifest = {
        "instrument_id": inst_id,
        "days_requested": days,
        "intervals": {},
        "source": "OKX public REST API",
    }

    for interval in intervals:
        rows = client.fetch_history_candles(
            inst_id=inst_id,
            bar=interval,
            days=days,
            limit=int(data_cfg["page_limit"]),
        )
        if not rows:
            raise RuntimeError(f"No OKX candle data returned for {interval}")
        target = out_dir / f"{inst_id.replace('-', '_')}_{interval}.csv"
        write_candles(target, rows)
        manifest["intervals"][interval] = {
            "rows": len(rows),
            "first_ts": int(rows[0][0]),
            "last_ts": int(rows[-1][0]),
            "file": str(target),
        }
        print(f"{interval}: {len(rows)} complete candles -> {target}")

    if data_cfg.get("include_funding_history", True):
        funding = client.fetch_funding_history(inst_id=inst_id, days=days)
        if not funding:
            raise RuntimeError("No OKX historical funding data returned")
        funding_path = out_dir / "funding_history.json"
        funding_path.write_text(
            json.dumps(funding, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        manifest["funding"] = {
            "rows": len(funding),
            "first_funding_time": funding[0].get("fundingTime"),
            "last_funding_time": funding[-1].get("fundingTime"),
            "file": str(funding_path),
        }

    if data_cfg.get("include_mark_price_candles", True):
        mark_rows = client.fetch_history_mark_price_candles(
            inst_id=inst_id,
            bar=data_cfg["execution_interval"],
            days=days,
            limit=int(data_cfg["page_limit"]),
        )
        if not mark_rows:
            raise RuntimeError("No OKX mark-price history returned")
        mark_path = out_dir / f"{inst_id.replace('-', '_')}_mark_{data_cfg['execution_interval']}.csv"
        with mark_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["ts", "open", "high", "low", "close", "confirm"])
            writer.writerows(mark_rows)
        manifest["mark_price"] = {"rows": len(mark_rows), "file": str(mark_path)}

    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
