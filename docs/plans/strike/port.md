# Carrying the strike into the window

The workshop player is `strike.html`. Every frame is worked out from one number, the time `t` from 0 to 3.8 s, so in QML one `NumberAnimation` on a `t` property drives the whole thing, and the scrubber's behaviour comes free.

## What carries over

- **The timeline and the maths.** The beat table `T`, the easing curves, the shake, tilt, bounce and hammer-swing functions and the spark paths are plain arithmetic on `t`. They move into a `.js` file that QML imports, unchanged.
- **The glass.** 103 flat pieces cut from rays and rings round the anvil. In QtQuick3D each piece is a `Model` with a `ProceduralMesh` (QtQuick3D.Helpers, installed) and one `CustomMaterial` that takes the shard shader almost line for line: the window picture, the shockwave and the lit edges.
- **The window picture.** In the window the pane is the live window itself: a `Texture { sourceItem: … }` of the reader, captured once at the press, and the next page's picture once it has drawn.
- **Cracks, sparks and the weld.** The crack ribbons are one mesh whose vertex shader grows each crack from its start time, and the sparks are one point list rewritten each frame. Both port as a `ProceduralMesh` with a `CustomMaterial`.
- **Flash, word and reduced motion.** Plain QtQuick items over the `View3D`. Reduced motion is the 0.5 s flash while the page changes, and needs no 3D at all.

## What does not

- **three.js itself.** Nothing of the library comes across, only the numbers and the shaders.
- **The anvil, tongs and hammer.** Here they are boxes, cones and an extruded outline. In the window they should be one small modelled mesh (balsam turns a glTF into a `.mesh`) with the anvil already split along its crack.
- **Shader compiling on first use.** QtQuick3D compiles a material when it first draws it. The `View3D` should be built, hidden, when the window starts, or the first send stutters.
- **Undelivered notes.** The strike is for notes an agent took. Notes queued, unknown or not delivered keep a quiet card like today's, without the fuse.
- **Keys.** Any key or click skips to the end. Enter and Esc stop meaning "go to the agent" and "stay here"; Ctrl+G already goes to the agent.

## Round two

- **Settings.** The player's eleven settings and two switches (`on`, `words`) are the `[strike]` keys the window would read from its settings file. The timeline is rebuilt from them in one function, `timeline()`, which carries across as plain arithmetic.
- **Outcomes.** The beat follows `news.state` from `Sent.qml`: `delivered` strikes, `waiting` holds the hammer up until the state turns, anything else is one dull blow on cold iron and the red card. `unknown` has no beat yet.
- **Colours.** Every hot colour is `hot` (the theme accent) and a failed send uses `bad`, the roles `Main.qml` already has.

## Cost

Headless on the RTX 3080, with the GPU already 9–39% busy: median frame 3.4–8.5 ms, slowest 5% 7.7–27 ms, script 0.6 ms, 107–125 draw calls. The window draws nothing once the strike ends.

Round two, one run: mean frame 5.2 ms, slowest 5% 8.9 ms, script 0.4 ms.
