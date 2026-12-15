pragma ComponentBehavior: Bound

import QtQuick
import qs.Commons
import qs.Ui
import "RefreshChoice.js" as RefreshChoice

// One power source's settings: its power profile and refresh rate. Every
// change goes straight to `config update`; the command checks it, so nothing
// here has to be trusted.
//
// Custom mode is kept here rather than derived from the saved value: the open
// panel refreshes every 5 s, and a typed rate the screen happens to offer
// would otherwise snap the dropdown back to that rate's entry mid-edit.
Column {
  id: row

  required property string sourceKey      // "onBattery" or "pluggedIn"
  required property string header
  property var profile: null              // the status entry it is mapped to
  property var availablePowerProfiles: []
  property var modes: null                // the internal panel's rates, or null
  property var strings: null
  property var client: null
  property string cursorKey: ""           // the view's keyboard cursor
  property color foreground: "white"
  property string fontFamily: ""

  property bool customMode: false

  readonly property var storedPower: row.profile ? row.profile.powerProfile : null
  readonly property var storedRefresh: row.profile ? row.profile.refreshTarget : null
  readonly property var choice: RefreshChoice.choice(row.storedRefresh, row.modes, row.customMode)
  readonly property bool showsCustom: row.choice.kind === "custom"
  // Keyboard targets in order, for the view's cursor.
  readonly property var cursorKeys: row.showsCustom
    ? [row.sourceKey + ".power", row.sourceKey + ".refresh", row.sourceKey + ".rate"]
    : [row.sourceKey + ".power", row.sourceKey + ".refresh"]
  // While true, keys belong to a dropdown or the rate field, not the panel.
  readonly property bool capturing: powerDropdown.popupOpen || refreshDropdown.popupOpen || rateField.activeFocus

  signal released()
  signal hoveredTarget(string key)

  function activate(key) {
    if (key === row.sourceKey + ".power") powerDropdown.open()
    else if (key === row.sourceKey + ".refresh") refreshDropdown.open()
    else if (key === row.sourceKey + ".rate") rateField.forceActiveFocus()
  }

  function reset() {
    row.customMode = false
    saveTimer.stop()
  }

  function save(fields) {
    if (!row.client) return
    var update = {}
    update[row.sourceKey] = fields
    row.client.updateSettings(update)
  }

  readonly property var powerOptions: {
    var out = []
    var offered = (row.availablePowerProfiles instanceof Array) ? row.availablePowerProfiles : []
    for (let i = 0; i < offered.length; i++)
      out.push({ value: String(offered[i]), label: row.strings.powerProfile(offered[i]) })
    // A hand-written name the daemon does not offer still shows as itself.
    if (row.storedPower && offered.indexOf(row.storedPower) < 0)
      out.push({ value: String(row.storedPower), label: row.strings.powerProfile(row.storedPower) })
    out.push({ value: "none", label: row.strings.t("settings.dontChange") })
    return out
  }

  // Prefix of an offered rate's option value ("hz:165").
  readonly property string ratePrefix: "hz:"

  readonly property var refreshOptions: {
    var out = [{ value: "highest", label: row.strings.t("refresh.highest") }]
    var rates = (row.modes instanceof Array) ? row.modes : []
    for (let i = 0; i < rates.length; i++)
      out.push({ value: row.ratePrefix + rates[i], label: row.strings.hz(rates[i]) })
    out.push({ value: "custom", label: row.strings.t("refresh.custom") })
    out.push({ value: "none", label: row.strings.t("settings.dontChange") })
    return out
  }

  readonly property string refreshValue: {
    var kind = row.choice.kind
    return kind === "rate" ? row.ratePrefix + row.choice.hz : kind
  }

  function pickRefresh(value) {
    if (value === "custom") {
      if (row.customMode) return
      row.customMode = true
      const start = row.choice.hz !== null ? row.choice.hz
        : (row.profile && row.profile.resolvedRefreshHz ? row.profile.resolvedRefreshHz : 60)
      rateField.text = String(Math.round(start))
      return
    }
    row.customMode = false
    if (value === "none") row.save({ refreshTarget: null })
    else if (value === "highest") row.save({ refreshTarget: "highest" })
    else if (value.indexOf(row.ratePrefix) === 0) row.save({ refreshTarget: Number(value.slice(row.ratePrefix.length)) })
  }

  // The typed rate, or NaN while the field holds nothing usable.
  readonly property real typedHz: {
    var n = parseInt(rateField.text, 10)
    return n >= 1 && n <= 1000 ? n : NaN
  }

  // Enter and the focus leaving both finish an edit; send each rate once.
  property real sentHz: NaN
  onStoredRefreshChanged: row.sentHz = NaN

  function saveRate() {
    saveTimer.stop()
    if (isNaN(row.typedHz) || row.typedHz === row.storedRefresh || row.typedHz === row.sentHz) return
    row.sentHz = row.typedHz
    row.save({ refreshTarget: row.typedHz })
  }

  readonly property string explanation: {
    if (isNaN(row.typedHz)) return ""
    var typed = row.strings.hz(row.typedHz)
    var resolved = RefreshChoice.resolve(row.typedHz, row.modes)
    if (resolved === null) return row.strings.t("refresh.customLater").arg(typed)
    if (Math.abs(resolved - row.typedHz) <= 1) return row.strings.t("refresh.customExact").arg(row.strings.hz(resolved))
    return row.strings.t("refresh.customClosest").arg(typed).arg(row.strings.hz(resolved))
  }

  // Keep the field on the saved value while nobody is typing in it.
  function syncField() {
    if (row.showsCustom && !rateField.activeFocus && !saveTimer.running && row.choice.hz !== null)
      rateField.text = String(Math.round(row.choice.hz))
  }
  onChoiceChanged: row.syncField()
  Component.onCompleted: row.syncField()

  width: parent ? parent.width : 0
  spacing: Style.space(6)

  readonly property real controlWidth: Style.space(190)
  readonly property color dim: Qt.darker(row.foreground, 1.4)

  PanelSectionHeader {
    text: row.header
    foreground: row.foreground
    fontFamily: row.fontFamily
  }

  Item {
    width: parent.width
    implicitHeight: powerDropdown.implicitHeight

    Text {
      textFormat: Text.PlainText
      anchors.left: parent.left
      anchors.right: powerDropdown.left
      anchors.rightMargin: Style.space(10)
      anchors.verticalCenter: parent.verticalCenter
      text: row.strings.t("panel.powerProfile")
      color: row.foreground
      elide: Text.ElideRight
      font.family: row.fontFamily
      font.pixelSize: Style.font.body
    }

    Dropdown {
      id: powerDropdown
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      width: row.controlWidth
      showLabel: false
      options: row.powerOptions
      foreground: row.foreground
      fontFamily: row.fontFamily
      hasCursor: row.cursorKey === row.sourceKey + ".power"
      onHovered: function(isHovered) { if (isHovered) row.hoveredTarget(row.sourceKey + ".power") }
      onChanged: function(value) { row.save({ powerProfile: value === "none" ? null : value }) }
      onPopupOpenChanged: if (!popupOpen) row.released()

      // Picking an option assigns `value` directly, which would break a
      // plain binding to the saved value.
      Binding {
        target: powerDropdown
        property: "value"
        value: row.storedPower ? String(row.storedPower) : "none"
      }
    }
  }

  Item {
    width: parent.width
    implicitHeight: refreshDropdown.implicitHeight

    Text {
      textFormat: Text.PlainText
      anchors.left: parent.left
      anchors.right: refreshDropdown.left
      anchors.rightMargin: Style.space(10)
      anchors.verticalCenter: parent.verticalCenter
      text: row.strings.t("panel.refreshRate")
      color: row.foreground
      elide: Text.ElideRight
      font.family: row.fontFamily
      font.pixelSize: Style.font.body
    }

    Dropdown {
      id: refreshDropdown
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      width: row.controlWidth
      showLabel: false
      options: row.refreshOptions
      foreground: row.foreground
      fontFamily: row.fontFamily
      hasCursor: row.cursorKey === row.sourceKey + ".refresh"
      onHovered: function(isHovered) { if (isHovered) row.hoveredTarget(row.sourceKey + ".refresh") }
      onChanged: function(value) { row.pickRefresh(value) }
      onPopupOpenChanged: if (!popupOpen) row.released()

      Binding {
        target: refreshDropdown
        property: "value"
        value: row.refreshValue
      }
    }
  }

  Item {
    width: parent.width
    visible: row.showsCustom
    implicitHeight: rateField.implicitHeight

    Text {
      textFormat: Text.PlainText
      anchors.left: parent.left
      anchors.right: rateField.left
      anchors.rightMargin: Style.space(10)
      anchors.verticalCenter: parent.verticalCenter
      text: row.strings.t("refresh.typeRate")
      color: row.dim
      elide: Text.ElideRight
      font.family: row.fontFamily
      font.pixelSize: Style.font.bodySmall
    }

    TextField {
      id: rateField
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      width: Style.space(90)
      horizontalAlignment: TextInput.AlignRight
      foreground: row.foreground
      font.family: row.fontFamily
      hasCursor: row.cursorKey === row.sourceKey + ".rate"
      validator: IntValidator { bottom: 1; top: 1000 }
      inputMethodHints: Qt.ImhDigitsOnly
      onTextEdited: saveTimer.restart()
      onEditingFinished: row.saveRate()
      Keys.onReturnPressed: { row.saveRate(); row.released() }
      Keys.onEnterPressed: { row.saveRate(); row.released() }
      Keys.onEscapePressed: { row.saveRate(); row.released() }
      onHoveredChanged: if (hovered) row.hoveredTarget(row.sourceKey + ".rate")
    }
  }

  Text {
    width: parent.width
    visible: row.showsCustom && text !== ""
    textFormat: Text.PlainText
    text: row.explanation
    color: row.dim
    wrapMode: Text.WordWrap
    font.family: row.fontFamily
    font.pixelSize: Style.font.bodySmall
  }

  Timer {
    id: saveTimer
    interval: 600
    onTriggered: row.saveRate()
  }
}
