import QtQuick
import qs.Commons as Commons

// The plugin's text in the language picked under Setup > Region > Language,
// from i18n/<code>.json. A language switch re-renders every binding that
// calls into this object.
Commons.Translations {
  id: root

  directory: Qt.resolvedUrl("../i18n")

  // Profiles seeded on first run keep these English names on disk. Show them
  // in the current language; a name the user wrote is shown as written.
  readonly property var seededNames: ({
    "on-battery": { name: "On battery", key: "source.onBattery" },
    "plugged-in": { name: "Plugged in", key: "source.pluggedIn" }
  })

  function profileName(profile) {
    if (!profile) return ""
    var name = String(profile.name)
    var seeded = root.seededNames[String(profile.id)]
    return seeded && seeded.name === name ? root.t(seeded.key) : name
  }

  function powerSource(onBattery) {
    return root.t(onBattery ? "source.onBattery" : "source.pluggedIn")
  }

  // powerprofilesctl's ids; one this plugin does not know is shown as is.
  function powerProfile(id) {
    var key = "power." + String(id)
    var text = root.t(key)
    return text === key ? String(id) : text
  }

  function hz(value) {
    if (value === undefined || value === null) return ""
    return Commons.I18n.formatNumber(Math.round(Number(value))) + " Hz"
  }

  // The bar tooltip: what is selected right now.
  function selection(info) {
    var selected = info ? info.activeSelection : null
    if (!selected) return "Power Policy"
    if (selected === "system-default") return root.t("panel.systemDefault")
    var profiles = (info.profiles instanceof Array) ? info.profiles : []
    for (let i = 0; i < profiles.length; i++)
      if (profiles[i] && String(profiles[i].id) === String(selected)) return root.profileName(profiles[i])
    return String(selected)
  }
}
