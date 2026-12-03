"""夜の書き忘れリマインドを macOS の launchd に登録・解除する。

    .venv/bin/python scripts/install_night_reminder.py            # 登録
    .venv/bin/python scripts/install_night_reminder.py --uninstall # 解除

登録すると、毎晩 22:00（Mac の時計）に services/night_reminder.py が動く。
ここで使った Python（仮想環境）をそのまま launchd に覚えさせる。
"""

import argparse
import os
import plistlib
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from config.settings import REMINDER_HOUR, REMINDER_MINUTE

LABEL = "com.quickdiaries.night-reminder"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
LOG = Path.home() / "Library" / "Logs" / "QuickDiaries-night-reminder.log"


def build_plist(python: str = sys.executable) -> dict:
    return {
        "Label": LABEL,
        "ProgramArguments": [python, "-m", "services.night_reminder"],
        "WorkingDirectory": str(REPO),
        "StartCalendarInterval": {"Hour": REMINDER_HOUR, "Minute": REMINDER_MINUTE},
        "StandardOutPath": str(LOG),
        "StandardErrorPath": str(LOG),
    }


def _launchctl(*args: str) -> None:
    subprocess.run(["launchctl", *args], check=False)


def install() -> None:
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    domain = f"gui/{os.getuid()}"
    _launchctl("bootout", domain, str(PLIST))  # 再登録のため、既存分は外しておく
    with PLIST.open("wb") as file:
        plistlib.dump(build_plist(), file)
    _launchctl("bootstrap", domain, str(PLIST))
    print(f"登録しました: 毎晩 {REMINDER_HOUR:02d}:{REMINDER_MINUTE:02d} に確認します")
    print(f"設定ファイル: {PLIST}")


def uninstall() -> None:
    _launchctl("bootout", f"gui/{os.getuid()}", str(PLIST))
    PLIST.unlink(missing_ok=True)
    print("解除しました")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--uninstall", action="store_true")
    if sys.platform != "darwin":
        sys.exit("このスクリプトは macOS 専用です")
    uninstall() if parser.parse_args().uninstall else install()
