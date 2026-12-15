# Power Policy

An Omarchy bar widget that switches your power profile and your laptop screen's
refresh rate when you plug in or unplug.

![Power Policy panel](preview.png)

| Power source | Power profile | Laptop screen |
| --- | --- | --- |
| On battery | power-saver | 60 Hz (or the closest rate it offers) |
| Plugged in | performance | Its highest refresh rate |

## Install

```bash
omarchy plugin add https://github.com/trojancoding/omarchy-power-policy --enable
```

That is all: switching starts right away, with no extra service to set up.

## Use

Click the battery icon in the bar to open the panel.

- **Apply automatically** applies the matching profile at sign-in
  and whenever you plug in or unplug.
- **Apply now** applies a profile immediately. It does not change the mapping, so
  the next plug or unplug follows the mapping again.
- **System** stops the plugin from changing anything until you pick a profile.
- **Settings** (the gear) sets the power profile and refresh rate for each
  power source. Pick a rate from the list, or choose **Custom…** and type one:
  the closest rate your screen offers at its current resolution is used, and
  the panel shows which one that is. A change to the profile in effect applies
  right away.

The bottom of the panel shows the values actually in effect.

Only the built-in laptop screen (eDP, LVDS or DSI) is touched, and only its
refresh rate. External monitors and screen resolution are never changed. If
Hyprland reloads or the laptop screen comes back after you undock, the plugin
sets the rate again, since the monitor config would otherwise put it back.

## Configure

Profiles live in `~/.config/omarchy/power-policy.json`. Until that file exists
the defaults above apply; changing anything in the panel saves it, or create it
yourself. The panel's Settings cover each power source's power profile and
refresh rate; edit the file to rename a profile or map a different one to each
power source:

```json
{
  "version": 1,
  "automaticApply": true,
  "mappings": { "onBattery": "on-battery", "pluggedIn": "plugged-in" },
  "profiles": [
    { "id": "on-battery", "name": "On battery", "powerProfile": "power-saver", "refreshTarget": "prefer60" },
    { "id": "plugged-in", "name": "Plugged in", "powerProfile": "performance", "refreshTarget": "highest" }
  ]
}
```

- `powerProfile`: any name `powerprofilesctl list` shows, or `null` to leave it alone.
- `refreshTarget`: `"highest"`, `"prefer60"`, a number such as `120`, or `null`.
  The closest rate your screen offers at its current resolution is used.

## Requirements

Everything ships with Omarchy: Hyprland, `power-profiles-daemon`, UPower and
Python 3. Nothing runs with elevated privileges, and nothing runs outside the
Omarchy shell: the plugin's own shell service listens for power and display
events and stops when the plugin is disabled or removed.

## Troubleshooting

Automatic switches are logged to the shell's journal:

```bash
journalctl --user -t omarchy-shell -g power-policy
```

The current state, as the panel sees it:

```bash
~/.config/omarchy/plugins/trojancoding.power-policy/bin/omarchy-power-policy status
```

If the panel shows "no internal display", Hyprland did not report exactly one
enabled built-in screen; the power profile still switches on its own.

## Remove

```bash
omarchy plugin remove trojancoding.power-policy
rm -f ~/.config/omarchy/power-policy.json   # optional: your profiles
```

## Contributing

Bug reports, fixes and translation corrections are welcome as issues and pull
requests.

### Run your copy

Install your clone in place of the published plugin, and follow its log:

```bash
omarchy plugin remove trojancoding.power-policy --yes
omarchy plugin add "file://$PWD" --enable --yes
journalctl --user -t omarchy-shell -f -g power-policy
```

`omarchy plugin add` installs the last commit, so commit before reinstalling.
After changing QML, run `omarchy-restart-shell`: a running shell can keep the
old QML until it restarts.

### Layout

```text
BarWidget.qml  Panel.qml  Service.qml   entry points: bar icon, panel, shell service
qml/           PolicyClient (command queue), PolicyText (translated text), panel rows,
               SettingsView / SourceSettings (the settings page), RefreshChoice.js
i18n/          the panel's text in each of Omarchy's 50 languages
bin/           omarchy-power-policy, the command the QML calls
src/omarchy_power_policy/
  cli.py         argument routing, JSON replies, exit codes
  commands.py    status, use, sync, config update
  settings.py    checking and applying a settings change from the panel
  policy.py      which profile applies, when, and applying it
  refresh.py     resolving "highest" / "prefer60" to an offered rate
  state.py       per-session state, shared under a lock
  config.py      the profiles file
  adapters/      powerprofilesctl, hyprctl and UPower, behind one facade
tests/         one test module per source module, shared fakes in fakes.py
```

### Before opening a pull request

```bash
uvx ruff check src tests
uvx ruff format src tests
uv run --no-project --with pytest python -m pytest
omarchy plugin validate .
```

CI runs the lint, the format check and the tests on Python 3.12 to 3.14 for
every pull request. For a visible change, add a screenshot of the panel
(`omarchy-shell shell summon trojancoding.power-policy '{}'` opens it).

The tests also hold the plugin to a few rules:

- **Python stays standard-library only**, so the plugin installs with nothing
  but Omarchy's own Python.
- **No system services and no privilege escalation.** The marketplace's scan
  reads shipped code and this README, and sends either to manual review, so
  the tests forbid even mentioning the commands.
- **Every QML `Text` sets `textFormat: Text.PlainText`**, because profile names
  come from a file the panel does not own.
- **A behavior change comes with a test.** Commands are tested end to end
  against the fake machine in `tests/fakes.py`.

### Translations

The panel follows the language picked under Setup > Region > Language. Each
`i18n/<code>.json` holds every string.

- **To fix a translation,** edit that language's file.
- **To add a string,** add it to `i18n/en.json` and to every other catalog,
  then read it in QML with `strings.t("key")`. If you cannot translate it into
  a language, say so in the pull request.
- The two power-state names must fit an Apply-now button (14 characters), the
  automatic toggle's label must fit on one line (32), and each settings
  dropdown choice must fit its dropdown (24).
- Messages from the Python command are diagnostics and stay in English.

## License

[MIT](LICENSE)
