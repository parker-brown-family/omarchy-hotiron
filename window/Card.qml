import QtQuick

// One page on the belt. The open one stands taller and runs into the page below.
Item {
  id: slot
  required property var modelData
  required property int index
  property var win
  readonly property bool on: modelData.id === win.now
  readonly property bool lit: on && win.at === "belt"
  readonly property bool small: win.folded
  readonly property string status: modelData.status === "done" ? "done" : modelData.status === "sent" ? "in flight" : modelData.status === "later" ? "pinned" : modelData.held ? "not delivered" : modelData.opened ? "opened" : "new"
  z: on ? 1 : 0
  // What Terminal Delight says the agent that made the page is doing, asked only while this card is on screen.
  // Null when it can't say, and then the card shows nothing about it.
  property var agent: modelData.agent_state || null
  property real heard: Date.now()
  Timer {
    interval: 5000; repeat: true; triggeredOnStart: true
    running: !!slot.modelData.delight && slot.visible
    onTriggered: slot.win.request("POST", "act", { do: "doing", id: slot.modelData.id }, function(r) { if (!slot) return; slot.agent = r && r.agent ? r.agent : null; slot.heard = Date.now() })  // a card drawn again since is gone
  }
  function span(ms) {
    var s = Math.max(0, Math.round(ms / 1000))
    return s < 60 ? s + " s" : s < 5400 ? Math.round(s / 60) + " min" : s < 129600 ? Math.round(s / 3600) + " h" : Math.round(s / 86400) + (s < 172800 ? " day" : " days")
  }
  function clock(ms) {
    var d = new Date(ms)
    return Date.now() - ms < 20 * 3600000 ? Qt.formatTime(d, "HH:mm") : Qt.formatDate(d, "d MMM")
  }
  readonly property var words: ({ working: "working", blocked: "waiting for you", error: "stopped on an error", done: "done", idle: "idle", resting: "resting", asleep: "asleep", gone: "gone", unknown: "" })
  // One quiet line: "working · Bash · 3 min", "asleep 5 days", "resting since 14:02".
  // The agent strip across the card's top edge: "working · 3 min", "asleep 5 days", "resting · 14:02". The tool, the
  // model and the rest wait in the tooltip, so the words fit beside the context. Only a quiet lamp while nothing is known.
  readonly property string doing: {
    var a = agent, now = heard
    if (!a || !words[a.state]) return ""
    if (a.state === "working") return "working" + (a.since_ms ? " · " + span(now - a.since_ms) : "")
    if (a.state === "asleep") return "asleep" + (a.since_ms ? " " + span(now - a.since_ms) : "")
    if (a.state === "resting") return "resting" + (a.since_ms ? " · " + clock(a.since_ms) : "")
    if (a.state === "idle" || a.state === "done") return words[a.state] + (a.last_call_ms ? " · " + clock(a.last_call_ms) : "")
    return words[a.state]
  }
  readonly property bool busy: !!agent && (agent.state === "working" || agent.state === "blocked")
  function tokens(n) { return n >= 1000000 ? (n / 1000000).toFixed(n < 10000000 ? 1 : 0) + "M tokens" : n >= 1000 ? Math.round(n / 1000) + "k tokens" : n + " tokens" }
  // The tooltip's rows for the agent: only what Terminal Delight knew.
  readonly property var agentRows: {
    var a = agent, now = heard, rows = []
    // Every card would say this at once, so it is only here and not on the strip.
    if (a && a.state === "off") return [["Agent", "Terminal Delight keeps its agents from Hotiron. Turn on Notes from Hotiron in its Settings, under Sharing & access."]]
    if (!a || !words[a.state]) return rows
    rows.push(["Agent", words[a.state] + (a.state === "working" && a.tool ? ", " + a.tool : "")])
    if (a.since_ms) rows.push(["Since", clock(a.since_ms) + ", " + span(now - a.since_ms) + " ago"])
    if (a.started_ms) rows.push(["Running for", span(now - a.started_ms) + ", since " + clock(a.started_ms)])
    if (a.last_call_ms && !a.since_ms) rows.push(["Last heard", clock(a.last_call_ms)])
    if (a.model) rows.push(["Model", [a.model, a.effort].filter(Boolean).join(" ") + (a.program ? " · " + a.program.charAt(0) + a.program.slice(1).toLowerCase() : "")])
    if (typeof a.tokens === "number") rows.push(["Context", tokens(a.tokens)])
    return rows
  }
  readonly property bool tipBeside: win.wide
  Rectangle {
    id: box
    y: win.wide ? 0 : win.glowRoom + (slot.on ? 0 : 4)
    width: parent.width; height: win.wide ? slot.height : slot.height - win.glowRoom - (slot.on ? 0 : 8)
    radius: 6
    color: slot.on ? win.paneFill : win.cardFill
    readonly property color own: win.colourOf(slot.modelData, over.hovered)
    border { width: slot.on ? 0 : 1; color: over.hovered ? own : win.mix(win.cardFill, own, 0.62) }  // the open one is held by the line
    opacity: slot.on || over.hovered ? 1 : win.at === "belt" ? 0.9 : 0.8
    Behavior on opacity { NumberAnimation { duration: 160 } }
    // Square at the foot, so the open card has no edge against the page's own row.
    Rectangle { visible: slot.on && !win.wide; anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: parent.border.width; rightMargin: parent.border.width } height: 8; color: win.paneFill }
    // The agent strip, along the top edge: the foot stays clear, so the open card runs straight into its page.
    Rectangle {
      id: strip
      visible: !slot.small
      x: box.border.width; y: box.border.width; width: box.width - 2 * box.border.width; height: 22
      topLeftRadius: box.radius - box.border.width; topRightRadius: box.radius - box.border.width
      color: win.mix(box.color, slot.busy ? win.hot : win.ink, slot.busy ? 0.16 : 0.05)
      Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 1; color: win.line }
      Rectangle {
        id: lamp
        x: 11 - strip.x; anchors.verticalCenter: parent.verticalCenter
        width: 6; height: 6; radius: 3
        color: slot.busy ? win.hot : win.mix(win.dim, box.color, 0.35)
      }
      Text {
        anchors { left: lamp.right; leftMargin: 6; right: context.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
        elide: Text.ElideRight; textFormat: Text.PlainText; text: slot.doing
        color: slot.busy ? win.ink : win.dim; font { family: win.family; pixelSize: 11 }
      }
      Text {
        id: context
        anchors { right: parent.right; rightMargin: 11 - strip.x; verticalCenter: parent.verticalCenter }
        text: slot.agent && slot.doing && typeof slot.agent.tokens === "number" ? slot.tokens(slot.agent.tokens) : ""
        color: win.dim; font { family: win.family; pixelSize: 11 }
      }
    }
    Rectangle { visible: !slot.on; width: 26; x: 11; height: 3; radius: 2; color: box.own }
    Text {
      id: where
      visible: !slot.small
      anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 11; rightMargin: 11; topMargin: 30 }
      elide: Text.ElideRight; textFormat: Text.PlainText; text: slot.modelData.project + " · " + slot.status
      color: win.dim; font { family: win.family; pixelSize: 11; letterSpacing: 1.1; capitalization: Font.AllUppercase }
    }
    // Folded, the strip is only its lamp, at the end of the title.
    Rectangle {
      visible: slot.small && slot.doing !== ""
      anchors { right: parent.right; rightMargin: 12; verticalCenter: title.verticalCenter }
      width: 6; height: 6; radius: 3
      color: slot.busy ? win.hot : win.mix(win.dim, box.color, 0.35)
    }
    Text {
      id: title
      anchors { left: parent.left; right: parent.right; leftMargin: 11; rightMargin: slot.small ? 26 : 11 }
      y: slot.small ? (slot.on ? 9 : 8) : 48
      textFormat: Text.PlainText; text: slot.modelData.short || slot.modelData.title || "Untitled page"
      wrapMode: slot.small ? Text.NoWrap : Text.Wrap; maximumLineCount: slot.small ? 1 : 2; elide: Text.ElideRight
      color: win.ink; font { family: win.family; pixelSize: 14; bold: true }
    }
    Rectangle {
      id: mine
      readonly property int waiting: slot.modelData.unsent
      visible: !slot.small && waiting > 0
      anchors { left: parent.left; bottom: parent.bottom; leftMargin: 11; bottomMargin: slot.on ? 17 : 10 }
      width: unsent.implicitWidth + 12; height: 19; radius: 4; color: win.hot
      Text { id: unsent; anchors.centerIn: parent; text: mine.waiting + " to send"; color: win.bg; font { family: win.family; pixelSize: 11; bold: true } }
    }
    Text {
      visible: !slot.small && !mine.visible && slot.modelData.notes > 0
      anchors { left: parent.left; bottom: parent.bottom; leftMargin: 11; bottomMargin: slot.on ? 18 : 11 }
      text: win.notes(slot.modelData.notes); color: win.dim; font { family: win.family; pixelSize: 11 }
    }
    Text {
      visible: !slot.small
      anchors { right: parent.right; bottom: parent.bottom; rightMargin: 11; bottomMargin: slot.on ? 18 : 11 }
      text: win.age(slot.modelData); color: win.dim; font { family: win.family; pixelSize: 11 }
    }
    readonly property var tip: { var p = slot.modelData; return { title: p.title || "Untitled page", words: p.ask || "",
      rows: [["From", (p.agent || "an agent") + (p.project ? " in " + p.project : "")], [p.status === "new" ? (p.held ? "Not delivered" : "Waiting") : p.status === "sent" ? "In flight" : p.status === "done" ? "Done" : "Pinned", win.age(p)]].concat(p.notes ? [["Notes", p.notes + (p.unsent ? ", " + p.unsent + " not sent yet" : "")]] : []).concat(slot.agentRows), keys: slot.index < 9 ? String(slot.index + 1) : "" } }
    onTipChanged: if (over.hovered) win.tipShow(slot, tip)
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor; onHoveredChanged: hovered ? win.tipShow(slot, box.tip) : win.tipHide(slot) }  // the open one too: its agent is the one you are reading
    TapHandler { onTapped: { win.tipHide(slot); win.show(slot.modelData.id) } }
  }
}
