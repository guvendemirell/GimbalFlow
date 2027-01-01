"""GimbalFlow • Cross-platform desktop."""

from pathlib import Path
import sys, os, threading
from PySide6.QtWidgets import *
from PySide6.QtCore import (
    Qt,
    QRect,
    QTimer,
    QSize,
    QUrl,
    QStandardPaths,
    Signal,
    Slot,
    QPoint,
)
from PySide6.QtGui import (
    QIcon,
    QPixmap,
    QPainter,
    QColor,
    QPen,
    QDesktopServices,
    QFont,
)
from support import BASE, Worker, metrics
from media_tools import findff, MISSING
import effects, hardware, themes
import cv2
import numpy as np
from motion import PROFILES


def label(text, style="meta"):
    x = QLabel(text)
    x.setObjectName(style)
    return x


def button(text, fn, style=""):
    x = QPushButton(text)
    x.setObjectName(style)
    x.clicked.connect(lambda checked=False: fn())
    x.setCursor(Qt.PointingHandCursor)
    return x


def combo(items):
    x = QComboBox()
    x.addItems(items)
    return x


def row(parent, *widgets):
    box = QHBoxLayout()
    box.setSpacing(8)
    for x in widgets:
        if x is None:
            box.addStretch()
        elif isinstance(x, tuple):
            box.addWidget(*x)
        else:
            box.addWidget(x)
    parent.addLayout(box)
    return box


def panel(parent, weight=0, margin=14):
    x = QFrame()
    x.setObjectName("panel")
    parent.addWidget(x, weight)
    box = QVBoxLayout(x)
    box.setSpacing(10)
    box.setContentsMargins(margin, margin, margin, margin)
    return box


def timecode(t):
    return f"{int(t) // 60:02}:{int(t) % 60:02}.{int(t * 10) % 10}"


def pix(data):
    p = QPixmap()
    p.loadFromData(data)
    return p


class Screen(QWidget):
    chosen = Signal(object)
    browseRequested = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(270, 160)
        self.wordmark = QPixmap(str(BASE / "wordmark.png"))
        self.first = QPixmap()
        self.second = QPixmap()
        self.split = 0.5
        self.mode = 0
        self.aim = False
        self.target = None
        self.area = QRect()
        self.setCursor(Qt.PointingHandCursor)

    def display(self, a, b=None):
        self.first = pix(a)
        self.setCursor(
            Qt.PointingHandCursor if self.first.isNull() else Qt.SplitHCursor
        )
        self.second = pix(b) if b else QPixmap()
        self.update()

    def paintEvent(self, event):
        q = QPainter(self)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        pal = themes.palette()
        q.fillRect(
            self.rect(), QColor(pal["canvas"] if self.first.isNull() else "#0c0c0e")
        )

        def draw(pm, r):
            z = pm.size().scaled(r.size(), Qt.KeepAspectRatio)
            a = QRect(QPoint(0, 0), z)
            a.moveCenter(r.center())
            q.drawPixmap(a, pm)
            return a

        def badge(x, y, title):
            q.setPen(Qt.NoPen)
            q.setBrush(QColor(8, 16, 23, 218))
            q.drawRoundedRect(x, y, 86, 25, 5, 5)
            q.setPen(QColor("#e0f8f4"))
            q.drawText(QRect(x, y, 86, 25), Qt.AlignCenter, title)

        if self.first.isNull():
            self.area = QRect()
            radius = min(264, self.height() - 70, self.width() - 44)
            rect = QRect(
                (self.width() - radius) // 2,
                (self.height() - radius - 46) // 2,
                radius,
                radius,
            )
            q.drawPixmap(rect, self.wordmark)
            q.setPen(QColor(pal["ink"]))
            q.setFont(QFont(QApplication.font().family(), 12, QFont.DemiBold))
            q.drawText(
                QRect(0, rect.bottom(), self.width(), 28),
                Qt.AlignCenter,
                "Videoyu buraya sürükle",
            )
            q.setPen(QColor(pal["muted"]))
            q.setFont(QFont(QApplication.font().family(), 10))
            q.drawText(
                QRect(0, rect.bottom() + 29, self.width(), 22),
                Qt.AlignCenter,
                "veya dosya seçmek için tıkla",
            )
            return
        if self.mode == 1 and not self.second.isNull():
            half = self.width() // 2
            draw(self.first, QRect(0, 0, half - 2, self.height()))
            draw(self.second, QRect(half + 2, 0, half - 2, self.height()))
            badge(10, 10, "ÖNCE")
            badge(half + 12, 10, "SONRA")
            return
        self.area = draw(self.first, self.rect())
        a = self.area
        if not self.second.isNull() and self.mode != 2:
            x = a.left() + int(self.split * a.width()) if self.mode == 0 else a.left()
            q.save()
            q.setClipRect(x, 0, self.width() - x, self.height())
            q.drawPixmap(a, self.second)
            q.restore()
            badge(a.right() - 96, a.top() + 10, "SONRA")
            if self.mode == 0:
                q.setPen(QPen(QColor(pal["accent"]), 2))
                q.drawLine(x, a.top(), x, a.bottom())
                q.setBrush(QColor(pal["canvas"]))
                q.drawEllipse(QPoint(x, a.center().y()), 15, 15)
                q.drawText(
                    QRect(x - 15, a.center().y() - 15, 30, 30), Qt.AlignCenter, "‹ ›"
                )
                badge(a.left() + 10, a.top() + 10, "ÖNCE")
        else:
            badge(a.left() + 10, a.top() + 10, "KAYNAK")
        if self.target:
            q.setBrush(Qt.NoBrush)
            q.setPen(QPen(QColor(pal["end"]), 2))
            q.drawEllipse(
                QPoint(
                    a.x() + round(a.width() * self.target[0]),
                    a.y() + round(a.height() * self.target[1]),
                ),
                20,
                20,
            )

    def mousePressEvent(self, e):
        if self.first.isNull() and e.button() == Qt.LeftButton:
            self.browseRequested.emit()
            return
        a = self.area
        if not a.contains(e.position().toPoint()):
            return
        x = (e.position().x() - a.x()) / max(1, a.width())
        if self.aim:
            self.aim = False
            self.target = (x, (e.position().y() - a.y()) / a.height())
            self.chosen.emit(self.target)
        else:
            self.split = x
        self.update()

    def mouseMoveEvent(self, e):
        if not self.aim and self.mode == 0:
            self.split = max(
                0.01,
                min(
                    0.99, (e.position().x() - self.area.x()) / max(1, self.area.width())
                ),
            )
            self.update()


class Graph(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(42)
        self.values = []

    def paintEvent(self, e):
        p = QPainter(self)
        pal = themes.palette()
        p.fillRect(self.rect(), QColor(pal["bg"]))
        if not self.values:
            p.setPen(QColor(pal["muted"]))
            p.drawText(
                self.rect(),
                Qt.AlignCenter,
                "Titreşim grafiği için Analiz et düğmesine basın",
            )
            return
        step = self.width() / len(self.values)
        peak = max(0.01, max(self.values))
        for i, v in enumerate(self.values):
            h = max(2, int(36 * v / peak))
            p.fillRect(
                int(i * step),
                40 - h,
                max(1, int(step) - 1),
                h,
                QColor("#ec654d" if h > 29 else pal["accent"]),
            )


class Main(QMainWindow):
    telemetry = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("GimbalFlow  •  2.1.0")
        self.setWindowIcon(QIcon(str(BASE / "icon.png")))
        self.resize(1210, 810)
        self.setAcceptDrops(True)
        self.inputs = []
        self.gyro = None
        self.worker = None
        self.pairs = []
        self.checks = {}
        self.total = 0
        self.dest = str(
            Path(
                QStandardPaths.writableLocation(QStandardPaths.MoviesLocation)
                or Path.home()
            )
            / "GimbalFlow"
        )
        self.player = QTimer(self)
        self.player.setInterval(50)
        self.player.timeout.connect(self.nextframe)
        frame = QWidget()
        self.setCentralWidget(frame)
        root = QVBoxLayout(frame)
        root.setContentsMargins(18, 12, 18, 14)
        root.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(
            QPixmap(str(BASE / "icon.png")).scaled(
                60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        logo.setFixedSize(60, 54)
        logo.setAlignment(Qt.AlignCenter)
        self.theme = themes.picker()
        self.hw = label("Yerel işleme", "mint")
        self.add = button("＋  Video ekle", self.browse, "add")
        self.test = button("Kartımı test et", lambda: self.launch("test"))
        self.hw.setMaximumWidth(318)
        self.hw.setMinimumWidth(0)
        self.hw.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.demo = button(
            "Örnekler",
            lambda: self.load(
                [str(BASE / "Yuruyus.mp4"), str(BASE / "Ornek.mp4")], True
            ),
        )
        row(
            root,
            logo,
            label('Gimbal<span style="color:#ee890e">Flow</span>', "brand"),
            label("2.1.0"),
            None,
            self.hw,
            None,
            label("Tema"),
            self.theme,
            self.test,
            self.demo,
            self.add,
        )
        body = QHBoxLayout()
        body.setSpacing(13)
        root.addLayout(body, 1)
        left = panel(body, 1)
        self.choose = combo([])
        self.choose.setMinimumWidth(115)
        self.choose.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.choose.currentIndexChanged.connect(self.newvideo)
        self.remove = button("Çıkar", self.removevideo)
        self.details = label("MP4   MOV   AVI   MKV")
        row(left, label("Kuyruk", "title"), (self.choose, 1), self.remove, self.details)
        self.screen = Screen()
        self.screen.browseRequested.connect(self.add.click)
        self.screen.chosen.connect(self.aimed)
        left.addWidget(self.screen, 1)
        self.compare = combo(["Kaydırmalı", "Yan yana", "Önce", "Sonra"])
        self.compare.currentIndexChanged.connect(self.mode)
        self.compare.setCurrentIndex(1)
        self.saved_path = None
        self.play = button("▶︎", self.toggle)
        self.play.setEnabled(False)
        self.line = QSlider(Qt.Horizontal)
        self.line.setRange(0, 0)
        self.line.valueChanged.connect(self.showframe)
        self.line.sliderReleased.connect(self.scrub)
        self.clock = label("00:00.0 / 00:00.0")
        row(left, self.play, (self.line, 1), self.clock, self.compare)
        self.graph = Graph()
        left.addWidget(self.graph)
        self.start = QDoubleSpinBox()
        self.end = QDoubleSpinBox()
        for field in [self.start, self.end]:
            field.setDecimals(2)
            field.setSuffix(" sn")
            field.setRange(0, 999999)
            field.setMaximumWidth(118)
        self.end.setSpecialValueText("Sonuna dek")
        self.start.editingFinished.connect(self.scrubstart)
        self.scan = button("Analiz et", lambda: self.launch("analyze"))
        self.preview = button("4 sn önizle", lambda: self.launch("preview"))
        row(
            left,
            label("Başla"),
            self.start,
            label("Bitir"),
            self.end,
            None,
            self.scan,
            self.preview,
        )
        right = panel(body, 0, 12)
        right.parentWidget().setFixedWidth(378)
        row(
            right,
            label("İşleme ayarları", "title"),
            None,
            button("Sıfırla", self.reset),
        )
        self.tabs = QTabWidget()
        right.addWidget(self.tabs, 1)
        a = self.page("Sabitleme")
        b = self.page("Görüntü")
        fxpage = self.page("Efektler")
        c = self.page("Donanım")
        self.buildfx(fxpage)
        self.profile = combo(list(PROFILES))
        a.addWidget(label("Çekim modu"))
        a.addWidget(self.profile)
        self.power = self.slider(a, "Sabitleme gücü", 100, 100)
        self.crop = self.slider(a, "En fazla kırpma", 25, 6)
        for key, text, on in [
            ("l1", "vid.stab ile kamera yolu (L1)", True),
            ("ai", "Yapay zekâ desteği", True),
            ("jelly", "Jöle düzeltme", True),
            ("horizon", "Ufuk çizgisini düzelt", False),
            ("edges", "Önceki kareyle kenar tamamlama", False),
            ("sensor", "Jiroskop verisini kullan", True),
        ]:
            self.option(a, key, text, on)
        self.checks["l1"][0].setToolTip(
            "Hareketli çekimlerde kırpma sınırına uyarak sarsıntıyı azaltır. Sabit kadraj ve Tripod kendi yöntemlerini kullanır."
        )
        self.aim = button("Nesne seç", self.arm)
        self.aim.setCheckable(True)
        self.gbutton = button("Jiroskop dosyası", self.gfile)
        row(a, self.aim, self.gbutton)
        self.note = label("Nesne takibi için başlangıç karesinde bir noktaya tıklayın.")
        self.note.setWordWrap(True)
        a.addWidget(self.note)
        a.addStretch()
        self.sizebox = combo(["Kaynak boyutu", "Full HD  ·  1080p", "Ultra HD  ·  4K"])
        b.addWidget(label("Çıkış çözünürlüğü"))
        b.addWidget(self.sizebox)
        for key, text in [
            ("detail", "Büyütmede AI ayrıntı desteği"),
            ("noise", "Gürültü giderme"),
            ("deblur", "Hafif bulanıklık azaltma"),
            ("sharp", "Keskinleştirme"),
            ("color", "Otomatik renk ve pozlama"),
            ("flicker", "Işık titremesi giderme"),
            ("fps60", "60 FPS hareket enterpolasyonu"),
        ]:
            self.option(b, key, text, False)
        self.tip(
            b,
            "60 FPS seçeneği yavaş olabilir. Çözünürlük değişimi oranı korur. Çıktı 8 bit SDR, H.264 ve varsa AAC ses içerir.",
        )
        b.addStretch()
        self.inventory = label("Ekran kartı ve kodlayıcılar sınanıyor…", "mint")
        self.inventory.setWordWrap(True)
        c.addWidget(self.inventory)
        self.enc_modes = [hardware.AUTO] + hardware.options() + [0]
        self.encoder = combo(
            ["Otomatik"] + [hardware.NAMES[i] for i in self.enc_modes[1:]]
        )
        c.addWidget(label("H.264 kodlayıcı"))
        c.addWidget(self.encoder)
        mac = sys.platform == "darwin"
        self.option(
            c,
            "cuda",
            "GPU ile AI ve düzeltme  ·  " + ("Metal" if mac else "CUDA / OpenCL"),
            True,
        )
        for key, text, on in [
            ("fp16", "NVIDIA  ·  Karma FP16", True),
            ("flow", "NVIDIA Optical Flow", True),
            ("trt", "TensorRT 10 (harici)", False),
        ]:
            self.option(c, key, text, on and not mac)
            self.checks[key][0].setVisible(not mac)
        self.option(
            c, "nvdec", ("VideoToolbox" if mac else "NVDEC") + " ile video çözme", True
        )
        self.option(c, "eco", "Dizüstü modu", True)
        self.tip(
            c,
            "Otomatik seçim, kısa bir kodlama denemesi yapar. GPU ile sabitleme ayrı sınanır. Desteklenmeyen işlemler için işlemci kullanılır.",
        )
        if not mac:
            self.tip(
                c,
                "FP16, Optical Flow ve isteğe bağlı TensorRT 10 yalnızca uyumlu NVIDIA kartlarında çalışır.",
            )
        c.addStretch()
        self.batch = QCheckBox("Tüm kuyruğu işle")
        right.addWidget(self.batch)
        self.folder = button("Kayıt klasörü", self.directory)
        row(right, self.folder, button("Klasörü aç", self.openfolder))
        self.path = label("")
        right.addWidget(self.path)
        self.showpath()
        bottom = panel(root, 0, 12)
        self.status = label(
            "Videoyu sürükleyip bırakın veya örnek klibi deneyin.", "title"
        )
        self.info = label(
            "FFmpeg ve ffprobe hazır   ·   Yerel işleme" if findff() else MISSING
        )
        for x in (self.status, self.info):
            x.setMinimumWidth(1)
            x.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.pause = button("Duraklat", self.togglepause)
        self.stop = button("İptal", self.cancel)
        self.go = button("MP4 dışa aktar  →", lambda: self.launch("export"), "go")
        summary = QVBoxLayout()
        summary.addWidget(self.status)
        summary.addWidget(self.info)
        buttons = row(bottom, self.pause, self.stop, self.go)
        buttons.insertLayout(0, summary, 1)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        bottom.addWidget(self.bar)
        self.busy(False)
        self.telemetry.connect(self.hw.setText)
        self.detected.connect(self.show_hardware)
        threading.Thread(target=self.detect, daemon=True).start()
        self.stats = QTimer(self)
        self.stats.timeout.connect(self.refresh)
        self.stats.start(5000)
        self.refresh()

    detected = Signal(str)

    def detect(self):
        try:
            self.detected.emit(hardware.summary(findff()))
        except RuntimeError:
            pass

    def show_hardware(self, text):
        self.inventory.setText(text)
        self.hw.setToolTip(text)
        self.hw.setText(
            text.splitlines()[-1].replace("Otomatik kodlayıcı · ", "Otomatik  ·  ")
        )

    def refresh(self):
        def fetch():
            text = metrics()
            if text:
                try:
                    self.telemetry.emit(text)
                except RuntimeError:
                    pass

        threading.Thread(target=fetch, daemon=True).start()

    def page(self, text):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        page = QWidget()
        page.setObjectName("page")
        scroll.setWidget(page)
        self.tabs.addTab(scroll, text)
        box = QVBoxLayout(page)
        box.setContentsMargins(4, 12, 8, 6)
        box.setSpacing(8)
        return box

    def buildfx(self, box):
        self.fxposter = None
        self.cube = ""
        self.fxTimer = QTimer(self)
        self.fxTimer.setSingleShot(True)
        self.fxTimer.timeout.connect(self.fxsample)
        self.fxControls = {}
        self.fxLabels = {}
        self.option(box, "fx_only", "Sabitlemeden yalnızca efekt uygula", False)
        self.effect1 = combo(effects.EFFECTS)
        self.effect2 = combo(effects.EFFECTS)
        row(box, label("Efekt 1", "mint"), (self.effect1, 1))
        self.fxs(box, "fx_mix", "Şiddet", 0, 100, 75)
        row(box, label("Efekt 2", "mint"), (self.effect2, 1))
        self.fxs(box, "fx2_mix", "Şiddet", 0, 100, 50)
        self.fxs(box, "fx_speed", "Hız", 25, 300, 100)
        self.fxStart = QDoubleSpinBox()
        self.fxDuration = QDoubleSpinBox()
        for x in (self.fxStart, self.fxDuration):
            x.setRange(0, 99999)
            x.setSuffix(" sn")
            x.setDecimals(2)
            x.setSingleStep(0.25)
            x.setMinimumWidth(82)
            x.valueChanged.connect(self.fxqueue)
        self.fxDuration.setSpecialValueText("Sonuna")
        row(box, label("Başla"), (self.fxStart, 1), label("Süre"), (self.fxDuration, 1))
        self.tip(box, "İki efekt için ortak zaman, seçilen bölümün başından sayılır.")
        self.look = combo(list(effects.LOOKS) + [effects.LUT])
        row(box, label("Renk", "mint"), (self.look, 1))
        self.cubeBtn = button("LUT yükle  ·  .cube", self.pickcube)
        box.addWidget(self.cubeBtn)
        self.fxs(box, "grade_mix", "Renk şiddeti", 0, 100, 100)
        for key, text in [
            ("exposure", "Pozlama"),
            ("contrast", "Kontrast"),
            ("saturation", "Doygunluk"),
            ("warmth", "Sıcaklık"),
        ]:
            self.fxs(box, key, text, -100, 100, 0)
        self.tip(
            box, "OpenColorIO 2.6   ·   Renk ayarları tüm seçili bölüme uygulanır."
        )
        box.addWidget(button("Efektleri ve renkleri sıfırla", self.resetfx))
        for x in (self.effect1, self.effect2, self.look):
            x.currentIndexChanged.connect(self.fxqueue)
        self.tabs.currentChanged.connect(self.fxTab)
        box.addStretch()

    def fxTab(self, index):
        if not self.fxposter or self.pairs or self.worker or self.screen.aim:
            return
        if index == 2:
            self.fxqueue()
        else:
            self.fxTimer.stop()
            self.screen.display(self.fxposter)
            if self.status.text().startswith("Efekt örneği"):
                self.status.setText("Klip hazır")
                self.info.setText(
                    "Video önizlemesi için 4 sn önizle düğmesini kullanın."
                )

    def fxs(self, box, key, text, lo, hi, default):
        val = QSlider(Qt.Horizontal)
        val.setRange(lo, hi)
        val.setValue(default)
        view = label("", "mint")
        view.setFixedWidth(44)
        title = label(text)
        title.setMinimumWidth(82)
        row(box, title, (val, 1), view)
        self.fxControls[key] = (val, default)

        def change(n):
            view.setText(
                f"{n / 100:.2f}×"
                if key == "fx_speed"
                else (f"%{n}" if lo == 0 else f"{n:+}")
            )
            self.fxqueue()

        val.valueChanged.connect(change)
        change(default)

    def fxconfig(self):
        return dict(
            look=self.look.currentText(),
            fx=self.effect1.currentText(),
            fx2=self.effect2.currentText(),
            cube=self.cube,
            fx_start=self.fxStart.value(),
            fx_duration=self.fxDuration.value(),
            **{k: x.value() for k, (x, _) in self.fxControls.items()},
        )

    def pickcube(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "3D renk tablosu seç", "", "LUT (*.cube *.CUBE)"
        )
        if path:
            self.cube = path
            self.cubeBtn.setText("LUT  ·  " + Path(path).name[:26])
            self.cubeBtn.setToolTip(path)
            self.look.setCurrentText(effects.LUT)
            self.fxqueue()

    def resetfx(self):
        self.cube = ""
        self.cubeBtn.setText("LUT yükle  ·  .cube")
        self.cubeBtn.setToolTip("")
        for item in (self.effect1, self.effect2, self.look):
            item.setCurrentIndex(0)
        for x, v in self.fxControls.values():
            x.setValue(v)
        self.fxStart.setValue(0)
        self.fxDuration.setValue(0)
        self.checks["fx_only"][0].setChecked(False)
        self.fxqueue()

    def fxqueue(self, *args):
        if self.fxposter and not self.worker and not self.screen.aim:
            self.fxTimer.start(140)

    def fxsample(self):
        if self.worker or not self.fxposter or self.screen.aim:
            return
        if self.pairs:
            self.clearpreview()
            self.line.setRange(0, round(self.total * 100))
            self.line.setValue(round(self.currentStart * 100))
        try:
            stack = effects.Stack(self.fxconfig())
            if not stack.description:
                self.screen.display(self.fxposter)
                self.status.setText("Klip hazır")
                self.info.setText("Renk ve efekt seçilmedi.")
                return
            img = cv2.imdecode(np.frombuffer(self.fxposter, np.uint8), cv2.IMREAD_COLOR)
            offset = (
                min(0.36, self.fxDuration.value() * 0.5)
                if self.fxDuration.value()
                else 0.36
            )
            after = stack.render(img, self.fxStart.value() + offset)
            self.screen.display(
                self.fxposter,
                cv2.imencode(".jpg", after, [cv2.IMWRITE_JPEG_QUALITY, 95])[
                    1
                ].tobytes(),
            )
            if self.compare.currentIndex() == 2:
                self.compare.setCurrentIndex(1)
            self.status.setText("Efekt örneği   ·   Sabit kare")
            self.info.setText("Hareketi görmek için 4 sn önizle düğmesini kullanın.")
        except Exception as exc:
            self.screen.display(self.fxposter)
            self.status.setText("Efekt önizlenemedi")
            self.info.setText(str(exc))

    def option(self, layout, key, title, on):
        x = QCheckBox(title)
        x.setChecked(on)
        layout.addWidget(x)
        self.checks[key] = (x, on)

    def tip(self, box, text):
        x = label(text)
        x.setWordWrap(True)
        box.addWidget(x)

    def slider(self, box, title, limit, value):
        v = label("", "mint")
        row(box, label(title), None, v)
        x = QSlider(Qt.Horizontal)
        x.setRange(0, limit)
        x.valueChanged.connect(lambda i: v.setText(f"%{i}"))
        x.setValue(value)
        box.addWidget(x)
        return x

    def reset(self):
        if self.worker:
            return
        for x, state in self.checks.values():
            x.setChecked(state)
        for x in [self.profile, self.sizebox, self.encoder]:
            x.setCurrentIndex(0)
        self.resetfx()
        self.power.setValue(100)
        self.crop.setValue(6)
        self.gyro = None
        self.gbutton.setText("Jiroskop dosyası")
        self.unarm()

    def directory(self):
        dest = QFileDialog.getExistingDirectory(self, "Kayıt klasörü", self.dest)
        if dest:
            self.dest = dest
            self.showpath()

    def showpath(self):
        self.path.setText(
            self.path.fontMetrics().elidedText(self.dest, Qt.ElideMiddle, 305)
        )
        self.path.setToolTip(self.dest)

    def openfolder(self):
        try:
            Path(self.dest).mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.dest))
        except OSError as err:
            self.status.setText(str(err))

    def browse(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Video ekle",
            "",
            "Video (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.mts *.m2ts);;Tümü (*)",
        )
        self.load(paths)

    def dragEnterEvent(self, e):
        if not self.worker and e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        if not self.worker:
            self.load([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def load(self, paths, demo=False):
        if self.worker or not paths:
            return
        if not findff():
            self.status.setText(MISSING)
            return
        self.choose.blockSignals(True)
        example = str(BASE / "Ornek.mp4")
        if not demo and set(self.inputs).issubset({example, str(BASE / "Yuruyus.mp4")}):
            self.inputs = []
            self.choose.clear()
        for f in paths:
            if Path(f).is_file() and f not in self.inputs:
                self.inputs.append(f)
                self.choose.addItem(Path(f).name, f)
        self.choose.setCurrentIndex(
            self.choose.findData(paths[0]) if paths[0] in self.inputs else 0
        )
        self.choose.blockSignals(False)
        self.newvideo()

    def removevideo(self):
        i = self.choose.currentIndex()
        if i < 0:
            return
        self.inputs.pop(i)
        self.choose.blockSignals(True)
        self.choose.removeItem(i)
        self.choose.blockSignals(False)
        self.newvideo()

    def newvideo(self, *args):
        self.gyro = None
        self.gbutton.setText("Jiroskop dosyası")
        self.start.setValue(0)
        self.end.setValue(0)
        self.unarm()
        self.clearpreview()
        self.graph.values = []
        self.graph.update()
        self.total = 0
        self.details.setText("")
        self.fxposter = None
        self.screen.first = QPixmap()
        self.screen.update()
        if self.inputs:
            self.launch("poster")
        else:
            self.busy(False)
            self.status.setText("Video ekleyin.")

    def clearpreview(self):
        self.player.stop()
        self.pairs = []
        self.play.setText("▶︎")
        self.play.setEnabled(False)
        self.screen.second = QPixmap()
        self.screen.update()

    def unarm(self):
        self.screen.target = None
        self.screen.aim = False
        self.aim.setChecked(False)
        self.aim.setText("Nesne seç")
        self.screen.setCursor(Qt.SplitHCursor)
        self.screen.update()

    def arm(self):
        if not self.inputs:
            self.unarm()
            self.status.setText("Önce video ekleyin.")
            return
        if self.screen.target or not self.aim.isChecked():
            self.unarm()
            return
        self.mode(2)
        self.compare.setCurrentIndex(2)
        self.screen.aim = True
        self.screen.setCursor(Qt.CrossCursor)
        self.aim.setText("Noktayı işaretle")
        self.launch("poster")

    def aimed(self, pos):
        self.aim.setText("Takibi kaldır")
        self.screen.setCursor(Qt.SplitHCursor)
        self.status.setText("Hedef seçildi. Takibi önizlemede kontrol edin.")

    def gfile(self):
        if self.gyro:
            self.gyro = None
            self.gbutton.setText("Jiroskop dosyası")
            return
        f, _ = QFileDialog.getOpenFileName(
            self, "Jiroskop", "", "Jiroskop (*.csv *.gcsv)"
        )
        if f:
            self.gyro = f
            self.gbutton.setText("Dosyayı kaldır")
            self.checks["sensor"][0].setChecked(True)

    def scrubstart(self):
        if (
            self.inputs
            and not self.worker
            and abs(getattr(self, "currentStart", 0) - self.start.value()) > 0.001
        ):
            self.unarm()
            self.launch("poster")

    def scrub(self):
        if not self.pairs and self.inputs:
            self.start.setValue(min(self.line.value() / 100, max(0, self.total - 0.08)))
            self.scrubstart()

    def mode(self, i):
        self.screen.mode = i
        self.screen.update()

    def toggle(self):
        if self.player.isActive():
            self.player.stop()
            self.play.setText("▶︎")
        elif self.pairs:
            self.player.start()
            self.play.setText("Ⅱ")

    def nextframe(self):
        if self.pairs:
            self.line.setValue((self.line.value() + 1) % len(self.pairs))

    def showframe(self, i):
        if self.pairs and i < len(self.pairs):
            self.screen.display(*self.pairs[i])
            self.clock.setText(
                timecode(i / 20) + " / " + timecode(len(self.pairs) / 20)
            )
        else:
            self.clock.setText(timecode(i / 100) + " / " + timecode(self.total))

    def config(self):
        d = {k: x.isChecked() for k, (x, _) in self.checks.items()}
        d.update(
            **self.fxconfig(),
            profile=self.profile.currentText(),
            strength=self.power.value(),
            crop=self.crop.value(),
            size=[0, 1080, 2160][self.sizebox.currentIndex()],
            encoder=self.enc_modes[self.encoder.currentIndex()],
            start=self.start.value(),
            duration=max(0, self.end.value() - self.start.value()),
            gyro=self.gyro,
            target=self.screen.target,
        )
        return d

    def busy(self, b):
        for x in [
            self.add,
            self.test,
            self.demo,
            self.choose,
            self.tabs,
            self.folder,
            self.batch,
            self.start,
            self.end,
            self.line,
            self.compare,
        ]:
            x.setEnabled(not b)
        for x in [self.go, self.preview, self.scan, self.remove]:
            x.setEnabled(not b and bool(self.inputs))
        self.pause.setVisible(b and self.worker.task not in ("poster", "test"))
        self.stop.setVisible(b)
        self.pause.setText("Duraklat")

    def togglepause(self):
        if self.worker:
            self.worker.paused = not self.worker.paused
            self.pause.setText("Sürdür" if self.worker.paused else "Duraklat")
            if self.worker.paused:
                self.status.setText("İşlem duraklatıldı")

    def cancel(self):
        if self.worker:
            self.worker.aborted = True
            self.status.setText("İptal ediliyor…")

    def launch(self, task):
        if self.worker:
            return
        if task != "test" and not self.inputs:
            return
        cfg = self.config()
        if (
            task not in ("test", "poster")
            and self.end.value()
            and self.end.value() <= self.start.value()
        ):
            self.status.setText("Bitiş zamanı başlangıçtan büyük olmalı.")
            return
        paths = [self.choose.currentData()]
        if task == "export" and self.batch.isChecked() and len(self.inputs) > 1:
            if cfg["target"] or cfg["gyro"]:
                self.status.setText(
                    "Toplu işlemden önce hedefi ve harici sensör dosyasını kaldırın."
                )
                return
            paths = list(self.inputs)
        self.fxTimer.stop()
        if task == "poster":
            self.fxposter = None
        if task == "export":
            self.saved_path = None
        if task in ("poster", "export"):
            self.clearpreview()
        self.player.stop()
        self.play.setText("▶︎")
        self.play.setEnabled(False)
        if task == "test":
            cfg = dict(eco=True, fp16=cfg["fp16"], trt=cfg["trt"])
        self.worker = Worker(task, paths, cfg, self.dest)
        self.worker.pulse.connect(self.updateprogress)
        self.worker.result.connect(self.result)
        self.worker.finished.connect(self.done)
        self.status.setText("Hazırlanıyor…")
        self.info.setText("")
        self.bar.setValue(0)
        self.busy(True)
        self.worker.start()

    @Slot(str, int, str)
    def updateprogress(self, s, p, info):
        if self.worker and not (self.worker.paused or self.worker.aborted):
            self.status.setText(f"{s}    %{p}")
            self.bar.setValue(p)
            self.info.setText(info)

    def dialog(self, title, text, saved=None):
        d = QDialog(self)
        d.setWindowTitle(title)
        d.resize(595, 410)
        layout = QVBoxLayout(d)
        box = QPlainTextEdit(text)
        box.setReadOnly(True)
        layout.addWidget(box)
        if saved:
            layout.addWidget(
                button(
                    "Kaydedilen MP4’ü aç",
                    lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(saved)),
                )
            )
        row(
            layout,
            button("Kopyala", lambda: QApplication.clipboard().setText(text)),
            None,
            button("Kapat", d.accept),
        )
        d.show()

    @Slot(str, object)
    def result(self, key, data):
        if key == "poster":
            a, w, h, fps, self.total = data
            self.fxposter = a
            self.screen.display(a)
            self.currentStart = self.start.value()
            self.details.setText(f"{w} × {h}   ·   {fps:.2f} FPS")
            self.line.setRange(0, round(self.total * 100))
            self.line.setValue(round(self.currentStart * 100))
            self.showframe(self.line.value())
            self.status.setText(
                "Hedefe tıklayın"
                if self.screen.aim
                else "Klip hazır   ·   " + timecode(self.total)
            )
            self.info.setText("Başlangıcı zaman çizelgesinden seçebilirsiniz.")
        elif key == "report":
            self.graph.values = data["graph"]
            self.graph.update()
            msg = f"{data['profile']}   ·   Kırpma %{data['crop']:.1f}   ·   {data['frames']} kare"
            if data.get("l1frames"):
                msg += "   ·   vid.stab L1"
            elif data.get("l1fallback"):
                msg += "   ·   L1 kullanılamadı"
            self.status.setText(msg)
            extra = " · ".join(data.get("used", []) + [data.get("encoder", "")])
            self.info.setText(
                extra
                or (
                    "Jiroskop kullanıldı"
                    if data["gyro"]
                    else "Analiz tamamlandı. Kaydetmek için MP4 dışa aktar düğmesini kullanın."
                )
            )
            self.graph.setToolTip(
                msg
                + f"\nSahne {data['shots']}   •   Takip {data['tracked']} kare   •   Jiroskop "
                + ("açık" if data["gyro"] else "yok veya uyuşmadı")
            )
        elif key == "output":
            self.saved_path = data
        elif key == "preview":
            data, rep = data
            self.info.setText(
                ("vid.stab L1   ·   " if rep.get("l1frames") else "")
                + f"{rep['profile']}   ·   Kırpma %{rep['crop']:.1f}   ·   "
                + " · ".join(rep["used"] + [rep["encoder"]])
            )
            self.pairs = data
            self.line.setRange(0, len(data) - 1)
            self.line.setValue(0)
            self.showframe(0)
            if self.compare.currentIndex() >= 2:
                self.compare.setCurrentIndex(1)
            self.toggle()
            self.status.setText(
                "Karşılaştırma hazır   ·   Önce ve sonra görünümünü seçebilirsiniz."
            )
        elif key in ("done", "test", "error"):
            title = {
                "done": "İşlem sonuçları",
                "test": "Kart testi",
                "error": "İşlem tamamlanamadı",
            }[key]
            self.status.setText(title)
            if key == "test":
                self.info.setText("Donanım ve kısa MP4 testi raporu")
            self.dialog(title, data, self.saved_path if key == "done" else None)
        elif key == "message":
            self.status.setText(data)
        self.bar.setValue(0 if key in ("error", "message", "poster") else 100)

    def done(self):
        self.worker.deleteLater()
        self.worker = None
        self.busy(False)
        self.play.setEnabled(bool(self.pairs))
        if (
            self.fxposter
            and not self.pairs
            and self.tabs.currentIndex() == 2
            and self.status.text().startswith("Klip hazır")
        ):
            self.fxqueue()

    def closeEvent(self, event):
        if self.worker:
            self.cancel()
            event.ignore()
            self.worker.finished.connect(self.close)
        else:
            event.accept()


def appstart():
    os.chdir(BASE)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("GimbalFlow")
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(BASE / "icon.png")))
    themes.apply(themes.saved(), False)
    win = Main()
    size = app.primaryScreen().availableGeometry()
    win.resize(min(1210, size.width() - 20), min(810, size.height() - 44))
    return app, win


if __name__ == "__main__":
    app, win = appstart()
    win.show()
    sys.exit(app.exec())
