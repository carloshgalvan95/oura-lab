"""The Android shell stays on generated tokens and off secret file names."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "android" / "app" / "src"
GENERATED = APP / "main" / "java" / "lab" / "oura" / "design" / "OuraLabTokens.kt"
HEX = re.compile(r"#[0-9A-Fa-f]{3,8}\b|0x[0-9A-Fa-f]{6,8}\b")
RAW_UNIT = re.compile(r"(?<![\w.])\d+(?:\.\d+)?\.(?:dp|sp)\b")


def _hook() -> ModuleType:
    path = ROOT / "scripts" / "check_forbidden_files.py"
    spec = importlib.util.spec_from_file_location("check_forbidden_files_android", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load check_forbidden_files")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_android_paths_are_allowed_and_token_json_stays_forbidden() -> None:
    """New Android paths pass the name guard. Token JSON names stay rejected."""
    hook = _hook()
    allowed = [
        "android/app/src/main/java/lab/oura/app/MainActivity.kt",
        "android/app/src/test/snapshots/phone_normal_light.png",
        "android/gradle/libs.versions.toml",
        "design/tokens/design-tokens.json",
    ]
    for path in allowed:
        assert hook.is_forbidden_path(path) is False
    assert hook.is_forbidden_path("tokens.json") is True
    assert hook.is_forbidden_path("android/tokens.json") is True
    assert hook.is_forbidden_path("tokens-backup.json") is True


def test_app_kotlin_has_no_hex_or_raw_dp_outside_generated_tokens() -> None:
    """A hand-typed color or dp/sp outside the generated token file fails."""
    assert GENERATED.is_file()
    offenders: list[str] = []
    for path in APP.rglob("*.kt"):
        if path.resolve() == GENERATED.resolve():
            continue
        text = path.read_text(encoding="utf-8")
        if HEX.search(text) or RAW_UNIT.search(text):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


def test_app_consent_version_matches_the_deployment_default() -> None:
    """A build that shows another text version than the stack default is rejected by the API."""
    from oura_lab_backend.config import EnvironmentConfig

    source = (APP / "main" / "java" / "lab" / "oura" / "app" / "live" / "ConsentText.kt").read_text(
        encoding="utf-8"
    )
    match = re.search(r'const val VERSION = "([^"]+)"', source)
    assert match is not None
    assert match.group(1) == EnvironmentConfig.__dataclass_fields__["consent_text_version"].default
