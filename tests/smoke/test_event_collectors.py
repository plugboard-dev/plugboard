"""Check event routing without relying on process scheduling."""

import importlib
from pathlib import Path

import pytest

from plugboard.events import Event


@pytest.mark.smoke
@pytest.mark.parametrize("kind, boundary, second", [("High", 0.8, 0.9), ("Low", 0.2, 0.1)])
async def test_collector_keeps_latest_event(
    kind: str, boundary: float, second: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Include the threshold itself and consume two events before sampling once."""
    folder = Path(__file__).resolve().parents[2] / "examples/tutorials/005_events"
    monkeypatch.syspath_prepend(str(folder))
    events = importlib.import_module("hello_events")
    detector = events.FindHighLowValues(name="detector")
    collector = getattr(events, f"Collect{kind}")(name="collector")
    queued: list[Event] = []
    monkeypatch.setattr(detector.io, "queue_event", queued.append)
    for draw in [boundary, 0.5, second]:
        detector.value = draw
        await detector._step()
    assert len(queued) == 2
    for event, expected in zip(queued, [boundary, second], strict=True):
        await collector._handle_event(event)
        assert collector.latest_event.value == expected
    await collector._step()
    assert collector.value == second
