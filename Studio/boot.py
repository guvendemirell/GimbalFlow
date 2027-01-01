import os, sys, traceback, ctypes
from pathlib import Path

base = Path(__file__).resolve().parent
try:
    os.chdir(base)
    os.environ["QT_PLUGIN_PATH"] = str(base / "runtime" / "PySide6" / "plugins")
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(
        base / "runtime" / "PySide6" / "plugins" / "platforms"
    )
    from studio import appstart

    app, window = appstart()
    window.show()
    sys.exit(app.exec())
except Exception:
    ctypes.windll.user32.MessageBoxW(
        None, traceback.format_exc()[-1600:], "Denge AI Studio", 16
    )
    sys.exit(1)
