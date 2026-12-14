import QtQuick
import qs.Commons

// A label and the value in effect right now.
Item {
  id: row

  property string label: ""
  property string value: ""
  property bool dimmed: false
  property color foreground: "white"
  property string fontFamily: ""

  width: parent ? parent.width : 0
  implicitHeight: labelText.implicitHeight + Style.space(4)

  Text {
    id: labelText
    textFormat: Text.PlainText
    anchors.left: parent.left
    anchors.verticalCenter: parent.verticalCenter
    text: row.label
    color: row.foreground
    opacity: 0.6
    font.family: row.fontFamily
    font.pixelSize: Style.font.bodySmall
  }

  Text {
    textFormat: Text.PlainText
    anchors.left: labelText.right
    anchors.leftMargin: Style.space(8)
    anchors.right: parent.right
    anchors.verticalCenter: parent.verticalCenter
    horizontalAlignment: Text.AlignRight
    elide: Text.ElideRight
    text: row.value
    color: row.foreground
    opacity: row.dimmed ? 0.45 : 1.0
    font.family: row.fontFamily
    font.pixelSize: Style.font.bodySmall
  }
}
