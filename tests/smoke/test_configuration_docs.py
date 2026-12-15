"""Exercise the settings and SQLite examples from the configuration guide."""

from pathlib import Path
import re

import pytest

from tests.smoke.test_examples_smoke import run_example


@pytest.mark.smoke
def test_configuration_guide(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Run the documented scripts in fresh interpreters with a local .env file."""
    guide = (Path(__file__).resolve().parents[2] / "docs/usage/configuration.md").read_text()
    settings, inspect_job = re.findall(r"```python\n(.*?)```", guide, re.DOTALL)
    (tmp_path / "check_settings.py").write_text(settings)
    (tmp_path / "inspect_job.py").write_text(inspect_job)
    (tmp_path / ".env").write_text("PLUGBOARD_LOG_LEVEL=INFO\n")

    monkeypatch.delenv("PLUGBOARD_JOB_ID", raising=False)
    monkeypatch.delenv("PLUGBOARD_LOG_LEVEL", raising=False)
    assert run_example(["check_settings.py"], tmp_path).stdout.strip() == "WARNING"
    assert run_example(["inspect_job.py"], tmp_path).stdout.strip() == "baseline"
    monkeypatch.setenv("PLUGBOARD_LOG_LEVEL", "DEBUG")
    assert run_example(["check_settings.py"], tmp_path).stdout.strip() == "DEBUG"
