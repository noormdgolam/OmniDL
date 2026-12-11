"""Small self-painted widgets: smooth progress bar, toggle switch, brand mark, toasts."""
from PyQt6.QtCore import (
    Qt, QTimer, QRectF, QPointF, QPropertyAnimation, QVariantAnimation,
    QEasingCurve, pyqtSignal, pyqtProperty, QSize
)
from PyQt6.QtGui import QColor, QPainter, QLinearGradient, QPainterPath, QFont
from PyQt6.QtWidgets import (
    QProgressBar, QAbstractButton, QWidget, QFrame, QHBoxLayout, QLabel,
    QPushButton, QGraphicsOpacityEffect, QSizePolicy
)

from ui import styles


class SmoothProgressBar(QProgressBar):
    """Thin rounded bar that glides to each new value instead of jumping.

    value() still returns the real value at once; only the drawing is animated.
    With setBusy(True) it shows a moving shimmer (connecting, merging, unknown size).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRange(0, 100)
        self.setTextVisible(False)
        self.setFixedHeight(6)
        self._shown = 0.0
        self._state = "active"
        self._busy = False
        self._phase = 0.0

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(380)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

        self._busy_timer = QTimer(self)
        self._busy_timer.setInterval(16)
        self._busy_timer.timeout.connect(self._tick_busy)

    def setValue(self, value):
        value = int(max(self.minimum(), min(self.maximum(), value)))
        old = self.value()
        super().setValue(value)
        if value == old and self._anim.state() != QVariantAnimation.State.Running:
            return
        if not self.isVisible() or value < self._shown:
            # Jump straight there when hidden or going backwards (restart / retry)
            self._anim.stop()
            self._shown = float(value)
            self.update()
            return
        self._anim.stop()
        self._anim.setStartValue(float(self._shown))
        self._anim.setEndValue(float(value))
        self._anim.start()

    def setState(self, state):
        if state != self._state:
            self._state = state
            self.update()

    def setBusy(self, busy):
        busy = bool(busy)
        if busy == self._busy:
            return
        self._busy = busy
        if busy:
            self._busy_timer.start()
        else:
            self._busy_timer.stop()
        self.update()

    def _on_anim(self, v):
        self._shown = float(v)
        self.update()

    def _tick_busy(self):
        if not self.isVisible():
            return
        self._phase = (self._phase + 0.012) % 1.0
        self.update()

    def hideEvent(self, e):
        self._busy_timer.stop()
        super().hideEvent(e)

    def showEvent(self, e):
        if self._busy:
            self._busy_timer.start()
        self._shown = float(self.value())
        super().showEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        radius = r.height() / 2

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(styles.SURFACE_3))
        p.drawRoundedRect(r, radius, radius)

        c1, c2 = styles.STATE_COLORS.get(self._state, styles.STATE_COLORS["active"])
        span = self.maximum() - self.minimum() or 1
        frac = (self._shown - self.minimum()) / span

        if frac > 0:
            w = max(r.height(), r.width() * frac)
            fill = QRectF(r.left(), r.top(), w, r.height())
            g = QLinearGradient(fill.topLeft(), fill.topRight())
            g.setColorAt(0, QColor(c1))
            g.setColorAt(1, QColor(c2))
            p.setBrush(g)
            p.drawRoundedRect(fill, radius, radius)

        if self._busy:
            # A soft light that slides across the track
            seg = r.width() * 0.28
            x = r.left() - seg + (r.width() + seg) * self._phase
            band = QRectF(x, r.top(), seg, r.height())
            g = QLinearGradient(band.topLeft(), band.topRight())
            col = QColor(c2)
            col.setAlpha(0)
            g.setColorAt(0, col)
            col.setAlpha(200)
            g.setColorAt(0.5, col)
            col.setAlpha(0)
            g.setColorAt(1, col)
            clip = QPainterPath()
            clip.addRoundedRect(r, radius, radius)
            p.setClipPath(clip)
            p.setBrush(g)
            p.drawRect(band)
        p.end()


class ToggleSwitch(QAbstractButton):
    """iOS-style switch, animated."""

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(38, 22)
        self._pos = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def sizeHint(self):
        return QSize(38, 22)

    def _get_knob(self):
        return self._pos

    def _set_knob(self, v):
        self._pos = v
        self.update()

    knob = pyqtProperty(float, _get_knob, _set_knob)

    def _animate(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        off = QColor(styles.SURFACE_3)
        on = QColor(styles.ACCENT)
        t = self._pos
        track = QColor(
            int(off.red() + (on.red() - off.red()) * t),
            int(off.green() + (on.green() - off.green()) * t),
            int(off.blue() + (on.blue() - off.blue()) * t),
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 6
        x = 3 + (r.width() - d - 6) * t
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(x, 3, d, d))
        p.end()


class BrandMark(QWidget):
    """Gradient rounded square with a download arrow: the app's logo."""

    def __init__(self, size=34, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(styles.ACCENT))
        g.setColorAt(1, QColor(styles.ACCENT_2))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, r.width() * 0.28, r.width() * 0.28)

        # Arrow into a tray
        s = r.width()
        pen = p.pen()
        pen.setStyle(Qt.PenStyle.SolidLine)
        pen.setColor(QColor("#ffffff"))
        pen.setWidthF(s * 0.085)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        cx = s / 2
        p.drawLine(QPointF(cx, s * 0.24), QPointF(cx, s * 0.60))
        path = QPainterPath()
        path.moveTo(s * 0.34, s * 0.45)
        path.lineTo(cx, s * 0.61)
        path.lineTo(s * 0.66, s * 0.45)
        p.drawPath(path)
        p.drawLine(QPointF(s * 0.28, s * 0.76), QPointF(s * 0.72, s * 0.76))
        p.end()


class CategoryTile(QWidget):
    """Rounded tile with a glyph, tinted by category or state."""

    def __init__(self, glyph="🎬", color=styles.ACCENT, size=44, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._glyph = glyph
        self._color = QColor(color)

    def set_glyph(self, glyph, color=None):
        self._glyph = glyph
        if color:
            self._color = QColor(color)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        bg = QColor(self._color)
        bg.setAlpha(36)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(r, 12, 12)
        f = QFont(self.font())
        f.setPixelSize(int(r.height() * 0.44))
        p.setFont(f)
        p.setPen(QColor(self._color))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self._glyph)
        p.end()


class Toast(QFrame):
    """A message that slides in at the bottom right, with an optional action button."""
    closed = pyqtSignal()

    ICONS = {"ok": ("✓", styles.SUCCESS), "error": ("!", styles.DANGER),
             "info": ("i", styles.INFO), "link": ("⤓", styles.ACCENT)}

    def __init__(self, parent, text, kind="info", action_text=None, on_action=None, timeout=4000):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 10, 10)
        lay.setSpacing(10)

        glyph, color = self.ICONS.get(kind, self.ICONS["info"])
        icon = QLabel(glyph)
        icon.setObjectName("toastIcon")
        icon.setFixedSize(22, 22)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"background-color: {color}; color: #0b0d12; border-radius: 11px; font-weight: 800; font-size: 12px;")
        lay.addWidget(icon)

        msg = QLabel(text)
        msg.setObjectName("toastText")
        msg.setWordWrap(True)
        msg.setTextFormat(Qt.TextFormat.PlainText)
        msg.setMinimumWidth(220)
        msg.setMaximumWidth(340)
        msg.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        lay.addWidget(msg, 1)

        if action_text and on_action:
            btn = QPushButton(action_text)
            btn.setProperty("class", "btn-primary")
            btn.setObjectName("pillBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda: (on_action(), self.dismiss()))
            lay.addWidget(btn)

        close = QPushButton("✕")
        close.setObjectName("iconBtn")
        close.setFixedSize(28, 28)
        close.setStyleSheet("min-width:28px;max-width:28px;min-height:28px;max-height:28px;font-size:12px;")
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self.dismiss)
        lay.addWidget(close)

        self._fx = QGraphicsOpacityEffect(self)
        self._fx.setOpacity(0.0)
        self.setGraphicsEffect(self._fx)
        self._fade = QPropertyAnimation(self._fx, b"opacity", self)
        self._fade.setDuration(180)
        self._closing = False

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        if timeout:
            self._timer.start(timeout)

        self.adjustSize()

    def enterEvent(self, e):
        self._timer.stop()  # keep it while the mouse is on it
        super().enterEvent(e)

    def leaveEvent(self, e):
        if not self._closing:
            self._timer.start(2500)
        super().leaveEvent(e)

    def appear(self):
        self.show()
        self.raise_()
        self._fade.stop()
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()

    def dismiss(self):
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        self._fade.stop()
        self._fade.setStartValue(self._fx.opacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self._done)
        self._fade.start()

    def _done(self):
        self.hide()
        self.closed.emit()
        self.deleteLater()


class ToastHost:
    """Stacks toasts in the bottom-right corner of a widget."""
    MAX = 4

    def __init__(self, host):
        self.host = host
        self.toasts = []

    def show(self, text, kind="info", action_text=None, on_action=None, timeout=4000):
        while len(self.toasts) >= self.MAX:
            self.toasts[0].dismiss()
            self.toasts.pop(0)
        t = Toast(self.host, text, kind, action_text, on_action, timeout)
        t.closed.connect(lambda t=t: self._remove(t))
        self.toasts.append(t)
        self.reposition()
        t.appear()
        return t

    def _remove(self, t):
        if t in self.toasts:
            self.toasts.remove(t)
        self.reposition()

    def reposition(self):
        margin = 18
        y = self.host.height() - margin
        for t in reversed(self.toasts):
            t.adjustSize()
            w = min(460, max(280, t.sizeHint().width()))
            h = t.sizeHint().height()
            y -= h
            t.setGeometry(self.host.width() - w - margin, y, w, h)
            y -= 10
