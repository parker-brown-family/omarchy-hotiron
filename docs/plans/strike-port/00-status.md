# Status: strike-port

Grade: 7/10 — a new 3D surface at the moment of sending, hard to see wrong on a screen with no GPU, and costly to undo across QML, settings and tests. Four gates, decided by the agent.
Stage: 10 completion brief
Turned out to be: 7/10, as graded: the tracer round found Qt Quick 3D missing before anything was built on it.

- [x] 1 grade
- [x] 2 tracer round — Xvfb :197: Qt Quick 3D draws on mesa; a live Qt Quick item works as a texture in a built-in and a custom material (the custom one needs a vertex shader to pass UV0, and flips V). Found Qt Quick 3D was not installed; installed qt6-quick3d with omarchy pkg add.
- [x] 3 gate: product — decided by the agent 2026-12-17 — plan.md
- [x] 4 gate: architecture — decided by the agent 2026-12-17 — plan.md
- [x] 5 gate: program design — decided by the agent 2026-12-17 — plan.md
- [x] 6 gate: slices — decided by the agent 2026-12-17 — plan.md
- [x] 7 second opinion — skipped: no Codex reviews and no spending for this work
- [x] 8 build
  - [x] slices 1–4 — settings, fallback, glass, tools, sparks, outcomes — 6ecc1ce
  - [x] slice 5 — docs, Help, setup, status line; the strike starts on the key and runs on the wall clock; shaders warmed at start
- [x] 9 two reviews — by the agent, in the completion brief
- [x] 10 completion brief — done.html
- [x] 10 completion brief — done.html

## Decided while building (for the completion brief)
- Queued and "no word yet" get no blow: the window stands back up and today's card shows. The workshop held the hammer up until delivery; the window does not hear about the delivery later, so it cannot wait for it.
- The strike starts on the key, before the answer; the hammer waits over the iron until it comes. On the rig the answer came at 0.6 to 0.7 s.
- Since 2026-12-21 the hammer waits 2 s at most (4 s for its first day; Parker found that long). Then the anvil lifts and the window stands back up; a delivery that comes later is struck then, unless another note is being written.
- The strike runs on the wall clock: Qt's animation clock slowed to a quarter speed while frames were slow.
- The rig turns the strike off unless a test is about it.
- Steel is mostly non-metal (metalness 0.15): Qt Quick 3D has nothing for metal to reflect here, and it drew black.

## For a fresh session
Branch strike-port, cut from strike at 06f6f89. Keep it on its branch until the release (2963127) ships; never touch ~/Work/omarchy-hotiron. The player docs/plans/strike/strike.html is the reference for every beat.
