#!/bin/sh
# Launcher used by the Flatpak and by `make install`.
APPDIR="${CTK_APPDIR:-$(dirname "$(readlink -f "$0")")/../share/child-time-keeper}"
export PYTHONPATH="$APPDIR${PYTHONPATH:+:$PYTHONPATH}"
PY="${CTK_PYTHON:-python3}"
[ -x "$APPDIR/venv/bin/python" ] && PY="$APPDIR/venv/bin/python"
exec "$PY" -m child_time_keeper "$@"
