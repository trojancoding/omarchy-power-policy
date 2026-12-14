import QtQuick
import qs.Commons

// A power state and the profile it maps to. The row for the current power
// source is filled, so the panel shows which one is live at a glance.
Item {
  id: row

  property string icon: ""
  property string title: ""
  property string detail: ""
  property bool current: false
  property color foreground: "white"
  property string fontFamily: ""

  width: parent ? parent.width : 0
  implicitHeight: titleText.implicitHeight + Style.space(12)

  Rectangle {
    anchors.fill: parent
    visible: row.current
    radius: Style.cornerRadius
    color: Qt.rgba(row.foreground.r, row.foreground.g, row.foreground.b, 0.07)
  }

  Text {
    id: iconText
    textFormat: Text.PlainText
    anchors.left: parent.left
    anchors.leftMargin: Style.space(8)
    anchors.verticalCenter: parent.verticalCenter
    text: row.icon
    color: row.foreground
    opacity: row.current ? 1.0 : 0.5
    font.family: row.fontFamily
    font.pixelSize: Style.font.icon
  }

  Text {
    id: titleText
    textFormat: Text.PlainText
    anchors.left: iconText.right
    anchors.leftMargin: Style.space(10)
    anchors.verticalCenter: parent.verticalCenter
    text: row.title
    color: row.foreground
    opacity: row.current ? 1.0 : 0.75
    font.family: row.fontFamily
    font.pixelSize: Style.font.body
    font.bold: row.current
  }

  Text {
    textFormat: Text.PlainText
    anchors.left: titleText.right
    anchors.leftMargin: Style.space(10)
    anchors.right: parent.right
    anchors.rightMargin: Style.space(8)
    anchors.verticalCenter: parent.verticalCenter
    horizontalAlignment: Text.AlignRight
    elide: Text.ElideRight
    text: row.detail
    color: row.foreground
    opacity: 0.55
    font.family: row.fontFamily
    font.pixelSize: Style.font.bodySmall
  }
}
