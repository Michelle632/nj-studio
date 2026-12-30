import importlib.util
import sys
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import Mock, call

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "engine" / "skills" / "loudness_normalize" / "cli.py"
spec = importlib.util.spec_from_file_location("loudness_normalize", MODULE_PATH)
assert spec is not None and spec.loader is not None
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def test_normalization_uses_measured_values_and_checks_output(tmp_path, monkeypatch):
    source = tmp_path / "mix.wav"
    source.touch()
    output = tmp_path / "master.wav"
    measured = {"input_i": "-22.5", "input_tp": "-3.2"}
    measure = Mock(side_effect=[measured, {}])
    normalize = Mock(return_value=True)
    monkeypatch.setattr(cli, "measure_loudness", measure)
    monkeypatch.setattr(cli, "normalize_single", normalize)
    monkeypatch.setattr(sys, "argv", ["normalize", "-i", str(source), "-o", str(output)])

    with pytest.raises(SystemExit) as result:
        cli.main()

    assert result.value.code == 0
    normalize.assert_called_once_with(source, output, -14.0, -1.0, measured)
    assert measure.call_args_list == [call(source), call(output)]


def test_measurement_reads_loudnorm_json_after_diagnostics(monkeypatch, tmp_path):
    source = tmp_path / "mix.wav"
    run = Mock(return_value=CompletedProcess([], 0, stderr='summary\n{"input_i": "-20.2"}\n'))
    monkeypatch.setattr(cli, "run_ffmpeg", run)

    assert cli.measure_loudness(source) == {"input_i": "-20.2"}
    run.assert_called_once_with([
        "-i", str(source), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"
    ])


@pytest.mark.parametrize("flag", ["--input", "--dialogue"])
def test_missing_audio_stops_before_ffmpeg(flag, tmp_path, monkeypatch, capsys):
    missing = tmp_path / "missing.wav"
    output = tmp_path / "master.wav"
    run = Mock()
    monkeypatch.setattr(cli, "run_ffmpeg", run)
    monkeypatch.setattr(sys, "argv", ["normalize", flag, str(missing), "-o", str(output)])

    with pytest.raises(SystemExit) as result:
        cli.main()

    assert result.value.code == 2
    assert str(missing) in capsys.readouterr().err
    run.assert_not_called()
