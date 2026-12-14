.pragma library

// Commands waiting for PolicyClient's running command to finish.
//
// A newer command of a kind supersedes an older one still waiting: clicking
// through profiles applies only the last one picked. Every reply carries the
// full status, so a status request waits only when nothing else does. The
// queue therefore never holds more than one command of each kind.
function enqueue(queue, args) {
  var kind = args[0]
  if (kind === "status") return queue.length > 0 ? queue : [args]

  // Merged syncs keep a display change either of them carried.
  var display = kind === "sync" && args[1] === "display"
  var kept = []
  for (var i = 0; i < queue.length; i++) {
    var pending = queue[i]
    if (pending[0] === "status") continue
    if (pending[0] === kind) {
      if (kind === "sync" && pending[1] === "display") display = true
      continue
    }
    kept.push(pending)
  }
  if (kind === "sync") args = display ? ["sync", "display"] : ["sync"]
  return kept.concat([args])
}
