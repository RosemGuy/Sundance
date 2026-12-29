#!/usr/bin/env python3
"""The window of ./ios6. It does no work itself: it runs ./ios6 COMMAND in a pseudo terminal, shows its "@@" progress lines and answers its questions.
Start it with ./ios6. The sudo password goes straight to sudo's own prompt and is neither kept nor logged."""
import codecs, fcntl, glob, os, pty, re, signal, sys, termios
from PySide6.QtCore import QPointF, QRectF, QSocketNotifier, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RU = (os.environ.get("IOS6_LANG") or os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "").lower().startswith("ru")
def T(en, ru): return ru if RU else en

STEPS = [("skeuse", "Skeuse", "Skeuse"), ("kit", "Legacy iOS Kit", "Legacy iOS Kit"), ("theos", "Compiler and SDK", "Компилятор и SDK"), ("venv", "Python packages", "Пакеты Python"),
         ("dl", "Firmware from Apple (5.7 GB)", "Прошивки от Apple (5,7 ГБ)"), ("keys", "Boot file keys", "Ключи загрузочных файлов"), ("prepare", "Kernels and Skeuse's files", "Ядра и файлы Skeuse"),
         ("iboot", "Boot files", "Загрузочные файлы"), ("kernel", "Kernel", "Ядро"), ("sshrd", "Installer ramdisk", "Рамдиск установщика"), ("rootfs", "iOS 6 for the 5s", "iOS 6 для 5s")]
PHASES = [("check", "Look at the storage (changes nothing)", "Осмотр памяти (без изменений)"), ("table", "New partition table", "Новая таблица разделов"),
          ("write", "Write iOS 6", "Запись iOS 6"), ("first", "First start", "Первый запуск")]

LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")
def icon():
    """The cat on a light rounded square, so that it shows on dark task bars too."""
    m = QPixmap(256, 256); m.fill(Qt.GlobalColor.transparent); p = QPainter(m); p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    p.setPen(QPen(QColor("#8b95a3"), 2)); p.setBrush(grad(0, 256, (0, "#ffffff"), (1, "#c9d2dd"))); p.drawRoundedRect(QRectF(4, 4, 248, 248), 46, 46); p.drawPixmap(QRectF(38, 36, 180, 184), QPixmap(LOGO), QRectF(QPixmap(LOGO).rect())); p.end(); return QIcon(m)

def ready(): return all(os.path.exists(os.path.join(ROOT, f)) for f in ("work/rootfs/image/manifest.txt", "boot/iBEC.full.img4", "boot/kernel.stage3.img4", "boot/ssh/iBEC.install.img4"))

def phone():
    """What the USB cable shows, from sysfs only."""
    for d in glob.glob("/sys/bus/usb/devices/*/idVendor"):
        try:
            if open(d).read().strip() != "05ac": continue
            p = open(d.replace("idVendor", "idProduct")).read().strip()
        except OSError: continue
        if p == "1227": return "dfu", T("iPhone in DFU mode", "iPhone в режиме DFU")
        if p in ("1280", "1281", "1282", "1283"): return "rec", T("iPhone in recovery mode", "iPhone в режиме восстановления")
        if p.startswith("12"): return "on", T("iPhone connected", "iPhone подключён")
    return "", T("No iPhone connected", "iPhone не подключён")

class Job(QWidget):
    """./ios6 COMMAND in a pseudo terminal."""
    line = Signal(str); event = Signal(list); ask = Signal(str); ended = Signal(int)
    def __init__(s, args, parent):
        super().__init__(parent); s.hide(); s.buf = ""; s.dec = codecs.getincrementaldecoder("utf-8")("replace"); s.over = False
        s.pid, s.fd = pty.fork()
        if s.pid == 0:
            try:
                os.chdir(ROOT); os.environ.update(IOS6_GUI="1", SUDO_PROMPT="@@sudo@@", TERM="dumb")
                os.execv("/bin/bash", ["bash", os.environ.get("IOS6_SCRIPT", os.path.join(ROOT, "ios6")), *args])
            finally: os._exit(127)
        os.set_blocking(s.fd, False); fcntl.ioctl(s.fd, termios.TIOCSWINSZ, b"\x32\0\xa0\0\0\0\0\0")
        s.n = QSocketNotifier(s.fd, QSocketNotifier.Type.Read, s); s.n.activated.connect(s.read)
    def read(s):
        try: d = os.read(s.fd, 65536)
        except BlockingIOError: return
        except OSError: d = b""
        if not d: return s.finish()
        s.buf += s.dec.decode(d); *ls, s.buf = re.split(r"\r*\n|\r", s.buf)
        for l in ls: s.one(l)
        for mark, name in (("@@sudo@@", "sudo"), ("Type ERASE to continue: ", "erase")):
            if s.buf.endswith(mark): s.buf = ""; s.ask.emit(name)
    def one(s, l):
        l = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", l); i = l.find("@@")
        if i >= 0:
            w = l[i + 2:].split()
            if w[:1] == ["ask"]: s.ask.emit(w[1])
            elif w: s.event.emit(w)
            l = l[:i]
        if l.strip(): s.line.emit(l.rstrip())
    def send(s, t):
        if not s.over: os.write(s.fd, (t + "\n").encode())
    def finish(s):
        if s.over: return
        s.over = True; s.n.setEnabled(False)
        if s.buf: s.one(s.buf)
        os.close(s.fd); s.wait()
    def wait(s): # never blocks the window: the terminal can close a moment before the program ends
        p, st = os.waitpid(s.pid, os.WNOHANG)
        if p: s.ended.emit(os.waitstatus_to_exitcode(st))
        else: QTimer.singleShot(50, s.wait)
    def stop(s):
        if s.over: return
        for g in {s.pid, s.foreground()}:
            try: os.killpg(g, signal.SIGTERM)
            except (ProcessLookupError, PermissionError): pass
    def foreground(s):
        try: return os.tcgetpgrp(s.fd) or s.pid
        except OSError: return s.pid

def grad(y0, y1, *stops):
    g = QLinearGradient(0, y0, 0, y1)
    for p, c in stops: g.setColorAt(p, QColor(c))
    return g

class NavBar(QWidget):
    back = Signal()
    def __init__(s):
        super().__init__(); s.setFixedHeight(48); l = QHBoxLayout(s); l.setContentsMargins(8, 0, 8, 0)
        s.b = QPushButton(T("Back", "Назад")); s.b.setObjectName("nav"); s.b.clicked.connect(s.back); s.t = QLabel(); s.t.setObjectName("navt"); s.t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s.r = QPushButton(T("Details", "Журнал")); s.r.setObjectName("nav"); s.r.setCheckable(True)
        for b in (s.b, s.r):
            b.setFixedWidth(84); q = b.sizePolicy(); q.setRetainSizeWhenHidden(True); b.setSizePolicy(q)
        l.addWidget(s.b); l.addWidget(s.t, 1); l.addWidget(s.r)
    def paintEvent(s, e):
        p = QPainter(s); h = s.height(); p.fillRect(s.rect(), grad(0, h, (0, "#b4c4d8"), (.5, "#8ba1bf"), (.51, "#7e96b7"), (1, "#6b86ad"))); p.fillRect(0, h - 1, s.width(), 1, QColor("#2d3642"))

class Linen(QWidget):
    """iOS 6's striped settings background."""
    def paintEvent(s, e):
        p = QPainter(s); p.fillRect(s.rect(), QColor("#c5ccd4")); p.setPen(QColor("#cbd2d8"))
        for x in range(0, s.width(), 7): p.drawLine(x, 0, x, s.height()); p.drawLine(x + 1, 0, x + 1, s.height())

class Cell(QFrame):
    clicked = Signal()
    def __init__(s, title, sub="", go=False):
        super().__init__(); s.setObjectName("cell"); s.go = go; s.state = ""; s.a = 0; s.first = s.last = False; s.down = False; l = QHBoxLayout(s); l.setContentsMargins(14, 11, 14 if not go else 34, 11)
        v = QVBoxLayout(); v.setSpacing(1); s.t = QLabel(title); s.t.setObjectName("ct"); s.t.setWordWrap(True); s.s = QLabel(sub); s.s.setObjectName("cs"); s.s.setWordWrap(True); s.s.setVisible(bool(sub))
        v.addWidget(s.t); v.addWidget(s.s); l.addLayout(v, 1); s.mark = QLabel(); s.mark.setFixedSize(24, 24); s.mark.setVisible(not go); l.addWidget(s.mark)
        s.tm = QTimer(s); s.tm.timeout.connect(s.spin)
        if go: s.setFocusPolicy(Qt.FocusPolicy.TabFocus); s.setCursor(Qt.CursorShape.PointingHandCursor); s.setAccessibleName(title)
    def sub(s, t): s.s.setText(t); s.s.setVisible(bool(t))
    def set(s, st):
        s.state = st; s.tm.start(80) if st == "run" else s.tm.stop(); s.draw()
    def spin(s): s.a = (s.a + 1) % 12; s.draw()
    def draw(s):
        r = s.devicePixelRatioF(); m = QPixmap(int(24 * r), int(24 * r)); m.setDevicePixelRatio(r); m.fill(Qt.GlobalColor.transparent); p = QPainter(m); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if s.state == "run":
            p.translate(12, 12)
            for i in range(12):
                c = QColor("#4c566c"); c.setAlpha(40 + 17 * ((i - s.a) % 12)); p.save(); p.rotate(i * 30); p.setPen(QPen(c, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawLine(0, -5, 0, -9); p.restore()
        elif s.state in ("ok", "fail", "note"):
            p.setPen(QPen(QColor({"ok": "#385487", "fail": "#c0261c", "note": "#b07a10"}[s.state]), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            for a in {"ok": [((5, 13), (10, 18)), ((10, 18), (19, 6))], "fail": [((6, 6), (18, 18)), ((18, 6), (6, 18))], "note": [((12, 5), (12, 13)), ((12, 18), (12, 18.1))]}[s.state]: p.drawLine(QPointF(*a[0]), QPointF(*a[1]))
        p.end(); s.mark.setPixmap(m)
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.RenderHint.Antialiasing); w, h, R = s.width() - 1, s.height(), 9.0; q = QPainterPath(); t, b = 0.5 if s.first else -20, h - .5 if s.last else h + 20
        q.addRoundedRect(QRectF(.5, t, w, b - t), R, R); on = s.go and s.isEnabled() and s.down
        p.setPen(QPen(QColor("#a5abb3"), 1)); p.setBrush(grad(0, h, (0, "#058cf5"), (1, "#015de6")) if on else QColor("#f7f7f7" if s.isEnabled() else "#e6e8eb")); p.drawPath(q)
        if not s.last: p.fillRect(QRectF(1, h - 1, w - 1, 1), QColor("#c8ccd1"))
        if s.hasFocus(): p.setPen(QPen(QColor("#3b7be0"), 2)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawRoundedRect(QRectF(2.5, 2.5, w - 4, h - 5), 7, 7)
        if s.go: p.setPen(QPen(QColor("white" if on else "#7f8794"), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); x, y = w - 20, h / 2; p.drawLine(QPointF(x, y - 5), QPointF(x + 5, y)); p.drawLine(QPointF(x + 5, y), QPointF(x, y + 5))
    def mousePressEvent(s, e): s.down = s.go; s.update()
    def mouseReleaseEvent(s, e):
        d, s.down = s.down, False; s.update()
        if d and s.rect().contains(e.position().toPoint()): s.clicked.emit()
    def keyPressEvent(s, e):
        if s.go and e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space): s.clicked.emit()
        else: super().keyPressEvent(e)

def group(cells):
    w = QWidget(); l = QVBoxLayout(w); l.setSpacing(0); l.setContentsMargins(0, 0, 0, 0)
    for i, c in enumerate(cells): c.first, c.last = i == 0, i == len(cells) - 1; l.addWidget(c)
    return w

class Bar(QWidget):
    def __init__(s): super().__init__(); s.setFixedHeight(13); s.v = 0
    def set(s, v): s.v = max(0, min(1, v)); s.update()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.RenderHint.Antialiasing); r = QRectF(.5, .5, s.width() - 1, 12); p.setPen(QPen(QColor("#6d7682"), 1)); p.setBrush(grad(0, 12, (0, "#b9bfc7"), (1, "#f4f5f6"))); p.drawRoundedRect(r, 6, 6)
        if s.v > 0: p.setPen(QPen(QColor("#1c4f9c"), 1)); p.setBrush(grad(0, 12, (0, "#9cc3f5"), (.5, "#4a8ae8"), (.51, "#2c74df"), (1, "#5a9bf0"))); p.drawRoundedRect(QRectF(.5, .5, max(12, (s.width() - 1) * s.v), 12), 6, 6)

class Slider(QWidget):
    """slide to unlock, here: to erase"""
    done = Signal()
    def __init__(s, text): super().__init__(); s.setFixedHeight(58); s.t = text; s.x = 0; s.g = None; s.setFocusPolicy(Qt.FocusPolicy.StrongFocus); s.setAccessibleName(text); s.setCursor(Qt.CursorShape.OpenHandCursor)
    def text(s, t): s.t = t; s.x = 0; s.setAccessibleName(t); s.update()
    def span(s): return s.width() - 8 - 70
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.RenderHint.Antialiasing); w, h = s.width(), s.height(); p.setPen(QPen(QColor("#5a5f66"), 1)); p.setBrush(grad(0, h, (0, "#0c0d0f"), (1, "#33373d"))); p.drawRoundedRect(QRectF(.5, .5, w - 1, h - 1), 12, 12)
        f = p.font(); f.setPixelSize(19); p.setFont(f); c = QColor("#e8eaed"); c.setAlphaF(max(0, 1 - 2.2 * s.x / max(1, s.span()))); p.setPen(c); p.drawText(QRectF(78, 0, w - 84, h), Qt.AlignmentFlag.AlignCenter, s.t)
        r = QRectF(4 + s.x, 4, 70, h - 8); p.setPen(QPen(QColor("#6b1410"), 1)); p.setBrush(grad(4, h - 4, (0, "#f0958e"), (.5, "#d9413a"), (.51, "#c9261f"), (1, "#a8150f"))); p.drawRoundedRect(r, 9, 9)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor("white")); x, y = r.center().x(), r.center().y(); q = QPainterPath(QPointF(x - 16, y - 5)); [q.lineTo(QPointF(x + a, y + b)) for a, b in ((2, -5), (2, -12), (17, 0), (2, 12), (2, 5), (-16, 5))]; q.closeSubpath(); p.drawPath(q)
    def mousePressEvent(s, e):
        if s.x <= e.position().x() - 4 <= s.x + 70: s.g = e.position().x() - s.x
    def mouseMoveEvent(s, e):
        if s.g is not None: s.x = max(0, min(s.span(), e.position().x() - s.g)); s.update()
    def mouseReleaseEvent(s, e): s.g = None; s.end()
    def keyPressEvent(s, e):
        if e.key() == Qt.Key.Key_Right: s.x = min(s.span(), s.x + s.span() / 12 + 1); s.update(); s.x >= s.span() and s.end()
        else: super().keyPressEvent(e)
    def end(s):
        if s.x >= s.span() - 3: s.done.emit()
        s.x = 0; s.update()

class Phone(QWidget):
    """An iPhone 5s with the buttons to hold lit up."""
    def __init__(s): super().__init__(); s.setFixedSize(230, 372); s.power = s.home = False; s.text = ""
    def set(s, power, home, text=""): s.power, s.home, s.text = power, home, text; s.update()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.RenderHint.Antialiasing); x, y, w, h = 32, 14, 166, 346; hot = QColor("#2f7de8")
        p.setPen(QPen(QColor("#777d86"), 1)); p.setBrush(hot if s.power else QColor("#a3a8af")); p.drawRoundedRect(QRectF(x + w - 52, y - 5, 32, 8), 2, 2)
        p.setBrush(QColor("#a3a8af")); [p.drawRoundedRect(QRectF(x - 4, y + a, 6, b), 2, 2) for a, b in ((38, 14), (68, 16), (94, 16))]
        p.setBrush(grad(y, y + h, (0, "#3b3e44"), (1, "#17181b"))); p.setPen(QPen(QColor("#b9bdc3"), 3)); p.drawRoundedRect(QRectF(x, y, w, h), 24, 24)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor("#0a0a0b")); p.drawRoundedRect(QRectF(x + w / 2 - 16, y + 24, 32, 4), 2, 2); p.setBrush(QColor("black")); p.drawRect(QRectF(x + 10, y + 48, w - 20, 236))
        c = QPointF(x + w / 2, y + h - 31)
        if s.home: g = QColor(hot); g.setAlpha(90); p.setBrush(g); p.drawEllipse(c, 28, 28)
        p.setBrush(hot if s.home else QColor("#1d1f22")); p.setPen(QPen(QColor("#c9cdd3"), 2)); p.drawEllipse(c, 20, 20)
        if s.power: g = QColor(hot); g.setAlpha(90); p.setPen(Qt.PenStyle.NoPen); p.setBrush(g); p.drawRoundedRect(QRectF(x + w - 60, y - 13, 48, 16), 7, 7)
        f = p.font(); f.setPixelSize(76); f.setBold(True); p.setFont(f); p.setPen(QColor("#e9edf2")); p.drawText(QRectF(x + 10, y + 48, w - 20, 236), Qt.AlignmentFlag.AlignCenter, s.text)

class Alert(QDialog):
    def __init__(s, parent, title, text, buttons, field=False):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint); s.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground); s.setFixedWidth(350); s.setWindowTitle(title); l = QVBoxLayout(s); l.setContentsMargins(20, 18, 20, 18); l.setSpacing(10)
        for t, n in ((title, "at"), (text, "am")):
            q = QLabel(t); q.setObjectName(n); q.setWordWrap(True); q.setAlignment(Qt.AlignmentFlag.AlignCenter); q.setTextFormat(Qt.TextFormat.PlainText); q.setVisible(bool(t)); l.addWidget(q)
        s.f = QLineEdit(); s.f.setEchoMode(QLineEdit.EchoMode.Password); s.f.setVisible(field); l.addWidget(s.f); h = QHBoxLayout(); l.addLayout(h)
        for i, b in enumerate(buttons): q = QPushButton(b); q.setObjectName("alert"); q.setDefault(i == len(buttons) - 1); q.clicked.connect(lambda _=0, i=i: s.done(i)); h.addWidget(q)
        if field: s.f.setFocus()
    def reject(s): s.done(0)
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.RenderHint.Antialiasing); r = QRectF(s.rect()).adjusted(2, 2, -2, -2); p.setPen(QPen(QColor("#d5dae3"), 2)); p.setBrush(grad(0, s.height(), (0, "#4a5f8c"), (.2, "#24376a"), (1, "#152450"))); p.drawRoundedRect(r, 12, 12)

CSS = """
* { font-family: 'Helvetica Neue', Helvetica, Arimo, 'Liberation Sans', Arial, sans-serif; }
#navt { color: white; font-size: 19px; font-weight: bold; }
#ct { color: black; font-size: 16px; font-weight: bold; } #ct:disabled { color: #7d838b; } #cs { color: #4d5a70; font-size: 13px; }
#head { color: #3f4b61; font-size: 16px; font-weight: bold; } #foot { color: #3f4b61; font-size: 14px; } #big { color: #26324a; font-size: 20px; font-weight: bold; }
#at { color: white; font-size: 17px; font-weight: bold; } #am { color: white; font-size: 15px; }
QPushButton { color: white; border-radius: 8px; padding: 9px 14px; font-size: 16px; font-weight: bold; border: 1px solid #23457f; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #7fa8e6, stop:.5 #3f78d2, stop:.51 #2a66c6, stop:1 #2b69cc); }
QPushButton:pressed, QPushButton:checked { background: #1d4a93; } QPushButton:disabled { background: #a9b2bf; border-color: #8c95a2; } QPushButton:focus { border: 2px solid #10284f; }
#nav { font-size: 13px; padding: 5px 8px; border-radius: 5px; border: 1px solid #3d5474; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #7c93b4, stop:.5 #57739d, stop:.51 #4a6896, stop:1 #4a6a9b); } #nav:pressed, #nav:checked { background: #33507c; } #nav:focus { border-color: white; }
#alert { border: 1px solid #0d1734; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #8b99b9, stop:.5 #4b5e8c, stop:.51 #3c4f80, stop:1 #42568a); } #alert:focus { border: 1px solid white; }
QLineEdit { font-size: 16px; padding: 6px; border: 1px solid #0d1734; border-radius: 4px; background: white; color: black; }
QPlainTextEdit { background: #1d2126; color: #d9dee5; font-family: monospace; font-size: 12px; border: 1px solid #6d7682; border-radius: 8px; }
QScrollArea, #clear { background: transparent; border: none; }
#phone { background: #3a414c; color: white; font-size: 13px; padding: 7px; }
"""

def label(t, n): q = QLabel(t); q.setObjectName(n); q.setWordWrap(True); return q

class Main(QWidget):
    def __init__(s):
        super().__init__(); s.setWindowTitle("Sundance"); s.resize(480, 760); s.setMinimumSize(420, 640); s.setAcceptDrops(True); s.job = None; s.kind = ""; s.writing = False; s.rows = {}; s.dl = {}
        l = QVBoxLayout(s); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(0); s.nav = NavBar(); l.addWidget(s.nav); s.st = QStackedWidget(); l.addWidget(s.st, 1); s.ph = QLabel(); s.ph.setObjectName("phone"); s.ph.setAlignment(Qt.AlignmentFlag.AlignCenter); l.addWidget(s.ph)
        s.nav.back.connect(s.leave); s.nav.r.toggled.connect(lambda on: (s.log.setVisible(on), s.scroll.setVisible(not on)))
        s.pages(); s.home(); t = QTimer(s); t.timeout.connect(s.tick); t.start(1000); s.tick()
    # pages
    def page(s):
        w = Linen(); l = QVBoxLayout(w); l.setContentsMargins(18, 18, 18, 18); l.setSpacing(12); s.st.addWidget(w); return w, l
    def pages(s):
        s.p_home, l = s.page()
        s.c = {k: Cell(a, b, True) for k, a, b in (
            ("check", T("Check this computer", "Проверить компьютер"), T("Is everything needed installed?", "Всё ли нужное установлено")),
            ("setup", T("Prepare", "Подготовить"), ""), ("install", T("Install on the iPhone", "Установить на iPhone"), T("Erases the whole phone", "Стирает весь телефон")),
            ("boot", T("Start iOS 6", "Запустить iOS 6"), T("After every power-off", "После каждого выключения")), ("app", T("Install an app", "Установить приложение"), T("Choose an IPA or drop it on this window", "Выберите IPA или перетащите в это окно")))}
        for h, ks in ((T("Before", "Подготовка"), ("check", "setup")), (T("iPhone", "iPhone"), ("install", "boot", "app"))): l.addWidget(label(h, "head")); l.addWidget(group([s.c[k] for k in ks]))
        l.addWidget(label(T("Only the iPhone 5s. iPhone6,2 is new and not yet tried on a real phone.", "Только iPhone 5s. iPhone6,2 на настоящем телефоне ещё не проверяли."), "foot")); l.addStretch(); s.logo = QLabel(); s.logo.setAlignment(Qt.AlignmentFlag.AlignCenter); q = QPixmap(LOGO).scaledToWidth(260, Qt.TransformationMode.SmoothTransformation); q.setDevicePixelRatio(2); s.logo.setPixmap(q); l.addWidget(s.logo); l.addStretch()
        for k in s.c: s.c[k].clicked.connect(getattr(s, "do_" + k))
        # running task
        s.p_task, l = s.page(); s.head = label("", "big"); l.addWidget(s.head); s.bar = Bar(); l.addWidget(s.bar); s.scroll = QScrollArea(); s.scroll.setWidgetResizable(True); s.scroll.viewport().setObjectName("clear"); s.scroll.viewport().setStyleSheet("#clear{background:transparent}"); l.addWidget(s.scroll, 1)
        s.log = QPlainTextEdit(); s.log.setReadOnly(True); s.log.setMaximumBlockCount(5000); s.log.hide(); l.addWidget(s.log, 1); s.foot = label("", "foot"); l.addWidget(s.foot); s.btn = QPushButton(); s.btn.clicked.connect(s.button); l.addWidget(s.btn)
        # DFU mode
        s.p_dfu, l = s.page(); l.setSpacing(8); s.d1 = label("", "big"); s.d1.setAlignment(Qt.AlignmentFlag.AlignCenter); s.d1.setMinimumHeight(52); l.addWidget(s.d1); s.pic = Phone(); l.addWidget(s.pic, 0, Qt.AlignmentFlag.AlignCenter); s.d2 = label("", "foot"); s.d2.setAlignment(Qt.AlignmentFlag.AlignCenter); l.addWidget(s.d2); l.addStretch()
        s.dgo = QPushButton(T("I am holding both: count", "Держу обе, считай")); s.dgo.clicked.connect(s.dfu_go); l.addWidget(s.dgo)
        # erase
        s.p_ask, l = s.page(); s.e1 = label("", "big"); l.addWidget(s.e1); s.e2 = QVBoxLayout(); l.addLayout(s.e2); l.addStretch(); s.sl = Slider(""); s.sl.done.connect(s.erase); l.addWidget(s.sl)
        s.no = QPushButton(T("Cancel", "Отмена")); s.no.clicked.connect(s.cancel); l.addWidget(s.no)
    def show_page(s, w, title, back, details=False): s.st.setCurrentWidget(w); s.nav.t.setText(title); s.nav.b.setVisible(back); s.nav.r.setVisible(details)
    def home(s):
        ok = ready(); s.c["setup"].sub(T("Done", "Готово") if ok else T("Downloads 5.7 GB and builds; no phone needed", "Скачает 5,7 ГБ и соберёт, телефон не нужен"))
        for k in ("install", "boot"): s.c[k].setEnabled(ok)
        s.show_page(s.p_home, "Sundance", False)
    def tick(s):
        s.ph.setText(phone()[1])
        for f, size in s.dl.items(): # downloads: progress from the size of the unfinished file
            if size > 0:
                try: n = os.path.getsize(f"{ROOT}/ipsw/{f}.part")
                except OSError: continue
                s.rows["dl"].sub(f"{f.split('_')[0]}: {n / 1e6:.0f} / {size / 1e6:.0f} " + T("MB", "МБ"))
    # tasks
    def run(s, kind, title, args, rows):
        s.kind = kind; s.title = title; s.cancelled = False; s.writing = False; s.rows = {}; s.dl = {}; s.last = []; s.log.clear(); s.nav.r.setChecked(False); s.bar.set(0); s.bar.setVisible(kind != "check"); s.foot.setText("")
        for k, a, b in rows: s.rows[k] = Cell(T(a, b))
        s.refill(); s.head.setText({"setup": T("Downloading and building", "Скачиваю и собираю"), "check": T("Checking", "Проверяю"), "app": T("Installing", "Устанавливаю"), "boot": T("Starting", "Запускаю"), "install": T("Installing iOS 6", "Ставлю iOS 6")}[kind])
        s.btn.setText(T("Stop", "Остановить")); s.btn.setEnabled(True); s.show_page(s.p_task, title, False, True); s.job = Job(args, s); s.job.line.connect(s.on_line); s.job.event.connect(s.on_event); s.job.ask.connect(s.on_ask); s.job.ended.connect(s.on_end)
    def refill(s):
        w = QWidget(); w.setObjectName("clear"); l = QVBoxLayout(w); l.setContentsMargins(0, 0, 0, 0)
        if s.rows: l.addWidget(group(list(s.rows.values())))
        l.addStretch(); s.scroll.setWidget(w)
    def on_line(s, t):
        s.log.appendPlainText(t); s.last = (s.last + [t.strip()])[-4:]
        if s.kind == "check" and (m := re.match(r"\s+(ok|missing|note)\s+(.+)", t)):
            c = Cell(m[2]); c.set({"ok": "ok", "missing": "fail", "note": "note"}[m[1]]); s.rows[len(s.rows)] = c
        if m := re.match(r"\[(\d)/(\d)\] (.*)", t):
            if s.kind == "boot": s.bar.set(int(m[1]) / int(m[2]))
            r = s.rows.get(getattr(s, "phase", None)) or s.rows.get("boot"); r and r.sub(m[3])
        if s.writing and t.startswith(("clean GPT written", "Flashed")): s.writing = False; s.btn.setEnabled(True); s.foot.setText("")
    def progress(s): s.bar.set(sum(c.state == "ok" for c in s.rows.values()) / max(1, len(s.rows)))
    def on_event(s, w):
        if w[0] == "step" and w[1] in s.rows: s.rows[w[1]].set(w[2]); s.progress(); s.scroll.ensureWidgetVisible(s.rows[w[1]])
        elif w[0] == "dl" and "dl" in s.rows:
            r = s.rows["dl"]
            if w[2] == "ok": s.dl[w[1]] = 0; r.sub(""); r.set("ok" if len(s.dl) == 3 else "run")
            elif w[2] == "verify": s.dl[w[1]] = 0; r.sub(w[1].split("_")[0] + ": " + T("checking", "проверяю"))
            else: s.dl[w[1]] = int(w[2]); r.set("run"); r.sub(w[1].split("_")[0])
            s.progress()
        elif w[0] == "phase":
            for c in s.rows.values():
                if c.state == "run": c.set("ok"); c.sub("")
            s.phase = w[1]; s.rows[w[1]].set("run"); s.progress(); s.back_to_task()
        elif w[0] == "dfu": s.on_dfu(w)
    def back_to_task(s): s.show_page(s.p_task, s.title, False, True)
    def on_dfu(s, w):
        if w[1] == "ok":
            if s.st.currentWidget() is s.p_dfu: s.pic.set(False, False, "✓"); s.d1.setText(T("DFU mode. Let go.", "Режим DFU. Отпускайте.")); s.d2.setText(""); QTimer.singleShot(1500, lambda: s.st.currentWidget() is s.p_dfu and s.job and s.back_to_task())
        elif w[1] == "retry": s.d2.setText(T("Not in DFU mode. The screen must stay black. Try again, perhaps with another cable or port.", "Режим DFU не включился. Экран должен оставаться чёрным. Попробуйте ещё раз, можно с другим кабелем или портом.")); s.retry = True
        else:
            both = w[1] == "both"; s.pic.set(both, True, w[2]); s.d1.setText(T("Keep holding Power + Home", "Держите Power + Home") if both else T("Let go of Power, keep holding Home", "Отпустите Power, держите Home")); s.d2.setText(T("The screen must stay black.", "Экран должен оставаться чёрным."))
    def dfu_go(s): s.dgo.setEnabled(False); s.job and s.job.send("")
    def on_ask(s, k):
        if k == "dfu":
            s.pic.set(True, True); s.d1.setText(T("Hold Power and Home together", "Зажмите Power и Home вместе")); s.dgo.setEnabled(True); r = getattr(s, "retry", False); s.retry = False
            if not r: s.d2.setText(T("Cable connected. Start holding and press the button below at the same moment.", "Кабель подключён. Начните держать и в тот же момент нажмите кнопку внизу."))
            s.show_page(s.p_dfu, T("DFU mode", "Режим DFU"), True)
        elif k == "yes": s.job.send("yes") # already agreed on the page before
        elif k == "sudo":
            a = Alert(s, T("Administrator password", "Пароль администратора"), T("Needed to switch the computer's USB service for the iPhone.", "Нужен, чтобы переключить службу USB для iPhone."), [T("Cancel", "Отмена"), "OK"], True); r = a.exec(); t = a.f.text(); a.f.clear()
            if s.job: s.job.send(t) if r == 1 else s.job.stop()
        elif k == "erase":
            s.e1.setText(T("Erase the iPhone now?", "Стереть iPhone сейчас?")); s.warn([T("The next step writes to the phone's storage.", "Следующий шаг пишет в память телефона."), T("All data and the current iOS are lost. Do not touch the cable until it is done.", "Все данные и текущая iOS пропадут. Не трогайте кабель, пока не закончится.")]); s.show_page(s.p_ask, T("Erase", "Стирание"), False); s.asked = "erase"; s.sl.text(T("slide to erase", "сдвиньте, чтобы стереть"))
    def warn(s, ts):
        while s.e2.count(): s.e2.takeAt(0).widget().deleteLater()
        s.e2.addWidget(group([Cell(t) for t in ts]))
    def erase(s):
        if s.asked == "start": s.run("install", T("Install", "Установка"), ["install"], PHASES); return
        if s.job: s.writing = True; s.btn.setEnabled(False); s.foot.setText(T("Writing. Do not touch the cable.", "Идёт запись. Не трогайте кабель.")); s.back_to_task(); s.job.send("ERASE")
    def cancel(s):
        if s.asked == "start": s.home()
        elif s.job: s.cancelled = True; s.back_to_task(); s.job.send("no")
    def on_end(s, code):
        s.job.deleteLater(); s.job = None; s.writing = False; s.btn.setEnabled(True); code = -1 if s.cancelled and code else code; ok = code == 0
        if s.kind == "check":
            s.refill(); bad = any(c.state == "fail" for c in s.rows.values()); s.head.setText(T("Some things are missing", "Кое-чего не хватает") if bad else T("Everything is here", "Всё на месте")); s.foot.setText(T("Install the missing packages, then check again.", "Установите недостающие пакеты и проверьте ещё раз.") if bad else "")
        else:
            for c in s.rows.values():
                if c.state == "run": c.set("ok" if ok else "fail" if code > 0 else "note")
                if ok: c.sub("")
            if ok: s.bar.set(1)
            s.head.setText({"setup": T("Ready to install", "Можно устанавливать"), "app": T("Installed", "Установлено"), "boot": T("iOS 6 is starting", "iOS 6 запускается"), "install": T("iOS 6 is installed and starting", "iOS 6 установлена и запускается")}[s.kind] if ok else T("It did not work", "Не получилось") if code > 0 else T("Stopped", "Остановлено"))
            s.foot.setText("" if ok or code < 0 else "\n".join(s.last))
        s.foot.setMinimumHeight(s.foot.heightForWidth(s.btn.width()) if s.foot.text() else 0)
        s.btn.setText(T("Done", "Готово")); s.back_to_task()
    def button(s):
        if s.job: s.leave()
        else: s.home()
    def leave(s):
        if not s.job: return s.home()
        if Alert(s, T("Stop?", "Остановить?"), T("Finished steps are kept.", "Готовые шаги сохранятся.") if s.kind == "setup" else "", [T("Go on", "Продолжить"), T("Stop", "Остановить")]).exec() == 1 and s.job and not s.writing: s.job.stop()
    def do_check(s): s.run("check", T("This computer", "Компьютер"), ["check"], [])
    def do_setup(s): s.run("setup", T("Prepare", "Подготовка"), ["setup"], STEPS)
    def do_boot(s): s.phase = "boot"; s.run("boot", T("Start", "Запуск"), ["boot"], [("boot", "iPhone", "iPhone")]); s.rows["boot"].set("run")
    def do_install(s):
        s.asked = "start"; s.sl.text(T("slide to begin", "сдвиньте, чтобы начать")); s.e1.setText(T("This erases the whole iPhone", "Это сотрёт весь iPhone"))
        s.warn([T("iOS, photos and all other data are deleted.", "Удалятся iOS, фото и все остальные данные."), T("iOS 6 then starts only with this computer, after every power-off.", "iOS 6 потом запускается только с этого компьютера, после каждого выключения."), T("The way back is a full restore to the latest iOS 12.", "Обратно можно только полной прошивкой на последнюю iOS 12."),
                T("Turn off Find My iPhone first and charge above half.", "Сначала выключите «Найти iPhone» и зарядите больше половины."), T("The storage is only looked at first. You are asked again before anything is written.", "Сначала память только осматривается. Перед записью будет ещё один вопрос.")]); s.show_page(s.p_ask, T("Install", "Установка"), True)
    def do_app(s, files=None):
        files = files or QFileDialog.getOpenFileNames(s, T("Choose apps", "Выберите приложения"), os.path.expanduser("~"), "IPA (*.ipa *.IPA)")[0]
        if files: n = ", ".join(map(os.path.basename, files)); s.phase = "app"; s.run("app", T("Apps", "Приложения"), ["app", *files], [("app", n, n)]); s.rows["app"].set("run")
    def dragEnterEvent(s, e):
        if not s.job and s.ipas(e): e.acceptProposedAction()
    def dropEvent(s, e): f = s.ipas(e); f and not s.job and QTimer.singleShot(0, lambda: s.do_app(f))
    def ipas(s, e): return [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(".ipa")]
    def closeEvent(s, e):
        if s.writing: Alert(s, T("The phone is being written", "Идёт запись в телефон"), T("Closing now would leave it half installed.", "Если закрыть сейчас, установка останется недоделанной."), ["OK"]).exec(); return e.ignore()
        if s.job and Alert(s, T("Stop and close?", "Остановить и закрыть?"), "", [T("Go on", "Продолжить"), T("Close", "Закрыть")]).exec() != 1: return e.ignore()
        if s.job: s.job.stop()
        e.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv); app.setApplicationName("Sundance"); app.setWindowIcon(icon()); app.setStyle("Fusion"); app.setStyleSheet(CSS); w = Main(); w.show(); w.setFocus(); sys.exit(app.exec())
