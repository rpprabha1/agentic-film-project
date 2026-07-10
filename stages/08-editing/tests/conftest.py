import os
import shutil
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

# Fall back to a known winget install location if ffmpeg isn't on PATH yet
# (e.g. this shell was never restarted after installation).
if not shutil.which("ffmpeg") and "FFMPEG_BIN" not in os.environ:
    winget_packages = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if winget_packages.exists():
        matches = list(winget_packages.glob("Gyan.FFmpeg_*/**/ffmpeg.exe"))
        if matches:
            os.environ["FFMPEG_BIN"] = str(matches[0])
