"""Palette preferences affect only the Qt interface."""

from pathlib import Path
from string import Template
from PySide6.QtCore import QSettings, Qt, QSize, QRectF
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QLinearGradient
from PySide6.QtWidgets import QApplication, QComboBox

BASE = Path(__file__).resolve().parent
KEYS = "bg panel field border ink muted accent end on canvas hover track dim".split()
THEMES = {
    "Kehribar": "141215 201d20 2d282a 483b34 fff5ea c6bab3 ff9437 ffcc46 281708 110f10 42352c 574433 958780",
    "Okyanus": "0c1321 141f31 202e45 334862 f0f6ff acbfd7 64b6ff 75e6ff 081c36 080e1b 263b58 3b516d 8094b1",
    "Orkide": "181322 241d32 332943 513e68 f7f1ff cabcdc bf95ff f59ace 22132e 100d19 46325a 604a73 9e8bb7",
    "Nane": "0c1919 142526 1a3433 31514e f2fffc a9c9c2 54e0b3 a4f5ba 06281c 081212 284940 3e6157 839f9c",
    "Gül": "1c1119 2b1b25 3a2632 5c3849 fff1f6 d6b9c5 ff859e ffbe91 301220 130d13 4e2e40 644052 ac8596",
    "Porselen": "f3f0ec fffdfa f6f2ed dcd3c9 251e1a 62584f a64209 903306 ffffff f6f2eb f4e5d5 c9bbae 807568",
}
DEFAULT = next(iter(THEMES))
COLORS = {
    name: dict(zip(KEYS, ["#" + s for s in text.split()], strict=True))
    for name, text in THEMES.items()
}


def settings():
    return QSettings(
        QSettings.IniFormat, QSettings.UserScope, "GimbalFlow", "GimbalFlow"
    )


def saved():
    name = settings().value("appearance/theme", DEFAULT, type=str)
    return name if name in THEMES else DEFAULT


def palette():
    return COLORS.get(QApplication.instance().property("flowTheme"), COLORS[DEFAULT])


def apply(name, save=True):
    if name not in THEMES:
        name = DEFAULT
    app = QApplication.instance()
    app.setProperty("flowTheme", name)
    style = Template((BASE / "theme.css").read_text(encoding="utf-8"))
    app.setStyleSheet(
        style.substitute(
            **COLORS[name],
            variant="_light" if name == "Porselen" else "",
            font=app.font().family(),
        )
    )
    for w in app.topLevelWidgets():
        w.update()
    if save:
        store = settings()
        store.setValue("appearance/theme", name)
        store.sync()


def picker():
    box = QComboBox()
    box.setObjectName("themes")
    box.setAccessibleName("Tema")
    box.setToolTip("Arayüz teması • Seçiminiz otomatik kaydedilir")
    box.setIconSize(QSize(18, 18))
    for name, p in COLORS.items():
        swatch = QPixmap(40, 40)
        swatch.fill(Qt.transparent)
        pen = QPainter(swatch)
        pen.setRenderHint(QPainter.Antialiasing)
        grad = QLinearGradient(2, 4, 36, 37)
        grad.setColorAt(0, QColor("#fff8ea" if name == "Porselen" else p["accent"]))
        grad.setColorAt(1, QColor(p["end"]))
        pen.setBrush(grad)
        pen.setPen(Qt.NoPen)
        pen.drawEllipse(QRectF(3, 3, 34, 34))
        pen.end()
        box.addItem(QIcon(swatch), name)
    box.setCurrentText(saved())
    box.currentTextChanged.connect(apply)
    return box
