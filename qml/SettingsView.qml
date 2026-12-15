pragma ComponentBehavior: Bound

import QtQuick
import qs.Commons
import qs.Ui

// The settings page: each power source's power profile and refresh rate.
// The panel owns the hero (title, Back) and the keyboard; this view lists
// its cursor targets and opens the one the cursor activates.
Column {
  id: view

  property var info: ({})
  property var strings: null
  property var client: null
  property string cursorKey: ""
  property color foreground: "white"
  property string fontFamily: ""

  readonly property var mappings: view.info.mappings || ({})
  readonly property var profiles: (view.info.profiles instanceof Array) ? view.info.profiles : []
  readonly property var available: (view.info.availablePowerProfiles instanceof Array) ? view.info.availablePowerProfiles : []
  readonly property var modes: (view.info.internalModes instanceof Array) ? view.info.internalModes : null

  readonly property var cursorKeys: battery.cursorKeys.concat(plugged.cursorKeys)
  readonly property bool capturing: battery.capturing || plugged.capturing

  signal released()
  signal hoveredTarget(string key)

  function profileById(id) {
    for (let i = 0; i < view.profiles.length; i++)
      if (view.profiles[i] && String(view.profiles[i].id) === String(id)) return view.profiles[i]
    return null
  }

  function activate(key) {
    battery.activate(key)
    plugged.activate(key)
  }

  function reset() {
    battery.reset()
    plugged.reset()
  }

  width: parent ? parent.width : 0
  spacing: Style.space(14)

  SourceSettings {
    id: battery
    sourceKey: "onBattery"
    header: view.strings.t("settings.onBattery")
    profile: view.profileById(view.mappings.onBattery)
    availablePowerProfiles: view.available
    modes: view.modes
    strings: view.strings
    client: view.client
    cursorKey: view.cursorKey
    foreground: view.foreground
    fontFamily: view.fontFamily
    onReleased: view.released()
    onHoveredTarget: function(key) { view.hoveredTarget(key) }
  }

  PanelSeparator { foreground: view.foreground }

  SourceSettings {
    id: plugged
    sourceKey: "pluggedIn"
    header: view.strings.t("settings.pluggedIn")
    profile: view.profileById(view.mappings.pluggedIn)
    availablePowerProfiles: view.available
    modes: view.modes
    strings: view.strings
    client: view.client
    cursorKey: view.cursorKey
    foreground: view.foreground
    fontFamily: view.fontFamily
    onReleased: view.released()
    onHoveredTarget: function(key) { view.hoveredTarget(key) }
  }
}
