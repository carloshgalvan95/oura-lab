"""The Android shell stays on generated tokens and off secret file names."""

from __future__ import annotations

import importlib.util
import json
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


def test_launcher_icon_layers_are_the_generated_design_vectors() -> None:
    """The app drawables are byte copies of the design set, so the icon cannot drift."""
    design = ROOT / "design" / "icons" / "android"
    drawable = APP / "main" / "res" / "drawable"
    pairs = {
        "ic_launcher_background.xml": "ic_launcher_background_light.xml",
        "ic_launcher_foreground.xml": "ic_launcher_foreground_light.xml",
        "ic_launcher_monochrome.xml": "ic_launcher_monochrome.xml",
    }
    for name, source in pairs.items():
        assert (drawable / name).read_bytes() == (design / source).read_bytes()


def test_manifest_uses_an_adaptive_icon_with_a_monochrome_layer() -> None:
    """Both icon attributes point at adaptive icons that carry all three layers."""
    manifest = (APP / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
    assert 'android:icon="@mipmap/ic_launcher"' in manifest
    assert 'android:roundIcon="@mipmap/ic_launcher_round"' in manifest
    for name in ("ic_launcher", "ic_launcher_round"):
        icon = (APP / "main" / "res" / "mipmap-anydpi" / f"{name}.xml").read_text(encoding="utf-8")
        for layer in ("background", "foreground", "monochrome"):
            assert f"<{layer} android:drawable=" in icon


def _color_names(kotlin: str, owner: str) -> set[str]:
    block = re.search(rf"object {owner} \{{(.*?)\n\}}", kotlin, re.DOTALL)
    assert block is not None
    return set(re.findall(r"^\s+val (\w+) =", block.group(1), re.MULTILINE))


def test_every_light_color_has_a_dark_value_and_the_palette_maps_both() -> None:
    """The dark set is as complete as the light set, and the palette reads both the same way."""
    kotlin = GENERATED.read_text(encoding="utf-8")
    light = _color_names(kotlin, "OuraLabLightColors")
    dark = _color_names(kotlin, "OuraLabDarkColors")
    assert light == dark
    theme = (APP / "main" / "java" / "lab" / "oura" / "app" / "ui" / "OuraTheme.kt").read_text(
        encoding="utf-8"
    )
    used_light = set(re.findall(r"OuraLabLightColors\.(\w+)", theme))
    used_dark = set(re.findall(r"OuraLabDarkColors\.(\w+)", theme))
    assert used_light == used_dark
    assert used_dark <= dark


def test_window_background_follows_the_ground_token_in_both_themes() -> None:
    """The window paints the ground before Compose does, so a dark phone has no light flash."""
    tokens = json.loads(
        (ROOT / "design" / "tokens" / "design-tokens.json").read_text(encoding="utf-8")
    )
    res = APP / "main" / "res"
    for folder, theme in (("values", "light"), ("values-night", "dark")):
        colors = (res / folder / "colors.xml").read_text(encoding="utf-8")
        match = re.search(r'<color name="oura_ground">(#[0-9A-Fa-f]{6})</color>', colors)
        assert match is not None
        assert match.group(1).lower() == tokens["color"][theme]["ground"]["$value"]["hex"].lower()
        themes = (res / folder / "themes.xml").read_text(encoding="utf-8")
        assert "@color/oura_ground" in themes
        light_bars = "true" if theme == "light" else "false"
        assert f'name="android:windowLightStatusBar">{light_bars}<' in themes
        assert f'name="android:windowLightNavigationBar">{light_bars}<' in themes
