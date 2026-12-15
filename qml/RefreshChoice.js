.pragma library

// What the settings view's refresh dropdown shows for a stored refreshTarget.
//
// kind: "none" (null: Don't change), "highest", "rate" (an entry for an
// offered rate, hz = that rate) or "custom" (hz = the number to put in the
// field, or null when the stored value is not a number at all).
//
// Rates closer than this are the same mode, as in the Python adapter.
var SAME_RATE_HZ = 1.0

function choice(stored, modes, customMode) {
  var hz = targetHz(stored)
  if (customMode) return { kind: "custom", hz: hz }
  if (stored === null || stored === undefined) return { kind: "none", hz: null }
  if (stored === "highest") return { kind: "highest", hz: null }
  if (hz !== null) {
    var offered = closest(hz, modes)
    if (offered !== null && Math.abs(offered - hz) <= SAME_RATE_HZ) return { kind: "rate", hz: offered }
  }
  return { kind: "custom", hz: hz }
}

// The rate a typed number resolves to: the closest offered, a tie going to
// the lower rate (refresh.py's rule). null without an internal panel.
function resolve(hz, modes) {
  return closest(Number(hz), modes)
}

function targetHz(stored) {
  if (stored === "prefer60") return 60
  if (typeof stored === "number" && isFinite(stored)) return stored
  return null
}

function closest(hz, modes) {
  if (!Array.isArray(modes) || modes.length === 0 || !isFinite(hz)) return null
  var best = null
  for (var i = 0; i < modes.length; i++) {
    var rate = Number(modes[i])
    if (best === null) { best = rate; continue }
    var distance = Math.abs(rate - hz)
    var bestDistance = Math.abs(best - hz)
    if (distance < bestDistance || (distance === bestDistance && rate < best)) best = rate
  }
  return best
}
