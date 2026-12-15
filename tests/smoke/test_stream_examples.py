"""Run the stream and trading examples without external services."""

import ast
import csv
import json
from pathlib import Path
import sys
from typing import Any
from unittest.mock import Mock

import pandas as pd
import pytest


DEMOS = Path(__file__).resolve().parents[2] / "examples/demos"
pytestmark = pytest.mark.smoke


async def run_cells(notebook: Path, stop: str = "") -> dict[str, Any]:
    """Execute checked-in code cells with shared notebook globals."""
    namespace: dict[str, Any] = {"__name__": "__main__"}
    for cell in json.loads(notebook.read_text())["cells"]:
        source = "".join(cell["source"])
        if stop and source.startswith(stop):
            break
        if cell["cell_type"] != "code" or "!pip" in source:
            continue
        code = compile(source, str(notebook), "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        result = eval(code, namespace)  # noqa: S307
        if result is not None:
            await result
    return namespace


async def test_bluesky_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Check one rejection and two intact prompt, timestamp and result pairs."""
    monkeypatch.chdir(tmp_path)
    ns = await run_cells(DEMOS / "llm/002_bluesky_websocket/bluesky-websocket.ipynb")
    assert ns["rejected"] == 1
    texts = ['Shares "rise", again\ntoday', "Shares fall"]
    assert ns["mock"].calls == texts
    with Path("replay.csv").open(newline="") as f:
        assert [(r["text"], r["time_stamp"], r["sentiment"]) for r in csv.DictReader(f)] == [
            (texts[0], "2025-01-01T12:00:00Z", "positive"),
            (texts[1], "2025-01-01T12:02:00Z", "negative"),
        ]


async def test_momentum_prices(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Check repeatable trades across both single-symbol column shapes."""
    monkeypatch.chdir(tmp_path)
    prices = pd.DataFrame(
        {"Close": [100, 110, 70, 150]}, index=pd.date_range("2025-01-01", periods=4)
    )
    provider = Mock()
    monkeypatch.setitem(sys.modules, "yfinance", provider)
    path = Path("trades.csv")
    notebook = DEMOS / "finance/001_momentum_signal/momentum-signal.ipynb"
    for multi in (False, True):
        data = prices.copy()
        if multi:
            data.columns = pd.MultiIndex.from_product([data.columns, ["^GSPC"]])
        provider.download.return_value = data
        path.write_text("previous")
        await run_cells(notebook, "### Visualize trades")
        assert path.read_text().splitlines() == [
            "timestamp,side,size,price,strength,count_buy,count_sell,source",
            "2025-01-01T00:00:00,buy,2,100.0000,strong,3,0,trade-aggregator",
            "2025-01-03T00:00:00,sell,2,70.0000,strong,0,3,trade-aggregator",
            "2025-01-04T00:00:00,buy,2,150.0000,strong,3,0,trade-aggregator",
        ]
