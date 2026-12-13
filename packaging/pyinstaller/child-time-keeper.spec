# PyInstaller spec for Windows (.exe) and macOS (.app).
# Build:  uv run --group build pyinstaller packaging/pyinstaller/child-time-keeper.spec
import os
import sys

from kivy.tools.packaging.pyinstaller_hooks import get_deps_minimal, hookspath, runtime_hooks
from PyInstaller.utils.hooks import collect_submodules, copy_metadata

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
extra_trees = []
if sys.platform == "win32":
    from kivy_deps import angle, glew, sdl2
    extra_trees = [Tree(p) for p in (sdl2.dep_bins + glew.dep_bins + angle.dep_bins)]

# Name the Kivy providers explicitly. get_deps_all() imports every kivy.core
# module, which creates a window; on CI runners without OpenGL 2 Kivy then shows
# an error dialog and the build hangs forever.
deps = get_deps_minimal(
    window="sdl2", text="sdl2", audio=["sdl2", "avplayer"],
    clipboard=["sdl2", "winctypes", "nspaste"], image=True,
    video=None, camera=None, spelling=None, exclude_ignored=False)
a = Analysis(
    [os.path.join(SPECPATH, "entry.py")],
    pathex=[ROOT],
    hookspath=hookspath(),
    runtime_hooks=runtime_hooks(),
    # SQL migrations, and yoyo's metadata: it finds its backends via entry points.
    datas=[(os.path.join(ROOT, "child_time_keeper", "migrations"),
            os.path.join("child_time_keeper", "migrations"))]
          + copy_metadata("yoyo-migrations"),
    hiddenimports=deps.pop("hiddenimports", []) + collect_submodules("yoyo.backends"),
    **deps,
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
