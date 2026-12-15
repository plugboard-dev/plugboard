"""Check setup in isolated notebook folders without keys or remote calls."""

import csv
import importlib
import json
from pathlib import Path
from pydoc import locate
import re
import shutil

import pytest

from plugboard.cli.process import _build_process, _read_yaml


pytestmark = pytest.mark.smoke
ROOT = Path(__file__).resolve().parents[2]
DEMOS = ROOT / "examples/demos"


def cells(stem: str) -> list[str]:
    """Read the named notebook's cells in execution order."""
    (notebook,) = DEMOS.rglob(f"{stem}.ipynb")
    return ["".join(cell["source"]) for cell in json.loads(notebook.read_text())["cells"]]


@pytest.mark.parametrize(
    "stem",
    ["simple-model", "llm-filtering", "production-line", "factory-simulation", "crusher_circuit"],
)
def test_checkout_setup(stem: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Follow the documented directory and check its local imports and fixtures."""
    intro, _, imports, *_ = cells(stem)
    folder = intro.split("%cd plugboard/")[1].splitlines()[0]
    shutil.copytree(ROOT / folder, tmp_path / folder)
    monkeypatch.chdir(tmp_path / folder)
    monkeypatch.syspath_prepend(str(Path.cwd()))
    assert Path(f"{stem}.ipynb").is_file()
    exec(imports, {})  # noqa: S102
    if stem in {"simple-model", "llm-filtering"}:
        expected = "value" if stem == "simple-model" else "temperature"
        with Path("input.csv").open() as stream:
            assert next(csv.DictReader(stream))[expected]
    elif stem == "crusher_circuit":
        assert importlib.import_module("crusher_circuit_components").FeedSource
    else:
        spec = _read_yaml(Path(f"{stem}.yaml"))
        _build_process(spec).validate()


def test_gemini_adapter() -> None:
    """Resolve the extra and class together when the optional provider is installed."""
    source = cells("rock-paper-scissors")
    assert "llama-index-llms-google-genai==0.12.1" in source[1]
    provider = pytest.importorskip("llama_index.llms.google_genai")
    from llama_index.core.llms import LLM

    (path,) = re.findall(r'llm="(llama_index.llms.google_genai.[^"]+)"', "".join(source))
    assert locate(path) is provider.GoogleGenAI
    assert issubclass(provider.GoogleGenAI, LLM)


def test_image_setup() -> None:
    """Check dependencies and import the local classifier without downloading weights."""
    source = cells("local-and-remote-image-processing")
    assert all(package in source[1] for package in ("plugboard[llm]", "torchvision", "pillow"))
    pytest.importorskip("torchvision")
    exec(source[2], {})  # noqa: S102
