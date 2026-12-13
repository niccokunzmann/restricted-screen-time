# PyInstaller spec for Windows (.exe) and macOS (.app).
# Build:  uv run --group build pyinstaller packaging/pyinstaller/child-time-keeper.spec
import os
import sys

from kivy.tools.packaging.pyinstaller_hooks import get_deps_all, hookspath, runtime_hooks

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
extra_trees = []
if sys.platform == "win32":
    from kivy_deps import angle, glew, sdl2
    extra_trees = [Tree(p) for p in (sdl2.dep_bins + glew.dep_bins + angle.dep_bins)]

a = Analysis(
    [os.path.join(SPECPATH, "entry.py")],
    pathex=[ROOT],
    hookspath=hookspath(),
    runtime_hooks=runtime_hooks(),
    **get_deps_all(),
)
pyz = PYZ(a.pure)

if sys.platform == "darwin":
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ChildTimeKeeper",
              console=False)
    coll = COLLECT(exe, a.binaries, a.datas, name="ChildTimeKeeper")
    app = BUNDLE(coll, name="ChildTimeKeeper.app",
                 bundle_identifier="io.github.childtimekeeper.ChildTimeKeeper",
                 info_plist={"NSMicrophoneUsageDescription":
                             "Record voice reminders for the time limit."})
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, *extra_trees,
              name="ChildTimeKeeper", console=False)
