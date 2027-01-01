.pragma library
// Finding as you type, for the keys card and the settings book. Each word typed must be found in one of an item's
// fields: as a whole word, or as written inside one, or as its letters in order ("cpy" finds "copy"). A whole word
// ranks above text found as written, and that above letters in order; an item that holds the whole of what was
// typed, as written, ranks above them all. What matched is given back, so it can be lit. The search over every page
// (Find.qml) finds file names with the same matching.

function words(q) { return String(q || "").toLowerCase().split(/\s+/).filter(function(w) { return w !== "" }) }

// The best way one word is found in one text: { score, at: [positions] }, or null.
function one(word, text) {
  var t = String(text || "").toLowerCase(), i = t.indexOf(word), best = null
  while (i >= 0) {
    var whole = (i === 0 || !/[a-z0-9]/.test(t[i - 1])) && (i + word.length === t.length || !/[a-z0-9]/.test(t[i + word.length]))
    var start = i === 0 || !/[a-z0-9]/.test(t[i - 1])
    var score = whole ? 30 : start ? 22 : 20
    if (!best || score > best.score) best = { score: score, at: range(i, word.length) }
    i = t.indexOf(word, i + 1)
  }
  if (best) return best
  // letters in order: the closest run of them, so "nts" lights the n, t and s of "notes" and not ones far apart
  for (var s = t.indexOf(word[0]); s >= 0; s = t.indexOf(word[0], s + 1)) {
    var at = [s], j = s
    for (var k = 1; k < word.length && j >= 0; k++) { j = t.indexOf(word[k], j + 1); if (j >= 0) at.push(j) }
    var spread = at[at.length - 1] - at[0] - word.length + 1
    // close together, as a word with letters left out is: never letters strung across a sentence
    if (at.length === word.length && spread <= Math.max(2, word.length)) {
      var score2 = 10 - Math.min(9, spread) / 3
      if (!best || score2 > best.score) best = { score: score2, at: at }
    }
  }
  return best
}

function range(from, n) { var r = []; for (var i = 0; i < n; i++) r.push(from + i); return r }

// One item, given as a list of texts with the title first. { score, marks: [[positions] per text] }, or null.
function match(query, texts) {
  var ws = words(query)
  if (!ws.length) return null
  var marks = texts.map(function() { return [] }), score = 0
  for (var w = 0; w < ws.length; w++) {
    var got = null, where = -1
    for (var f = 0; f < texts.length; f++) {
      var m = one(ws[w], texts[f])
      if (m && (!got || m.score + (f === 0 ? 1 : 0) > got.score + (where === 0 ? 1 : 0))) { got = m; where = f }
    }
    if (!got) return null
    score += got.score + (where === 0 ? 1 : 0)
    marks[where] = marks[where].concat(got.at)
  }
  var all = ws.join(" ")
  if (ws.length > 1 && texts.some(function(t) { return String(t || "").toLowerCase().indexOf(all) >= 0 })) score += 50
  return { score: score, marks: marks }
}

// Every item that matches, best first; ties keep the order they were given in. Each is { index, score, marks }.
function find(query, items) {
  var hits = []
  for (var i = 0; i < items.length; i++) {
    var m = match(query, items[i])
    if (m) hits.push({ index: i, score: m.score, marks: m.marks })
  }
  hits.sort(function(a, b) { return b.score - a.score || a.index - b.index })
  return hits
}

// The files whose own name matches, best first: files are [id, path]. A folder's words, as written, narrow it ("reports
// brief"), and a whole path or a file:// address pasted in finds its file, but a folder alone finds nothing here. The very
// name that was typed comes first, with or without its ending. Each is { id, sure, at }: sure when every word is there as typed.
function files(query, files) {
  var q = String(query || "").trim()
  if (/^file:\/\//i.test(q)) { q = q.slice(7); try { q = decodeURIComponent(q) } catch (e) {} }
  q = q.toLowerCase()
  var own = q.slice(q.lastIndexOf("/") + 1), ws = words(q.replace(/\//g, " ")), hits = []
  if (!ws.length) return []
  for (var i = 0; i < files.length; i++) {
    var path = files[i][1].toLowerCase(), cut = path.lastIndexOf("/") + 1, name = path.slice(cut), folder = path.slice(0, cut)
    var score = 0, sure = true, at = []
    for (var w = 0; w < ws.length; w++) {
      var m = one(ws[w], name)
      if (m && m.score >= 20) { score += m.score + 1; at = at.concat(m.at) }
      else if (folder.indexOf(ws[w]) >= 0) score += 20
      else if (m) { score += m.score; at = at.concat(m.at); sure = false }
      else break
    }
    if (w < ws.length || !at.length) continue
    var very = path === q ? 2 : name === own || name.replace(/\.[^.]*$/, "") === own ? 1 : 0
    hits.push({ id: files[i][0], sure: sure, at: at, very: very, score: score, index: i })
  }
  hits.sort(function(a, b) { return b.very - a.very || b.score - a.score || a.index - b.index })
  return hits.map(function(h) { return { id: h.id, sure: h.sure, at: h.at } })
}

// A text with the positions lit, as rich text a Text can draw. Everything else is escaped.
function lit(text, at, colour) {
  var s = String(text || ""), on = {}, out = ""
  ;(at || []).forEach(function(i) { on[i] = true })
  for (var i = 0; i < s.length; i++) {
    var c = s[i] === "&" ? "&amp;" : s[i] === "<" ? "&lt;" : s[i] === ">" ? "&gt;" : s[i]
    out += on[i] ? "<b><font color=\"" + colour + "\">" + c + "</font></b>" : c
  }
  return out
}
