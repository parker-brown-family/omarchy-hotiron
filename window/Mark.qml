import QtQuick
import QtQuick.Shapes

// The anvil, the hot iron on it, and the sparks. Drawn, so it takes the theme's colours at any size.
Item {
  id: mark
  property color body: "white"
  property color iron: "orange"
  property real sparks: 1
  width: height * 1.28
  Shape {
    width: 560; height: 440
    scale: mark.height / 440; transformOrigin: Item.TopLeft
    preferredRendererType: Shape.CurveRenderer
    ShapePath { strokeWidth: -1; fillColor: mark.body
      PathSvg { path: "M6 211H503Q510 211 509 220C505 242 496 246 478 251C420 266 373 283 373 333C373 372 395 389 423 399Q434 405 436 415L441 439H352L346 419Q341 406 327 406H224Q210 406 204 419L198 439H108L113 415Q115 403 126 398C150 388 179 374 179 333Q179 316 160 311C90 297 8 262 0 219Q0 211 6 211Z" } }
    ShapePath { strokeWidth: -1; fillColor: mark.iron; PathSvg { path: "M168 188L446 86L465 141L188 241Z" } }
    ShapePath { strokeWidth: -1; fillColor: Qt.rgba(mark.iron.r, mark.iron.g, mark.iron.b, mark.sparks); PathSvg { path: "M442 3L469 6L456 72L439 70ZM510 29L531 48L481 92L468 81ZM549 84L558 111L489 132L484 115Z" } }
  }
}
