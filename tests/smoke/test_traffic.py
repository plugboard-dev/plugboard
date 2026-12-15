"""Run the paired traffic experiment offline."""

import ast
import json
from pathlib import Path
import typing as _t

import pytest


@pytest.mark.smoke
async def test_traffic_comparison() -> None:
    """Check the input trace, observation window and paired metrics without plotting."""
    notebook = (
        Path(__file__).resolve().parents[2]
        / "examples/demos/transport/001_traffic_simulation/traffic-simulation.ipynb"
    )
    namespace: dict[str, _t.Any] = {"__name__": "__main__"}
    for cell in json.loads(notebook.read_text())["cells"]:
        source = "".join(cell["source"])
        if cell["cell_type"] != "code" or "!pip" in source or "fig.show()" in source:
            continue
        code = compile(source, str(notebook), "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        result = eval(code, namespace)  # noqa: S307
        if result is not None:
            await result

    seeds = namespace["SEEDS"]
    assert len(set(seeds)) >= 3
    trace = namespace["arrival_trace"](seeds[0])
    assert trace == namespace["arrivals"]
    assert len(trace) == 600
    assert trace != namespace["arrival_trace"](seeds[1])
    for collector in [namespace["mc"], namespace["mc_wave"]]:
        assert [row["time"] for row in collector.queue_history] == list(range(600))
        arrivals = [row["time"] for row in collector.arrival_log if row["target_junction"] == "A"]
        assert arrivals == [i for i, arrival in enumerate(trace) if arrival]

    comparison = namespace["comparison"]
    assert list(zip(comparison.seed, comparison.offset_s, strict=True)) == [
        (seed, offset) for seed in seeds for offset in (0, 50)
    ]
    for row in comparison.itertuples():
        assert 0 < row.exits <= sum(namespace["arrival_trace"](row.seed))
        assert row.alerts >= 0
        assert row.mean_wait_b_s >= 0
