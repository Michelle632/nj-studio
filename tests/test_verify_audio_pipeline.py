import importlib.util
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "engine" / "audio" / "verify_audio_pipeline.py"
SHOWCASE = Path(r".\renders\batch1_qa\batch1_showcase.mp4")


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    spec = importlib.util.spec_from_file_location("verify_audio_pipeline", MODULE_PATH)
    assert spec is not None and spec.loader is not None
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)

    runner.generate_speech_like_wav = Mock()
    runner.generate_music_bed_wav = Mock()
    runner.subprocess = Mock()
    dialogue = Mock()
    dialogue.master_dialogue.return_value = {"integrated_lufs": -14, "true_peak_dbtp": -1}
    whisper = Mock()
    whisper.transcribe_audio_words.return_value = {"duration": 5, "total_words": 0, "filler_words_count": 0}
    mixer = Mock()
    mixer.mix_3tier_audio.return_value = {"duration": 5}
    monkeypatch.setitem(sys.modules, "master_dialogue", dialogue)
    monkeypatch.setitem(sys.modules, "transcribe_whisper", whisper)
    monkeypatch.setitem(sys.modules, "mix_and_duck", mixer)
    monkeypatch.setitem(sys.modules, "engine.media.prep_clips", Mock())
    return runner


def test_missing_showcase_stops_before_remux(pipeline, capsys):
    with pytest.raises(SystemExit) as exc:
        pipeline.main()

    assert exc.value.code == 1
    assert f"Showcase video not found: {SHOWCASE}" in capsys.readouterr().out
    sys.modules["engine.media.prep_clips"].remux_audio.assert_not_called()
    pipeline.subprocess.run.assert_not_called()


@pytest.mark.parametrize("code, error", [(0, ""), (2, "Dialogue loudness out of range")])
def test_final_master_qa(pipeline, capsys, code, error):
    SHOWCASE.parent.mkdir(parents=True, exist_ok=True)
    SHOWCASE.touch()
    pipeline.subprocess.run.return_value = Mock(returncode=code, stdout="QA report", stderr=error)

    with pytest.raises(SystemExit) as exc:
        pipeline.main()

    assert exc.value.code == code
    master = pipeline.QA_OUT_DIR / "batch2_showcase_master.mp4"
    sys.modules["engine.media.prep_clips"].remux_audio.assert_called_once_with(
        SHOWCASE, pipeline.QA_OUT_DIR / "master_audio.aac", master
    )
    command = pipeline.subprocess.run.call_args.args[0]
    assert command[command.index("--video") + 1] == str(master)
    assert command[command.index("--qa-dir") + 1] == str(pipeline.QA_OUT_DIR)
    output = capsys.readouterr()
    assert "QA report" in output.out
    assert output.err.strip() == error
    assert ("ALL GATES PASSED" in output.out) == (code == 0)
