"""Tests for Marketplace and HACS packaging metadata."""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "periodic_todo"


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


def test_manifest_and_hacs_metadata() -> None:
    manifest = json.loads((INTEGRATION / "manifest.json").read_text())
    for key in (
        "domain",
        "name",
        "documentation",
        "issue_tracker",
        "codeowners",
        "version",
        "config_flow",
        "integration_type",
        "iot_class",
    ):
        assert key in manifest
    assert manifest["domain"] == "periodic_todo"
    assert manifest["name"] == "Periodic ToDo"
    assert manifest["codeowners"] == ["@aidan-lemay"]
    assert manifest["documentation"] == "https://github.com/aidan-lemay/PeriodicToDo"
    assert manifest["issue_tracker"] == (
        "https://github.com/aidan-lemay/PeriodicToDo/issues"
    )
    assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"])
    assert list(manifest) == sorted(manifest)

    hacs = json.loads((ROOT / "hacs.json").read_text())
    assert hacs["name"] == "Periodic ToDo"
    assert re.fullmatch(r"\d{4}\.\d+\.\d+", hacs["homeassistant"])
    assert list(hacs) == sorted(hacs)

    changelog = (ROOT / "CHANGELOG.md").read_text()
    assert f"## [{manifest['version']}]" in changelog


def test_brand_icon_assets_and_workflow() -> None:
    icon = INTEGRATION / "brand" / "icon.png"
    icon_at_2x = INTEGRATION / "brand" / "icon@2x.png"
    assert _png_size(icon) == (256, 256)
    assert _png_size(icon_at_2x) == (512, 512)

    workflow = (ROOT / ".github" / "workflows" / "validate.yml").read_text()
    assert "hacs/action@main" in workflow
    assert "home-assistant/actions/hassfest@master" in workflow
    assert (ROOT / "LICENSE").read_text().startswith("MIT License")
