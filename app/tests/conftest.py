import os

# GUI tests run without a display (CI, headless runs).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
