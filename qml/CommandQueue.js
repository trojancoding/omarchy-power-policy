.pragma library

// Commands waiting for PolicyClient's running command to finish.
//
// A newer command of a kind supersedes an older one still waiting: clicking
// through profiles applies only the last one picked. Every reply carries the
// full status, so a status request waits only when nothing else does. The
// queue therefore never holds more than one command of each kind.
//
// Settings changes are partial, so two waiting `config update`s are merged
// rather than the older dropped: a toggle queued before a settings edit
// still lands.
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
      if (kind === "config") args = mergeConfig(pending, args)
      continue
    }
    kept.push(pending)
  }
  if (kind === "sync") args = display ? ["sync", "display"] : ["sync"]
  return kept.concat([args])
}

// Newer wins per setting, and per field within a power source. An update
// that is not a JSON object (which the command refuses anyway) is replaced.
function mergeConfig(older, newer) {
  var base, next
  try {
    base = JSON.parse(older[2])
    next = JSON.parse(newer[2])
  } catch (error) {
    return newer
  }
  if (!isObject(base) || !isObject(next)) return newer
  for (var key in next) {
    if (isObject(base[key]) && isObject(next[key])) {
      for (var field in next[key]) base[key][field] = next[key][field]
    } else {
      base[key] = next[key]
    }
  }
  return [newer[0], newer[1], JSON.stringify(base)]
}

function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value)
}
