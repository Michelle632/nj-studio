import importlib.util
from pathlib import Path

import numpy as np
import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "engine" / "qa" / "pace_effort_scorer.py"
spec = importlib.util.spec_from_file_location("pace_effort_scorer", MODULE_PATH)
assert spec is not None and spec.loader is not None
scorer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scorer)


def score(monkeypatch, duration, frames):
    samples = [(t, np.full((8, 8), value, dtype=np.uint8)) for t, value in frames]
    monkeypatch.setattr(scorer, "_sample_video_frames", lambda path, sample_fps: (duration, samples))
    return scorer.score_pace_and_effort(Path("synthetic.mp4"))


@pytest.mark.parametrize("frames", [[], [(0, 0)]])
def test_too_few_frames(monkeypatch, frames):
    result = score(monkeypatch, 1.0, frames)
    assert not result["passed"]
    assert result["motion_score"] == 0
    assert "too few frames" in result["fix_list"][0]


@pytest.mark.parametrize("duration, expected_pct", [(1.79, 0.0), (1.8, 100.0)])
def test_trailing_flat_stretch_threshold(monkeypatch, duration, expected_pct):
    result = score(monkeypatch, duration, [(0, 0), (0.2, 0)])
    assert result["flat_stretch_pct"] == expected_pct
    assert not result["passed"]
    assert any("flat stretch" in fix for fix in result["fix_list"]) == (duration >= 1.8)


@pytest.mark.parametrize("second_cut, expected_count", [(0.49, 1), (0.50, 2)])
def test_cut_spacing_controls_cadence(monkeypatch, second_cut, expected_count):
    result = score(monkeypatch, 2.0, [(0, 0), (0.05, 255), (second_cut, 0)])
    assert result["big_moments_count"] == expected_count
    assert result["big_moments_per_s"] == expected_count / 2
    assert result["passed"] == (expected_count == 2)
