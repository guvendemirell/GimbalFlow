"""Entry point for the Linux and macOS bundles."""

import os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
plugins = ROOT / "python/lib/python3.12/site-packages/PySide6/Qt/plugins"
if plugins.is_dir():
    os.environ["QT_PLUGIN_PATH"] = str(plugins)
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(plugins / "platforms")
if "--self-test" in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from studio import appstart
    from support import diagnose
    from media_tools import findff

    app, window = appstart()
    print(window.windowTitle(), flush=True)
    text = diagnose(findff(), {}, lambda *args: None, lambda: None)
    print(text, flush=True)
    window.close()
    sys.exit(0 if "Uçtan uca MP4 testi geçti." in text and "geçti (CPU)" in text else 1)
else:
    from studio import appstart

    app, window = appstart()
    window.show()
    sys.exit(app.exec())
