"""Contracts the plugin keeps to be installable with `omarchy plugin add` and
listable on the marketplace. They check wiring the Python tests cannot reach,
not the spelling of QML statements."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
PLUGIN_ID = MANIFEST["id"]


def qml(name):
    return (ROOT / name).read_text()


def test_the_plugin_id_is_namespaced_and_not_reserved():
    assert PLUGIN_ID == "trojancoding.power-policy"
    assert not PLUGIN_ID.startswith("omarchy.")


def test_the_manifest_has_every_field_the_marketplace_requires():
    for field in (
        "schemaVersion",
        "id",
        "name",
        "version",
        "kinds",
        "entryPoints",
        "author",
        "description",
        "license",
    ):
        assert MANIFEST.get(field), field


def test_each_kind_has_an_entry_point_that_exists():
    expected = {"bar-widget": "barWidget", "service": "service"}
    assert set(MANIFEST["kinds"]) == set(expected)
    for kind, key in expected.items():
        assert (ROOT / MANIFEST["entryPoints"][key]).is_file(), kind


def test_the_repository_root_has_what_a_listing_needs():
    for name in ("manifest.json", "README.md", "LICENSE", "preview.png"):
        assert (ROOT / name).is_file(), name


def test_the_plugin_folder_contains_no_symlinks():
    """`omarchy plugin validate` refuses a plugin containing any symlink."""
    links = [p for p in ROOT.rglob("*") if p.is_symlink() and ".git" not in p.parts]
    assert links == []


def test_nothing_installs_a_system_service_or_runs_systemctl():
    """Automatic switching lives in the shell's service; a systemd unit would
    outlive `omarchy plugin remove` and needs a manual security review."""
    # The marketplace baseline scans shipped code and the root README.
    shipped = [
        p
        for p in ROOT.rglob("*")
        if p.is_file()
        and p.suffix in {".py", ".qml", ".sh", ""}
        and not any(
            part.startswith(".") or part in {"tests", "__pycache__"}
            for part in p.relative_to(ROOT).parts
        )
    ]
    for path in [*shipped, ROOT / "README.md"]:
        text = path.read_text(errors="ignore")
        assert "systemctl" not in text, path
        assert "systemd-run" not in text, path


def test_widget_and_panel_use_the_manifest_id_as_module_name():
    for name in ("BarWidget.qml", "Panel.qml"):
        assert f'moduleName: "{PLUGIN_ID}"' in qml(name), name


def test_the_widget_finds_its_own_service_by_the_manifest_id():
    assert f'serviceFor("{PLUGIN_ID}")' in qml("BarWidget.qml")


def test_the_bar_widget_exposes_the_panel_lifecycle_the_shell_calls():
    widget = qml("BarWidget.qml")
    for method in ("open", "close", "toggle", "closeForPopoutSwitch"):
        assert f"function {method}()" in widget


def test_the_client_finds_its_executable_relative_to_itself():
    """A written-out plugins/<id>/ path breaks under another id or clone dir."""
    client = qml("qml/PolicyClient.qml")
    assert 'Qt.resolvedUrl("../bin/omarchy-power-policy")' in client
    assert "plugins/" not in client


def test_every_cli_command_the_qml_sends_exists():
    from omarchy_power_policy.cli import COMMANDS

    sent = set(re.findall(r'run\(\["([a-z]+)"', qml("qml/PolicyClient.qml")))
    assert sent
    assert sent <= set(COMMANDS)


def all_qml():
    return sorted(ROOT.glob("*.qml")) + sorted((ROOT / "qml").glob("*.qml"))


def test_no_text_element_can_render_untrusted_input_as_rich_text():
    """Profile names come from a config file the panel does not own, and Qt's
    default AutoText promotes markup-looking strings to rich text."""
    for path in all_qml():
        source = path.read_text()
        for match in re.finditer(r"\bText \{", source):
            block = source[match.start() : match.start() + 300]
            assert "textFormat: Text.PlainText" in block, path.name


def test_the_repository_ships_no_orphaned_qml():
    referenced = {
        "BarWidget.qml",
        "Panel.qml",
        "Service.qml",
        "qml/PolicyClient.qml",
        "qml/PolicyText.qml",
        "qml/MappingRow.qml",
        "qml/StatusRow.qml",
        "qml/SettingsView.qml",
        "qml/SourceSettings.qml",
    }
    present = {str(p.relative_to(ROOT)) for p in ROOT.glob("*.qml")}
    present |= {str(p.relative_to(ROOT)) for p in (ROOT / "qml").glob("*.qml")}
    assert present == referenced
