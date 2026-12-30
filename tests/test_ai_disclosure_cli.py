import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "engine" / "skills" / "ai_disclosure" / "cli.py"
spec = importlib.util.spec_from_file_location("ai_disclosure", MODULE_PATH)
assert spec is not None and spec.loader is not None
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    video = tmp_path / "input.mp4"
    video.touch()
    output = tmp_path / "out.mp4"
    path = tmp_path / "disclosures.json"
    monkeypatch.setattr(sys, "argv", ["disclose", "-i", str(video), "-o", str(output), "-d", str(path)])
    return path


@pytest.mark.parametrize("generated", [True, False])
def test_disclosure_sidecar_and_metadata(manifest, monkeypatch, generated):
    data = cli.generate_template() if generated else []
    manifest.write_text(json.dumps(data), encoding="utf-8")
    run = Mock()
    run.return_value.returncode = 0
    monkeypatch.setattr(cli.subprocess, "run", run)

    with pytest.raises(SystemExit) as result:
        cli.main()

    assert result.value.code == 0
    sidecar = manifest.with_name("out.ai_disclosure.json")
    entries = json.loads(sidecar.read_text(encoding="utf-8"))["disclosures"]
    args = run.call_args.args[0]
    if generated:
        assert entries[0]["disclosureRequired"] is True
        assert f"ai_disclosure_0_source={entries[0]['source']}" in args
    else:
        assert entries == []
        assert "-metadata" not in args


@pytest.mark.parametrize("malformed", [False, True])
def test_missing_or_malformed_disclosures_stop_before_embedding(manifest, monkeypatch, capsys, malformed):
    if malformed:
        manifest.write_text('{"disclosures":', encoding="utf-8")
    embed = Mock()
    monkeypatch.setattr(cli, "embed_metadata", embed)

    with pytest.raises(SystemExit) as result:
        cli.main()

    assert result.value.code == 2
    assert str(manifest) in capsys.readouterr().err
    embed.assert_not_called()
