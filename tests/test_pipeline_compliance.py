import importlib.util
import json
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "engine" / "qa" / "verify_pipeline_compliance.py"
spec = importlib.util.spec_from_file_location("verify_pipeline_compliance", MODULE_PATH)
assert spec is not None and spec.loader is not None
compliance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compliance)


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    src = Path("project/src")
    src.mkdir(parents=True)
    (src / "scene.tsx").write_text(
        "import { Title_SubwayTileSlam, UI_TerminalPromptKeystroke, "
        "SpatialWorldCamera, CursorClickPop, LaserSlashCut } from '@engine/primitives';",
        encoding="utf-8",
    )
    (src / "theme.ts").write_text("export const theme = getStylePack();", encoding="utf-8")
    return src.parent


@pytest.mark.parametrize("third_frame, passes", [(359, True), (360, False)])
def test_hook_window(project, capsys, third_frame, passes):
    scenes = [{"startFrame": frame} for frame in (0, 120, third_frame)]
    (project / "storyboard.json").write_text(json.dumps({"scenes": scenes}), encoding="utf-8")

    assert compliance.audit_project(str(project)) is passes
    assert ("[VIOLATION - WEAK HOOK]" in capsys.readouterr().out) is not passes


def test_missing_theme_and_banned_font_are_both_reported(project, capsys):
    (project / "src/theme.ts").unlink()
    (project / "src/title.ts").write_text("export const font = 'SF Pro';", encoding="utf-8")

    assert not compliance.audit_project(str(project))
    output = capsys.readouterr().out
    assert "[VIOLATION - THEME BYPASS]" in output
    assert "[VIOLATION - BANNED FONT] File title.ts" in output


def test_generated_files_do_not_trigger_font_violations(project):
    dist = project / "dist"
    dist.mkdir()
    (dist / "vendor.js").write_text("const font = 'SF Pro';", encoding="utf-8")

    assert compliance.audit_project(str(project))
