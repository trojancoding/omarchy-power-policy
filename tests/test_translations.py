"""The panel follows the language picked under Setup > Region > Language."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
I18N = ROOT / "i18n"

# Every language Omarchy offers ($OMARCHY_PATH/default/i18n/locales.json).
LANGUAGES = [
    "en",
    "da",
    "ar",
    "fi",
    "fr",
    "el",
    "hu",
    "hi",
    "is",
    "ja",
    "ko",
    "es-MX",
    "fil",
    "pt",
    "sv",
    "tr",
    "vi",
    "ur",
    "bn",
    "ca",
    "si",
    "ta",
    "th",
    "uz",
    "it",
    "zh-CN",
    "pl",
    "lt",
    "ga",
    "nl",
    "no",
    "ru",
    "id",
    "de",
    "sw",
    "fa",
    "ms",
    "uk",
    "ro",
    "cs",
    "sr",
    "he",
    "bg",
    "sk",
    "hr",
    "sl",
    "zh-TW",
    "et",
    "lv",
    "pt-BR",
]

# Brand names and glyphs stay as they are.
BRAND = {"Power Policy"}
# Option values the QML sends or compares, never shows.
OPTION_VALUES = {"system-default", "none", "highest", "custom"}


def catalog(code):
    return json.loads((I18N / f"{code}.json").read_text(encoding="utf-8"))


def qml_sources():
    return {p.name: p.read_text() for p in [*ROOT.glob("*.qml"), *(ROOT / "qml").glob("*.qml")]}


def used_keys():
    """Every catalog key the QML names, including those it builds from a
    prefix ("power." + a powerprofilesctl id)."""
    source = "\n".join(qml_sources().values())
    literals = set(re.findall(r'"([a-z]+\.[A-Za-z-]+)"', source))
    prefixes = set(re.findall(r'"([a-z]+\.)" \+', source))
    return literals | {key for key in catalog("en") if key.startswith(tuple(prefixes))}


def test_every_language_omarchy_offers_has_a_catalog():
    shipped = {p.stem for p in I18N.glob("*.json")}

    assert shipped == set(LANGUAGES)


def test_each_catalog_is_flat_text_and_translates_every_string():
    english = catalog("en")
    for code in LANGUAGES:
        strings = catalog(code)
        assert set(strings) == set(english), code
        for key, value in strings.items():
            assert isinstance(value, str), (code, key)
            assert value.strip(), (code, key)


def test_section_headers_stay_upper_case_like_the_shells_own():
    for code in LANGUAGES:
        for key in ("panel.mapping", "panel.applyNow", "settings.onBattery", "settings.pluggedIn"):
            value = catalog(code)[key]
            assert value == value.upper(), (code, key)


def test_every_string_the_qml_looks_up_exists():
    source = "\n".join(qml_sources().values())
    looked_up = set(re.findall(r'\.t\("([^"]+)"\)', source))

    assert looked_up <= set(catalog("en"))


def test_the_catalog_carries_no_unused_strings():
    assert set(catalog("en")) <= used_keys()


def test_no_display_property_holds_untranslated_english():
    display = re.compile(
        r'\b(?:text|label|title|detail|description|tooltip|tooltipText|value):\s*"([^"]*)"'
    )
    for name, source in qml_sources().items():
        for literal in display.findall(source):
            if literal in BRAND or literal in OPTION_VALUES:
                continue
            assert not re.search(r"[A-Za-z]{2}", literal), (name, literal)


def test_a_seeded_profile_name_follows_the_language():
    """Profiles seeded on first run carry English names on disk; the panel
    shows those translated, and a name the user wrote as written."""
    from omarchy_power_policy.config import seed_config

    text = (ROOT / "qml" / "PolicyText.qml").read_text()
    for profile in seed_config().profiles:
        assert f'"{profile.id}"' in text
        assert f'"{profile.name}"' in text


def test_power_state_names_fit_an_apply_now_chip():
    """The panel shortens a chip label past 14 characters; the seeded profiles
    are named after the power states, so their names must fit whole."""
    limit = int(re.search(r"name\.length > (\d+)", (ROOT / "Panel.qml").read_text()).group(1))
    for code in LANGUAGES:
        for key in ("source.onBattery", "source.pluggedIn"):
            assert len(catalog(code)[key]) <= limit, (code, catalog(code)[key])


def test_the_automatic_toggle_label_fits_on_one_line():
    """The shell's Toggle does not wrap its label; the description does."""
    for code in LANGUAGES:
        assert len(catalog(code)["panel.automatic"]) <= 32, code


def test_dropdown_choices_fit_the_dropdown():
    """The shell's Dropdown elides; a choice cut short cannot be told apart."""
    for code in LANGUAGES:
        strings = catalog(code)
        keys = ["refresh.highest", "refresh.custom", "settings.dontChange"]
        keys += [key for key in strings if key.startswith("power.")]
        for key in keys:
            assert len(strings[key]) <= 24, (code, key, strings[key])


def test_custom_explanations_keep_their_placeholders():
    placeholders = {
        "refresh.customClosest": ("%1", "%2"),
        "refresh.customExact": ("%1",),
        "refresh.customLater": ("%1",),
    }
    for code in LANGUAGES:
        for key, needed in placeholders.items():
            for placeholder in needed:
                assert catalog(code)[key].count(placeholder) == 1, (code, key, placeholder)
