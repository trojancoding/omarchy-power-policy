import QtQuick
import Quickshell.Hyprland
import Quickshell.Services.UPower
import "qml"

// Automatic switching. The shell runs this while the plugin is enabled and
// tears it down when it is disabled or removed, so nothing outlives the plugin.
//
// It only says *when* to look: `sync` itself reads the power source and the
// session state and decides whether anything is due, so a shell reload that
// re-runs it changes nothing.
Item {
  id: root

  property var shell: null
  // Shared with the bar widget and panel, so a switch shows there at once.
  property alias client: policy
  property bool displayPending: false

  PolicyClient {
    id: policy
    onSynced: function(event) {
      if (!event || !event.reason) return
      var errors = (event.errors instanceof Array) ? event.errors : []
      if (errors.length > 0) console.warn("power-policy: " + event.message + " - " + errors.join("; "))
      else console.info("power-policy: " + event.message)
    }
  }

  function schedule(display) {
    if (display) root.displayPending = true
    settle.restart()
  }

  // Plugging in, resuming and undocking each arrive as a burst of events.
  Timer {
    id: settle
    interval: 1500
    onTriggered: {
      policy.sync(root.displayPending)
      root.displayPending = false
    }
  }

  Connections {
    target: UPower
    function onOnBatteryChanged() { root.schedule(false) }
  }

  // The internal panel coming back (undock, clamshell recovery) or a config
  // reload resets it to the rate in the monitor config.
  Connections {
    target: Hyprland
    function onRawEvent(event) {
      var name = event ? String(event.name) : ""
      if (name === "monitoradded" || name === "monitoraddedv2" || name === "configreloaded")
        root.schedule(true)
    }
  }

  Component.onCompleted: policy.sync(false)
}
