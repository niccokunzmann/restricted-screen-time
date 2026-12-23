"""Kivy's folder for each test process.

Kivy creates its folder (~/.kivy) when it is imported. The parallel test
workers would do that at the same time and fail with FileExistsError, and
the tests would write into the real home directory. The app itself sets
KIVY_HOME to its own config folder (__main__.py).
"""

import os
import tempfile

# Set, not setdefault: the workers inherit the environment of the main process.
os.environ["KIVY_HOME"] = tempfile.mkdtemp(prefix="ctk-kivy-")
os.environ.setdefault("KIVY_NO_ARGS", "1")
os.environ.setdefault("KIVY_NO_FILELOG", "1")
