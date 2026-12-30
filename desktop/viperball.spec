# PyInstaller spec for the Viperball desktop build.
#
# Build from the repo root:
#   pyinstaller desktop/viperball.spec
#
# Produces a one folder build in dist/Viperball (and dist/Viperball.app on
# Mac). The entry point is desktop/launcher.py, which serves the same FastAPI
# app the website runs, on 127.0.0.1, with saves in the player's app data
# folder. Game data ships inside the bundle: the data folder plus the stats
# site templates and static files. Everything resolves off __file__ or the
# working directory, and main.py chdirs to the bundle folder, so no game code
# changes are needed.

import os
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

# The app icon: the same mark the website uses as its own icon. Windows
# reads the .ico, Mac the .icns. Both are built by desktop/make_icons.py.
if sys.platform == "darwin":
    ICON = os.path.join(SPECPATH, "icon.icns")
elif sys.platform == "win32":
    ICON = os.path.join(SPECPATH, "icon.ico")
else:
    ICON = None

datas = [
    (os.path.join(ROOT, "data"), "data"),
    (os.path.join(ROOT, "stats_site", "templates"), "stats_site/templates"),
    (os.path.join(ROOT, "stats_site", "static"), "stats_site/static"),
]
binaries = []
hiddenimports = []

# The game's own packages use __import__ in places, so take every submodule.
for pkg in ("engine", "api", "stats_site", "nicegui_app"):
    hiddenimports += collect_submodules(pkg)

# NiceGUI and plotly ship frontend assets that live inside the package.
for pkg in ("nicegui", "plotly"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [os.path.join(SPECPATH, "launcher.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Viperball",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=ICON,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Viperball",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Viperball.app",
        icon=ICON,
        bundle_identifier="com.viperball.sandbox",
        info_plist={
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "12.0",
        },
    )
