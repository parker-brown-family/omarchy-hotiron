# The strike, in the window

Parker approved the round-two workshop (docs/plans/strike/workshop-2.html) with "Perfect, send it." The gates are the agent's to decide (his standing order of 2026-12-14); each one below is marked as decided by the agent on 2026-12-17.

## 1 Product (decided by the agent, 2026-12-17)

- When a person sends, the window plays the strike over itself instead of the STRUCK card: the window lies down, the anvil drops, the iron comes, the blows fall, the glass shatters into the wallpaper, and it welds back as the next page.
- Outcomes follow the window's own delivery state: delivered strikes and goes on to the next page; waiting and "no word yet" show today's card over a glowing iron, with no smash; not delivered gives one dull blow on cold iron, the same page stands back up, and the red card stays.
- Any key or click skips to the end. `[strike] on = false` in `~/.config/hotiron/config.toml` gives today's card at once. The other keys are the workshop's settings.
- Measured result: on the hidden test screen a send shows the strike, then the next page, with the notes delivered exactly once; with the strike off, or with Qt Quick 3D missing, the card behaves exactly as today.

## 2 Architecture (decided by the agent, 2026-12-17)

- **Qt Quick 3D, native.** Not a web page laid over the window: AGENTS.md keeps pages away from the window, and native drawing can use the live window as its picture. Qt Quick 3D was not installed on this machine (only its spatial-audio module, from qt6-multimedia); setup adds `qt6-quick3d` (21.6 MB) with `omarchy pkg add`, as it adds the page engine. Without it, the window loads no strike and shows the card.
- **Seams.** `Desk.model()` adds `strike` (the `[strike]` table, each value checked against its range, unknown keys dropped) and `ground` (the current Omarchy background, only if it is an image file). `Main.send()` hands the delivery answer to `Forge.qml` instead of `Sent.light()` when the strike is on and loaded. `Forge` freezes a grab of the window, plays, and calls back `onward()` when the glass is away, so the next page loads under the broken glass; it welds back over the live window.
- **Surfaces.** No new way to send: the strike starts only after the send has been answered, from the same path. It reads no page and runs no page script. The wallpaper path comes from the window's own side.
- **Judgement surface.** None at run time: every beat is a function of time and the settings.

## 3 Program design (decided by the agent, 2026-12-17)

- `window/Forge.qml`: `play(news)`, `skip()`, signals `away()` (go on to the next page now) and `done(news)` (show the card for the outcomes that keep one). Holds the timeline (ported from `timeline()` in strike.html), the View3D, the pane of shards, the cracks, the anvil, iron, tongs, hammer and sparks.
- `window/forge/*.vert|frag`: the shard, crack and spark shaders.
- `lib/hotiron/desk.py`: `strike_settings(raw) -> dict`, `ground() -> str | None`.
- Tests, written before the code they cover:
  - `test_store`/`test_desk`: `strike_settings` keeps in-range values, clamps none silently (an out-of-range value is dropped and the default stands), drops unknown keys.
  - `test_window`: a delivered send plays the strike (the screen differs from both the page and the card mid-strike), the next page is open at the end, and the agent got the notes once; a key during the strike skips to the next page; `on = false` shows the STRUCK card as today; a not-delivered send ends on the red card on the same page.

Least sure: (1) whether a grab of the window includes the web page's pixels on every GPU; (2) frame time of 103 shard models on a laptop iGPU; (3) whether `onward()` mid-strike disturbs the reader's focus.

## 4 Slices (decided by the agent, 2026-12-17)

1. Settings and ground in the model; Forge loads or falls back; a delivered send tilts the frozen window, drops the anvil and goes on. Tests above for fallback and off.
2. The glass: shards, cracks, shockwave, smash, stitch and weld over the live next page.
3. The iron, tongs, hammer, sparks, flash and shake.
4. Outcomes: dull blow and red card; waiting card over glowing iron.
5. setup.md, SKILL.md, README and Help.qml; the frame time on the rig.

Second opinion: skipped. The order for this work was no Codex review and no spending, and no other reader is free; the tracer round and the rig tests stand in.
