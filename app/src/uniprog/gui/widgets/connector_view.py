"""ConnectorView: drawing of a programmer header or a target footprint (doc/app/interfejs.md 2)."""

from typing import ClassVar

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from uniprog.gui import texts
from uniprog.targets.connectors import Connector, Layout, PinRole, Signal

# Pin role colours (koncepcja.md, chapter 3); mid saturation, readable in light and dark themes.
ROLE_COLORS: dict[PinRole, QColor] = {
    PinRole.VREF: QColor("#d32f2f"),
    PinRole.GND: QColor("#455a64"),
    PinRole.CLOCK: QColor("#1e88e5"),
    PinRole.OUT: QColor("#43a047"),
    PinRole.IN: QColor("#fb8c00"),
    PinRole.IO: QColor("#00897b"),
    PinRole.RESET: QColor("#8e24aa"),
    PinRole.AUX: QColor("#8d6e63"),
    PinRole.ADDR: QColor("#90a4ae"),
    PinRole.NC: QColor("#bdbdbd"),
}


def text_color_for(background: QColor) -> QColor:
    return QColor("#000000") if background.lightnessF() > 0.6 else QColor("#ffffff")


class ConnectorView(QWidget):
    """Draws pins of ``connector`` at ``layout`` positions with signal names and colours."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._connector: Connector | None = None
        self._layout: Layout | None = None
        self._signals: dict[int, Signal] = {}
        self._hit: dict[int, QRectF] = {}

    def set_content(
        self, connector: Connector, layout: Layout, pin_signals: dict[int, Signal]
    ) -> None:
        self._connector = connector
        self._layout = layout
        self._signals = pin_signals
        self.updateGeometry()
        self.update()

    def clear(self) -> None:
        self._connector = None
        self._layout = None
        self._signals = {}
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(380, 230)

    def minimumSizeHint(self) -> QSize:
        return QSize(260, 170)

    # --- geometry -----------------------------------------------------------------

    def _kind(self) -> str:
        assert self._layout is not None
        if self._layout.holes:
            return "tag"
        if self._layout.pin1_mark:
            return "soic"
        return "header"

    # Pin radius and body outline in millimetres; label room in pixels.
    _PIN_RADIUS_MM: ClassVar[dict[str, float]] = {"header": 0.75, "tag": 0.42, "soic": 0.38}
    _LABEL_ROOM_PX: ClassVar[dict[str, tuple[float, float]]] = {
        "header": (130.0, 12.0),
        "tag": (16.0, 44.0),
        "soic": (120.0, 12.0),
    }

    def _body_mm(self) -> tuple[float, float, float, float] | None:
        """Outline of the header body or the SOIC package (x0, y0, x1, y1), None for Tag-Connect."""
        assert self._layout is not None
        xs = [p[0] for p in self._layout.positions.values()]
        ys = [p[1] for p in self._layout.positions.values()]
        kind = self._kind()
        if kind == "header":
            return (min(xs) - 1.6, min(ys) - 1.6, max(xs) + 1.6, max(ys) + 1.6)
        if kind == "soic":
            return (min(xs) + 1.0, min(ys) - 0.9, max(xs) - 1.0, max(ys) + 0.9)
        return None

    def _transform(self) -> tuple[float, QPointF]:
        """Scale (px per mm) and offset so that the drawing fits with room for labels."""
        assert self._layout is not None
        kind = self._kind()
        r = self._PIN_RADIUS_MM[kind]
        points = list(self._layout.positions.values())
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x0, y0, x1, y1 = min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r
        for hx, hy in self._layout.holes:
            x0, y0, x1, y1 = (
                min(x0, hx - 0.5),
                min(y0, hy - 0.5),
                max(x1, hx + 0.5),
                max(y1, hy + 0.5),
            )
        body = self._body_mm()
        if body is not None:
            x0, y0, x1, y1 = min(x0, body[0]), min(y0, body[1]), max(x1, body[2]), max(y1, body[3])
        room_x, room_y = self._LABEL_ROOM_PX[kind]
        avail_w = max(self.width() - 2 * room_x, 40.0)
        avail_h = max(self.height() - 2 * room_y, 40.0)
        scale = min(avail_w / (x1 - x0), avail_h / (y1 - y0), 70.0)
        offset = QPointF(
            self.width() / 2 - (x0 + x1) / 2 * scale, self.height() / 2 - (y0 + y1) / 2 * scale
        )
        return scale, offset

    def _pin_radius(self, scale: float) -> float:
        return max(7.0, self._PIN_RADIUS_MM[self._kind()] * scale)

    # --- painting -----------------------------------------------------------------

    def paintEvent(self, event: object) -> None:
        if self._layout is None or self._connector is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale, offset = self._transform()
        radius = self._pin_radius(scale)
        kind = self._kind()
        palette_text = self.palette().color(self.foregroundRole())

        def to_px(x: float, y: float) -> QPointF:
            return QPointF(offset.x() + x * scale, offset.y() + y * scale)

        positions = self._layout.positions
        xs = [p[0] for p in positions.values()]
        ys = [p[1] for p in positions.values()]
        outline = QPen(palette_text, 1.5)

        body_mm = self._body_mm()
        if body_mm is not None:
            body = QRectF(to_px(body_mm[0], body_mm[1]), to_px(body_mm[2], body_mm[3]))
            painter.setPen(outline)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(body)
            if kind == "header" and self._layout.key == "left":
                notch = QRectF(
                    body.left() - 1, body.center().y() - 2.0 * scale, 0.8 * scale, 4.0 * scale
                )
                painter.fillRect(notch, self.palette().color(self.backgroundRole()))
                painter.drawLine(notch.topLeft(), notch.topRight())
                painter.drawLine(notch.bottomLeft(), notch.bottomRight())
                painter.drawLine(notch.topRight(), notch.bottomRight())
            if kind == "soic":
                dot = QPointF(body.left() + 0.7 * scale, to_px(*positions[1]).y())
                painter.setBrush(palette_text)
                painter.drawEllipse(dot, 0.22 * scale, 0.22 * scale)

        if kind == "tag":
            painter.setPen(QPen(palette_text, 1.2, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for hole in self._layout.holes:
                painter.drawEllipse(to_px(*hole), 0.5 * scale, 0.5 * scale)

        font = QFont(self.font())
        font.setPointSizeF(max(7.0, min(radius * 0.75, 10.0)))
        painter.setFont(font)
        metrics = QFontMetricsF(font)
        self._hit = {}
        center_x = (max(xs) + min(xs)) / 2
        center_y = (max(ys) + min(ys)) / 2

        header_body = (
            QRectF(to_px(body_mm[0], body_mm[1]), to_px(body_mm[2], body_mm[3]))
            if body_mm is not None and kind == "header"
            else None
        )
        placed: dict[bool, list[tuple[float, float, int]]] = {True: [], False: []}
        for pin, (x, y) in sorted(positions.items(), key=lambda item: item[1][0]):
            signal = self._signals.get(pin, Signal("", PinRole.NC))
            color = ROLE_COLORS[signal.role]
            center = to_px(x, y)
            rect = QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius)
            painter.setPen(QPen(palette_text, 1.0))
            painter.setBrush(color)
            if kind == "header":
                painter.drawRect(rect)
            else:
                painter.drawEllipse(rect)
            self._hit[pin] = rect
            painter.setPen(text_color_for(color))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(pin))

            painter.setPen(palette_text)
            label = signal.name
            label_w = metrics.horizontalAdvance(label)
            if kind == "tag":
                # Labels of neighbouring pins at 1.27 mm pitch are staggered outwards.
                above = y < center_y
                x0 = center.x() - label_w / 2
                x1 = x0 + label_w
                level = 0
                while any(
                    lv == level and not (x1 + 4 < a or x0 - 4 > b) for a, b, lv in placed[above]
                ):
                    level += 1
                placed[above].append((x0, x1, level))
                step = metrics.height()
                if above:
                    ty = center.y() - radius - 4 - level * step
                else:
                    ty = center.y() + radius + metrics.ascent() + 2 + level * step
                painter.drawText(QPointF(x0, ty), label)
            else:
                left = x < center_x
                if header_body is not None:
                    tx = header_body.left() - 8 - label_w if left else header_body.right() + 8
                else:
                    tx = center.x() - radius - 6 - label_w if left else center.x() + radius + 6
                painter.drawText(QPointF(tx, center.y() + metrics.ascent() / 2 - 1), label)
        painter.end()

    # --- hover --------------------------------------------------------------------

    def pin_at(self, point: QPointF) -> int | None:
        for pin, rect in self._hit.items():
            if rect.contains(point):
                return pin
        return None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pin = self.pin_at(event.position())
        if pin is None or self._connector is None:
            QToolTip.hideText()
            return
        signal = self._signals.get(pin, Signal("", PinRole.NC))
        text = texts.PIN_TOOLTIP.format(
            pin=pin,
            signal=signal.name,
            net=self._connector.nets[pin],
            role=texts.ROLE_NAMES[signal.role.value],
        )
        QToolTip.showText(event.globalPosition().toPoint(), text, self)
