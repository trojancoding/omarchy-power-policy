pragma ComponentBehavior: Bound

import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "qml"

// Panel surface for the Power Policy plugin.
//
// The layout follows the design spec's UI section rather than mirroring the
// built-in battery panel: what this plugin *is* is a mapping from power state
// to profile, so the mapping gets its own section and stays visually separate
// from the "apply this right now" selector. The bottom section reports the
// values actually in effect, which is the only way to see that something else
// has taken a setting over.
//
// Every Text here pins `textFormat: Text.PlainText`. Qt defaults to AutoText,
// which promotes a string that looks like markup to rich text and lets it pull
// external resources; profile names and service messages come from an on-disk
// config this panel does not own. The shipped qs.Ui controls already pin it.
Panel {
  id: root
  moduleName: "trojancoding.power-policy"
  manageIpc: false

  property var anchorItem: null
  property var hostWidget: null
  property var client: null

  readonly property var info: root.client ? root.client.info : ({})
  readonly property color foreground: root.bar ? root.bar.foreground : Commons.Color.foreground
  readonly property color urgent: root.bar ? root.bar.urgent : Commons.Color.urgent
  readonly property string fontFamily: root.bar ? root.bar.fontFamily : Style.font.family

  readonly property bool onBattery: root.info.powerSource === "battery"
  readonly property string activeId: root.info.activeSelection ? String(root.info.activeSelection) : ""
  readonly property bool automaticApply: root.info.automaticApply === true
  readonly property bool refreshSupported: !!(root.info.capabilities && root.info.capabilities.internalRefreshRate)
  readonly property var actual: root.info.actual || ({})
  readonly property var mappings: root.info.mappings || ({})
  readonly property var profiles: (root.info.profiles instanceof Array) ? root.info.profiles : []

  // Profiles plus the synthetic hands-off entry, for the Apply-now selector.
  readonly property var options: {
    var out = []
    for (let i = 0; i < root.profiles.length; i++) {
      const profile = root.profiles[i] || {}
      out.push({
        value: String(profile.id),
        label: root.shorten(strings.profileName(profile)),
        icon: root.profileIcon(profile),
        tooltip: root.profileTooltip(profile)
      })
    }
    out.push({
      value: "system-default",
      label: strings.t("panel.system"),
      icon: "󰒓",
      tooltip: strings.t("panel.systemTooltip")
    })
    return out
  }

  readonly property string heroMeta: {
    var parts = [strings.powerSource(root.onBattery)]
    if (root.actual.powerProfile) parts.push(strings.powerProfile(root.actual.powerProfile))
    if (root.actual.refreshHz) parts.push(strings.hz(root.actual.refreshHz))
    return parts.join(" · ")
  }

  readonly property string errorText: {
    var report = root.info.lastReport || {}
    var errors = (report.errors instanceof Array) ? report.errors : []
    var shown = []
    for (let i = 0; i < errors.length; i++) shown.push(String(errors[i]))
    if (root.client && root.client.errorMessage !== "") shown.push(String(root.client.errorMessage))
    return shown.join("\n")
  }

  PolicyText { id: strings }
  readonly property var policyText: strings

  // The settings page replaces the body; the panel always opens on the main
  // view.
  property bool showingSettings: false

  // The keyboard cursor walks `cursorTargets`: the hero button, then the
  // Apply-now chips or the settings controls. -1 means no cursor yet.
  property int cursorIndex: -1
  readonly property var cursorTargets: {
    if (root.showingSettings) return ["back"].concat(settingsView.cursorKeys)
    var out = ["settings"]
    for (let i = 0; i < root.options.length; i++) out.push("chip:" + i)
    return out
  }
  readonly property string cursorKey: root.cursorIndex >= 0 && root.cursorIndex < root.cursorTargets.length
    ? root.cursorTargets[root.cursorIndex] : ""
  readonly property int chipCursor: root.cursorKey.indexOf("chip:") === 0 ? Number(root.cursorKey.slice(5)) : -1

  function shorten(name) {
    return name.length > 14 ? name.slice(0, 13) + "…" : name
  }

  function profileById(id) {
    for (let i = 0; i < root.profiles.length; i++)
      if (root.profiles[i] && String(root.profiles[i].id) === String(id)) return root.profiles[i]
    return null
  }

  // Same glyph vocabulary the first-party battery panel uses, so a profile the
  // user creates still gets a sensible icon.
  function profileIcon(profile) {
    var name = profile && profile.powerProfile ? String(profile.powerProfile) : ""
    if (name === "power-saver") return "󰌪"
    if (name === "balanced") return "󰊚"
    if (name === "performance") return "󰓅"
    return "󰂄"
  }

  // "power-saver · 60 Hz" — the rate it resolves to here, not the stored
  // "highest", which tells the user nothing.
  function profileSummary(profile) {
    if (!profile) return strings.t("profile.notConfigured")
    var parts = []
    if (profile.powerProfile) parts.push(strings.powerProfile(profile.powerProfile))
    if (profile.resolvedRefreshHz) parts.push(strings.hz(profile.resolvedRefreshHz))
    else if (profile.refreshTarget && !root.refreshSupported) parts.push(strings.t("profile.refreshUnavailable"))
    return parts.length > 0 ? parts.join(" · ") : strings.t("profile.changesNothing")
  }

  function profileTooltip(profile) {
    return strings.profileName(profile) + " — " + root.profileSummary(profile)
  }

  function selectedIndex() {
    for (let i = 0; i < root.options.length; i++)
      if (root.options[i].value === root.activeId) return i
    return -1
  }

  function moveCursor(delta) {
    if (root.cursorIndex < 0) {
      root.cursorIndex = root.showingSettings ? 1 : Math.max(1, root.selectedIndex() + 1)
      return
    }
    root.cursorIndex = Math.max(0, Math.min(root.cursorTargets.length - 1, root.cursorIndex + delta))
  }

  function activateCursor() {
    var key = root.cursorKey
    if (key === "settings") root.openSettings()
    else if (key === "back") root.closeSettings()
    else if (root.chipCursor >= 0) root.select(root.options[root.chipCursor].value)
    else if (key !== "") settingsView.activate(key)
  }

  function setCursor(key) {
    var index = root.cursorTargets.indexOf(key)
    if (index >= 0) root.cursorIndex = index
  }

  function openSettings() {
    root.showingSettings = true
    root.cursorIndex = 1
  }

  function closeSettings() {
    settingsView.reset()
    root.showingSettings = false
    root.cursorIndex = 0
    keyCatcher.forceActiveFocus()
  }

  function select(id) { if (root.client) root.client.useProfile(id) }
  function toggleAutomatic() { if (root.client) root.client.setAutomatic(!root.automaticApply) }

  function switchPanel(direction) {
    if (root.bar && typeof root.bar.switchPanelFrom === "function")
      return root.bar.switchPanelFrom(root.hostWidget || root, direction)
    return false
  }

  onOpenedChanged: {
    if (!root.opened) {
      settingsView.reset()
      root.showingSettings = false
      return
    }
    if (root.client) root.client.refresh()
    var selected = root.selectedIndex()
    root.cursorIndex = selected >= 0 ? selected + 1 : -1
  }

  // Automatic switches arrive through the service, but a power profile or
  // refresh rate changed elsewhere does not; keep an open panel current.
  Timer {
    interval: 5000
    running: root.opened
    repeat: true
    onTriggered: if (root.client) root.client.refresh()
  }

  KeyboardPanel {
    id: panel
    anchorItem: root.anchorItem
    owner: root.hostWidget || root
    bar: root.bar
    open: root.opened
    focusTarget: keyCatcher
    contentWidth: panel.fittedContentWidth(Style.space(440))
    contentHeight: panel.fittedContentHeight(panelContent.implicitHeight)

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      onCloseRequested: root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }
      // A dropdown or the rate field keeps the keys while it is in use.
      blocked: root.showingSettings && settingsView.capturing
      onMoveRequested: function(dx, dy) {
        // The settings page has nothing sideways, so Left/h goes back.
        if (root.showingSettings && dx < 0) root.closeSettings()
        else root.moveCursor(dx !== 0 ? dx : dy)
      }
      onActivateRequested: root.activateCursor()

      Column {
        id: panelContent
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        spacing: Style.space(14)

        // ---------- Hero: what is in effect right now ----------
        Item {
          id: header
          width: parent.width
          implicitHeight: hero.implicitHeight

          // PanelHero declares `id: root` internally, which shadows this file's
          // root inside the Component below — reach panel state via `header`.
          readonly property bool onBattery: root.onBattery
          readonly property color foreground: root.foreground
          readonly property string fontFamily: root.fontFamily
          readonly property bool showingSettings: root.showingSettings
          readonly property bool buttonHasCursor: root.cursorKey === "settings" || root.cursorKey === "back"
          readonly property string buttonTooltip: root.showingSettings ? strings.t("settings.back") : strings.t("panel.settings")
          function buttonClicked() { root.showingSettings ? root.closeSettings() : root.openSettings() }
          function buttonHovered() { root.setCursor(root.showingSettings ? "back" : "settings") }

          PanelHero {
            id: hero
            title: root.showingSettings ? strings.t("panel.settings") : "Power Policy"
            meta: root.heroMeta
            detail: root.automaticApply || root.showingSettings ? "" : strings.t("panel.manual")
            foreground: root.foreground
            fontFamily: root.fontFamily

            iconComponent: Component {
              Text {
                textFormat: Text.PlainText
                text: header.onBattery ? "󰁹" : "󰚥"
                color: header.foreground
                font.family: header.fontFamily
                font.pixelSize: Style.font.display
              }
            }

            trailingControl: Component {
              PanelActionButton {
                iconText: header.showingSettings ? (Commons.I18n.rightToLeft ? "→" : "←") : "󰒓"
                tooltipText: header.buttonTooltip
                hasCursor: header.buttonHasCursor
                foreground: header.foreground
                fontFamily: header.fontFamily
                onClicked: header.buttonClicked()
                onHovered: function(isHovered) { if (isHovered) header.buttonHovered() }
              }
            }
          }
        }

        // ---------- Settings: each power source's profile and rate ----------
        PanelSeparator {
          visible: root.showingSettings
          foreground: root.foreground
        }

        SettingsView {
          id: settingsView
          visible: root.showingSettings
          info: root.info
          strings: root.policyText
          client: root.client
          cursorKey: root.showingSettings ? root.cursorKey : ""
          foreground: root.foreground
          fontFamily: root.fontFamily
          onReleased: keyCatcher.forceActiveFocus()
          onHoveredTarget: function(key) { root.setCursor(key) }
        }

        // ---------- Main view: the switch, the mapping, Apply now, what is in effect ----------
        Column {
          width: parent.width
          visible: !root.showingSettings
          spacing: Style.space(14)

          // ---------- The automatic switch, explicitly labelled ----------
          PanelSeparator { foreground: root.foreground }

          Toggle {
            width: parent.width
            label: strings.t("panel.automatic")
            description: strings.t("panel.automaticDescription")
            checked: root.automaticApply
            foreground: root.foreground
            fontFamily: root.fontFamily
            onClicked: root.toggleAutomatic()
          }

          // ---------- The mapping: the thing this plugin is ----------
          PanelSeparator { foreground: root.foreground }

          Column {
            width: parent.width
            spacing: Style.space(4)

            PanelSectionHeader {
              text: strings.t("panel.mapping")
              foreground: root.foreground
              fontFamily: root.fontFamily
            }

            MappingRow {
              foreground: root.foreground
              fontFamily: root.fontFamily
              icon: "󰁹"
              title: root.profileById(root.mappings.onBattery)
                ? strings.profileName(root.profileById(root.mappings.onBattery)) : strings.powerSource(true)
              detail: root.profileSummary(root.profileById(root.mappings.onBattery))
              current: root.onBattery
            }

            MappingRow {
              foreground: root.foreground
              fontFamily: root.fontFamily
              icon: "󰚥"
              title: root.profileById(root.mappings.pluggedIn)
                ? strings.profileName(root.profileById(root.mappings.pluggedIn)) : strings.powerSource(false)
              detail: root.profileSummary(root.profileById(root.mappings.pluggedIn))
              current: !root.onBattery
            }
          }

          // ---------- Apply now, kept separate from the mapping ----------
          PanelSeparator { foreground: root.foreground }

          Column {
            width: parent.width
            spacing: Style.space(10)

            PanelSectionHeader {
              text: strings.t("panel.applyNow")
              foreground: root.foreground
              fontFamily: root.fontFamily
            }

            ButtonGroup {
              options: root.options
              value: root.activeId
              cursorIndex: root.chipCursor
              foreground: root.foreground
              fontFamily: root.fontFamily
              fontSize: Style.font.bodySmall
              // The panel's key catcher owns the cursor, so the group is not a
              // Tab stop of its own.
              focusable: false
              onChanged: function(value) { root.select(value) }
              onHovered: function(index, isHovered) { if (isHovered) root.cursorIndex = index + 1 }
            }
          }

          // ---------- What is actually in effect ----------
          PanelSeparator { foreground: root.foreground }

          Column {
            width: parent.width
            spacing: Style.space(2)

            StatusRow {
              foreground: root.foreground
              fontFamily: root.fontFamily
              label: strings.t("panel.powerProfile")
              value: root.actual.powerProfile ? strings.powerProfile(root.actual.powerProfile) : "—"
            }

            StatusRow {
              foreground: root.foreground
              fontFamily: root.fontFamily
              label: strings.t("panel.refreshRate")
              value: root.refreshSupported ? strings.hz(root.actual.refreshHz) : strings.t("panel.noInternalDisplay")
              dimmed: !root.refreshSupported
            }
          }
        }

        Text {
          width: parent.width
          visible: root.errorText !== ""
          textFormat: Text.PlainText
          text: root.errorText
          color: root.urgent
          font.family: root.fontFamily
          font.pixelSize: Style.font.bodySmall
          wrapMode: Text.WordWrap
        }
      }
    }
  }
}
