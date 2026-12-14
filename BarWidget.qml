import QtQuick
import qs.Ui
import "qml"

BarWidget {
  id: root
  moduleName: "trojancoding.power-policy"

  // The plugin's own service owns the client, so an automatic switch updates
  // the tooltip at once. A bar that offers no service access gets a local
  // client that refreshes when the panel opens.
  property var service: null
  readonly property var client: root.service ? root.service.client : fallbackClient
  onClientChanged: root.injectPanel()

  readonly property bool opened: panelLoader.item ? panelLoader.item.opened === true : false
  readonly property bool popoutSwitchClosing: panelLoader.item ? panelLoader.item.popoutSwitchClosing === true : false

  function open() { if (panelLoader.item) panelLoader.item.open() }
  function close() { if (panelLoader.item) panelLoader.item.close() }
  function toggle() { if (panelLoader.item) panelLoader.item.toggle() }
  function closeForPopoutSwitch() { if (panelLoader.item) panelLoader.item.closeForPopoutSwitch() }
  function injectPanel() {
    if (!panelLoader.item) return
    panelLoader.item.bar = root.bar
    panelLoader.item.anchorItem = button
    panelLoader.item.hostWidget = root
    panelLoader.item.client = root.client
  }

  // Services load asynchronously, so look again for a few seconds.
  function findService() {
    var shell = root.bar ? root.bar.shell : null
    if (shell && typeof shell.serviceFor === "function")
      root.service = shell.serviceFor("trojancoding.power-policy") || null
    return root.service !== null
  }
  property int serviceLookups: 0
  Timer {
    interval: 500
    repeat: true
    running: root.service === null && root.serviceLookups < 20
    onTriggered: {
      root.serviceLookups++
      if (!root.findService() && root.serviceLookups === 20) fallbackClient.refresh()
    }
  }

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  onBarChanged: { root.findService(); root.injectPanel() }

  PolicyClient { id: fallbackClient }
  PolicyText { id: strings }

  Loader {
    id: panelLoader
    active: true
    source: Qt.resolvedUrl("Panel.qml")
    visible: false
    onLoaded: {
      root.injectPanel()
      Qt.callLater(root.injectPanel)
    }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰂄"
    active: root.client.failed
    tooltipText: strings.selection(root.client.info)
    onPressed: function(buttonCode) {
      if (buttonCode === Qt.LeftButton) root.toggle()
    }
  }
}
