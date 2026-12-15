import QtQuick
import Quickshell.Io
import "CommandQueue.js" as CommandQueue

// Command channel to bin/omarchy-power-policy. Each reply is the full status,
// which becomes `info`.
//
// Calls are queued: a Quickshell Process ignores `running = true` while it is
// already running, so a click that landed during a refresh was dropped.
// CommandQueue keeps only the newest command of each kind waiting.
QtObject {
  id: root

  property var info: ({})
  property string errorMessage: ""
  property bool busy: false
  property var queue: []

  // A `sync` reply's event, for the service to log.
  signal synced(var event)

  // Resolved from this file's location, so any plugin id or clone dir works.
  readonly property string commandPath: Qt.resolvedUrl("../bin/omarchy-power-policy")
    .toString().replace(/^file:\/\//, "")

  readonly property bool failed: !!(root.info.lastReport && root.info.lastReport.errors
    && root.info.lastReport.errors.length > 0)

  function refresh() { run(["status"]) }
  function useProfile(id) { run(["use", String(id)]) }
  function setAutomatic(enabled) { updateSettings({ automaticApply: !!enabled }) }
  // A partial settings change; waiting ones are merged by CommandQueue.
  function updateSettings(patch) { run(["config", "update", JSON.stringify(patch)]) }
  function sync(display) { run(display ? ["sync", "display"] : ["sync"]) }

  function run(args) {
    root.queue = CommandQueue.enqueue(root.queue, args)
    root.pump()
  }

  function pump() {
    if (root.busy || root.queue.length === 0) return
    var args = root.queue[0]
    root.queue = root.queue.slice(1)
    root.busy = true
    command.command = [root.commandPath].concat(args)
    command.running = true
  }

  function receive(text) {
    var reply
    try { reply = JSON.parse(text) } catch (error) {
      root.errorMessage = "Power Policy returned invalid data"
      return
    }
    // A refused command replies with only a message; keep the last status.
    if (!(reply.profiles instanceof Array)) {
      root.errorMessage = String(reply.message || "Power Policy command failed")
      return
    }
    root.errorMessage = ""
    root.info = reply
    if (reply.sync) root.synced(reply.sync)
  }

  property var command: Process {
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.receive(text)
    }
    // `running` flips false on exit. Pumping is deferred so this reply has
    // been parsed before the next command starts.
    onRunningChanged: {
      if (running) return
      root.busy = false
      Qt.callLater(root.pump)
    }
  }
}
