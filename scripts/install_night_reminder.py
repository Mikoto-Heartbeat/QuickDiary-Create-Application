"""夜の書き忘れリマインドを macOS の launchd に登録・解除する。

    .venv/bin/python scripts/install_night_reminder.py            # 登録
    .venv/bin/python scripts/install_night_reminder.py --uninstall # 解除

登録すると、毎晩 22:00（Mac の時計）に services/night_reminder.py が動く。
ここで使った Python（仮想環境）をそのまま launchd に覚えさせる。
"""

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from config.settings import REMINDER_HOUR, REMINDER_MINUTE
from services.night_reminder import (
    PLIST,
    install_launch_agent,
    uninstall_launch_agent,
)


def install() -> None:
    install_launch_agent([sys.executable, "-m", "services.night_reminder"], str(REPO))
    print(f"登録しました: 毎晩 {REMINDER_HOUR:02d}:{REMINDER_MINUTE:02d} に確認します")
    print(f"設定ファイル: {PLIST}")


def uninstall() -> None:
    uninstall_launch_agent()
    print("解除しました")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--uninstall", action="store_true")
    if sys.platform != "darwin":
        sys.exit("このスクリプトは macOS 専用です")
    uninstall() if parser.parse_args().uninstall else install()
