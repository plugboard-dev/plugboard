"""Check numerical results in the feedback and industrial examples."""

import ast
import importlib
import json
import math
from pathlib import Path
from types import SimpleNamespace
import typing as _t
from unittest.mock import Mock

import pytest

from plugboard.cli.process import _build_process, _read_yaml
from plugboard.process import ProcessBuilder


EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
pytestmark = pytest.mark.smoke


@pytest.mark.parametrize("entrypoint", ["loop.py", "loop.yaml"])
async def test_loop_feedback(
    entrypoint: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first two outputs match the worked example for both entrypoints."""
    folder = EXAMPLES / "tutorials/002_complex_processes"
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(folder))
    components = importlib.import_module("components")
    draws = Mock(side_effect=[4, 3, 0, 2, 1])
    monkeypatch.setattr(components, "random", SimpleNamespace(uniform=draws))
    if entrypoint == "loop.py":
        await importlib.import_module("loop").main()
    else:
        async with _build_process(_read_yaml(folder / entrypoint)) as process:
            await process.run()
    output = (tmp_path / "cumulative-sum.txt").read_text()
    assert [float(value) for value in output.splitlines()] == [4, 5, 2.5, 3.25, 2.625]


async def _run_cells(notebook: Path, cells: list[int]) -> dict[str, _t.Any]:
    """Run selected definition, wiring and simulation cells in their original order."""
    namespace: dict[str, _t.Any] = {"__name__": "__main__"}
    contents = json.loads(notebook.read_text())["cells"]
    for number in cells:
        source = "".join(contents[number - 1]["source"])
        code = compile(source, f"{notebook}:{number}", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        result = eval(code, namespace)  # noqa: S307
        if result is not None:
            await result
    return namespace


async def test_crusher_baseline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Compare all 50 product distributions and both final size statistics."""
    folder = EXAMPLES / "demos/mining-minerals/001_crusher_circuit"
    monkeypatch.syspath_prepend(str(folder))
    ns = await _run_cells(folder / "crusher_circuit.ipynb", [3, 5, 7, 9, 11, 13, 15, 17, 22])
    inline = ns["process"].components["product"]
    async with ProcessBuilder.build(ns["process_spec"]) as rebuilt:
        await rebuilt.run()
    module = rebuilt.components["product"]
    assert len(inline.psd_history) == 50
    assert inline.psd_history == module.psd_history
    assert (inline.d80, inline.d50) == pytest.approx((12.058681, 9.123237))
    assert (module.d80, module.d50) == pytest.approx((inline.d80, inline.d50))


async def test_reduced_wastewater(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Check the reduced model's sample count, time grid and final three-day summary."""
    monkeypatch.chdir(tmp_path)
    notebook = EXAMPLES / "demos/process-control/001_bsm1_wastewater/bsm1-wastewater.ipynb"
    ns = await _run_cells(notebook, [4, 7, 10, 11, 13, 14, 16, 22, 24])
    assert len(ns["df"]) == 4032
    assert len(ns["final_window"]) == 864
    assert all(math.isfinite(value) for value in ns["df"]["effluent_cod"])
    # Small differences in the sinusoidal input accumulate over 4,032 feedback steps.
    # Compare the final three-day mean to the nearest thousandth.
    mean_cod = ns["final_window"]["effluent_cod"].mean()
    assert mean_cod == pytest.approx(1.191, abs=0.0005)


async def test_manufacturing_baselines(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check the printed unit cost and the single seeded factory history."""
    demos = EXAMPLES / "demos/fundamentals"
    line = demos / "002_production_line_optimisation/production-line.ipynb"
    production = await _run_cells(line, [3, 5, 7, 10, 12])
    assert round(production["final_cost"], 2) == 23.74

    factory = demos / "003_factory_simulation/factory-simulation.ipynb"
    monkeypatch.syspath_prepend(str(factory.parent))
    simulation = await _run_cells(factory, [3, 6, 10, 12])
    assert simulation["total_value"] == 14_790_000
