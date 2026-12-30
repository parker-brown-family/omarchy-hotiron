import QtQuick
import QtQuick.Effects

// What happened to your notes. When an agent took them, the strike plays for as long as the settings say
// and the window moves on to the next page that needs you. When nobody did, or a new agent was started for them
// and Terminal Delight came to the front, the card stays until you go.
Item {
  id: root
  required property var win
  property var news: null              // { who, n, state, why, good, can_go, title }
  property int length: 5000            // how long the strike plays; 0 is no strike at all
  readonly property bool good: !!news && news.good
  readonly property bool asks: !!news && news.state === "ask"   // it could go somewhere the button didn't say, and waits for a yes
  readonly property bool holds: good && (news.how === "copy" || news.how === "new")
  readonly property color heat: good ? win.hot : win.bad
  readonly property string word: !news ? "" : asks ? "NOT SENT YET" : news.state === "delivered" ? "STRUCK" : news.state === "waiting" ? (news.how && !news.asks ? (news.how === "reopen" ? "WOKEN" : "NEW AGENT STARTED") : "IN THE FIRE") : news.state === "unknown" ? "NO WORD YET" : "NOT DELIVERED"
  function said(n) {
    return n.state === "delivered" ? win.notes(n.n) + " handed to " + n.who + (n.why ? ". " + n.why.charAt(0).toUpperCase() + n.why.slice(1) : "")
      : n.state === "ask" ? (n.because ? n.who + " didn't take your " + win.notes(n.n) + ": " + n.because : "Your " + win.notes(n.n) + " can't go where the button said any more") + ". "
        + (n.how === "reopen" ? "Its own conversation (" + n.session + ") can be opened again with them, in " + n.folder
          : n.how === "copy" ? "A new agent can be started with them from a copy of its conversation (" + n.session + "), in " + n.folder
          : "No conversation of its own was found. A new agent" + (n.opens ? " (" + n.opens + ")" : "") + " can be started, told this page and your notes, in " + n.folder)
        + ". Nothing has been started. Your notes are kept" + (n.clip ? ", and on your clipboard" : "")
      : n.how && n.asks ? n.why
      : n.how === "copy" ? "A new agent was started from the same conversation (" + n.session + "), with your " + win.notes(n.n) + ". The one that made the page couldn't be typed into" + (n.because ? ": " + n.because : "")
      : n.how === "new" ? "A new agent was started, told this page and your " + win.notes(n.n)
      : n.how === "reopen" ? "Its conversation (" + n.session + ") was closed, so it was opened again with your " + win.notes(n.n)
      : n.state === "waiting" ? win.notes(n.n) + " queued for " + n.who + ". They go in as soon as it stops for breath"
      : n.state === "unknown" ? "Hotiron keeps asking. Your notes are " + (n.clip ? "on the clipboard too" : "kept")
      : (n.clip ? "Your notes are on the clipboard, ready to paste. " : "Your notes are kept. ") + (n.why ? n.why.charAt(0).toUpperCase() + n.why.slice(1) : n.who.charAt(0).toUpperCase() + n.who.slice(1) + " isn't listening")
  }
  readonly property string line: news ? said(news) : ""
  visible: !!news
  signal go()
  signal sendOn()
  function yes() { if (!ready.running) sendOn() }   // the key that sent, pressed twice, is no answer to a question just asked
  Timer { id: ready; interval: 600 }
  signal stay()
  signal finished()                    // the strike is over: on to the next page
  function light(n) { news = n; ready.restart(); strike.restart(); anvil.play() }
  function out() { anvil.stop(); news = null }
  SequentialAnimation { id: strike
    NumberAnimation { target: panel; property: "scale"; from: 0.86; to: 1; duration: Math.min(260, Math.max(80, root.length / 3)); easing.type: Easing.OutBack } }

  Rectangle { anchors.fill: parent; color: win.tint(win.bg, 0.55) }
  // A send nobody took waits for you, and a click anywhere puts it away. A strike that is moving on is stopped
  // only by Esc or "Stay here": a stray click on the page behind it is caught here and changes nothing.
  MouseArea { anchors.fill: parent; onClicked: if (!root.good) root.stay(); else if (root.holds) root.finished(); onWheel: {} }
  Item {
    id: panel
    anchors.horizontalCenter: parent.horizontalCenter
    y: Math.max(24, Math.min(parent.height * 0.2, parent.height - height - 24))
    width: Math.min(600, parent.width - 40); height: body.height + 48
    RectangularShadow { anchors.fill: parent; radius: 12; blur: 60; spread: 4; color: win.tint(root.heat, 0.45) }
    Rectangle { anchors.fill: parent; radius: 12; color: win.mix(win.bg, win.paneFill, 0.5); border { width: 2; color: root.heat }
      gradient: Gradient { GradientStop { position: 0; color: win.mix(win.paneFill, root.heat, 0.2) } GradientStop { position: 0.7; color: win.mix(win.bg, win.paneFill, 0.6) } } }
    MouseArea { anchors.fill: parent }
    Column {
      id: body
      x: 24; y: 22; width: parent.width - 48; spacing: 14
      Anvil { id: anvil; win: root.win; width: parent.width; height: 92; length: root.length; good: root.good; heat: root.heat; onFinished: if (root.visible && !root.holds) root.finished() }
      Text { width: parent.width; text: root.word; color: root.heat; font { family: win.family; pixelSize: 30; bold: true; letterSpacing: 5 } }
      Text { width: parent.width; text: root.line; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: win.ink; font { family: win.family; pixelSize: 15 } }
      Text { visible: text !== ""; width: parent.width; text: root.news && root.news.title || ""; textFormat: Text.PlainText; elide: Text.ElideRight; color: win.dim; font { family: win.family; pixelSize: 12 } }
      Row {
        spacing: 10
        Pill { win: root.win; visible: root.asks; strong: true; label: root.news && root.news.how === "reopen" ? "⏎  Open it again" : "⏎  Start a new agent"; tip: ({ title: "Send them there", words: "Your notes go to the agent this card names, and nowhere else. Settings, Sending can do this without asking.", keys: "Enter" }); onClicked: root.yes() }
        Pill { win: root.win; visible: !!root.news && !!root.news.can_go; strong: true; label: "⏎  Go to the agent"; tip: ({ title: "Go to the agent", words: "Brings its window and pane to the front, so you can watch it start on your notes.", keys: "Enter" }); onClicked: root.go() }
        Pill { win: root.win; label: root.asks ? "Esc  Keep them" : "Esc  Stay here"; tip: root.asks ? { title: "Keep them", words: "No agent is started. Your notes wait for the next one that runs hotiron news in this page's folder, and go along with your next send.", keys: "Esc" } : root.good ? { title: "Stay here", words: "Back to this page instead of the next one. It stays in flight.", keys: "Esc" } : { title: "Back to the page", words: "Your notes are on the clipboard. The page stays open.", keys: "Esc" }; onClicked: root.stay() }
      }
      Text { visible: root.good; text: root.holds ? "Click outside this card for the next page that needs you" : "Next, the page that needs you most"; color: win.dim; font { family: win.family; pixelSize: 11 } }
    }
  }
}
