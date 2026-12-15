"""Check the last sample at the sinks of finite examples."""

import ast
import asyncio
import csv
import importlib
import inspect
import json
from pathlib import Path
from types import SimpleNamespace
import typing as _t
from unittest.mock import Mock

import pytest

from plugboard.component import Component
from plugboard.connector import AsyncioConnector
from plugboard.library import FileWriter
from plugboard.process import LocalProcess
from plugboard.schemas import ConnectorSpec


pytestmark = pytest.mark.smoke
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
HOT = "physics-models/001_hot_water_tank/hot-water-tank.ipynb"
QUAD = "physics-models/002_quadruple_tank/quadruple-tank.ipynb"
BUS = "transport/002_bus_terminal/bus-terminal.ipynb"


@pytest.fixture(autouse=True)
def short_poll(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check upstream completion frequently during event-driven shutdown."""
    monkeypatch.setattr(
        importlib.import_module("plugboard.component.component"), "IO_READ_TIMEOUT_SECONDS", 0.1
    )


async def simulate(path: str, cells: list[int]) -> SimpleNamespace:
    """Execute selected offline cells, skipping plots, installs and diagram generation."""
    notebook = EXAMPLES / "demos" / path
    sources = json.loads(notebook.read_text())["cells"]
    namespace: dict[str, _t.Any] = {"__name__": "__main__"}
    for index in cells:
        source = "".join(sources[index]["source"]).split("# Visualize the process wiring")[0]
        source = "\n".join(
            line
            for line in source.splitlines()
            if not line.startswith(("import plotly", "from plotly", "from plugboard.diagram"))
        )
        code = compile(source, path, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        result = eval(code, namespace)  # noqa: S307
        if inspect.isawaitable(result):
            await asyncio.wait_for(result, timeout=60)
    return SimpleNamespace(**namespace)


async def collect(source: Component, field: str, path: Path) -> list[float]:
    """Collect one source field through the real connector and file writer."""
    sink = FileWriter(name="sink", path=str(path), field_names=["value"])
    connector = AsyncioConnector(
        spec=ConnectorSpec(source=f"{source.name}.{field}", target="sink.value")
    )
    async with LocalProcess(components=[source, sink], connectors=[connector]) as process:
        await asyncio.wait_for(process.run(), timeout=10)
    with path.open() as stream:
        return [float(row["value"]) for row in csv.DictReader(stream)]


@pytest.mark.parametrize("count", [1, 4])
async def test_source_sequences(count: int, tmp_path: Path) -> None:
    """Check each time origin and include a setpoint change on the final step."""
    hot = await simulate(HOT, [2, 7])
    quad = await simulate(QUAD, [3, 5, 11])
    bus = await simulate(BUS, [3, 5, 7, 13])
    constant = hot.Constant(name="constant", value=60, n_iterations=count)
    generator = quad.SetpointGenerator(
        name="generator", h1_base=3, h1_step_time=count - 1, n_steps=count
    )
    clock = bus.SimClock(name="clock", total_ticks=count)
    assert await collect(constant, "value", tmp_path / "hot.csv") == [60] * count
    assert await collect(generator, "sp_h1", tmp_path / "quad.csv") == [3] * (count - 1) + [5]
    assert await collect(clock, "tick", tmp_path / "bus.csv") == list(range(1, count + 1))


async def test_tank_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify all three simulation files, excluding their headers."""
    monkeypatch.chdir(tmp_path)
    await simulate(HOT, [2, 3, 4, 5, 7, 8, 10, 12])
    await simulate(QUAD, [3, 5, 7, 9, 11, 12, 14, 17, 26])
    for name, count in [
        ("temperature", 1440),
        ("quadruple_tank_mp", 600),
        ("quadruple_tank_nmp", 600),
    ]:
        with Path(f"{name}.csv").open() as stream:
            assert len(list(csv.DictReader(stream))) == count


async def test_bus_runs() -> None:
    """Every bus records every clock tick with and without dispatch control."""
    bus = await simulate(BUS, [3, 5, 7, 9, 11, 13, 15, 18, 20])
    for vehicle in bus.buses_nc + bus.buses_ctrl:
        assert [record["tick"] for record in vehicle.trajectory] == list(
            range(1, bus.TOTAL_TICKS + 1)
        )


@pytest.mark.parametrize("count", [1, 4])
async def test_last_draw_triggers_event(
    count: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Force only the last random sample over the high threshold."""
    monkeypatch.syspath_prepend(str(EXAMPLES / "tutorials/005_events"))
    events = importlib.import_module("hello_events")
    monkeypatch.chdir(tmp_path)
    source = events.Random(name="random-generator", iters=count)
    source._rng.random = Mock(side_effect=[0.5] * (count - 1) + [0.99])
    monkeypatch.setattr(events, "Random", Mock(return_value=source))
    await asyncio.wait_for(events.main(), timeout=10)
    with Path("high.csv").open() as stream:
        assert list(csv.DictReader(stream)) == [{"value": "0.99"}]
