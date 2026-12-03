"""夜の書き忘れリマインド。

今日（日本時間）の日記がまだ空なら、macOS の通知センターに通知を出す。
アプリを開いていなくても届くように、launchd から毎晩 22:00 に
`python -m services.night_reminder` として実行される想定。
登録・解除は scripts/install_night_reminder.py を使う。
"""

import argparse
import os
import plistlib
import random
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from config.settings import NIGHT_START_HOUR, REMINDER_HOUR, REMINDER_MINUTE, USER_NAME

TITLE = "クイックダイアリーズ"

# 作り方.md のダイアちゃんの促しメッセージを元にした文言。
MESSAGES = (
    "日記書いてみない？",
    "{name}さん、日記書かなくていいのー？",
    "今日のいいこと、ひとつだけ教えて？",
    "ひとことだけでも大丈夫だよ。今日はどんな日だった？",
    "{name}さん、今日もおつかれさま。日記で一日をしめくくろ？",
)


def is_written(entry: dict[str, str]) -> bool:
    """ひとこと・3項目のどれかに文字があれば「書いた」とみなす。"""
    return any(value.strip() for value in entry.values())


def should_remind(now: datetime, entry: dict[str, str]) -> bool:
    """夜の時間帯（22:00〜23:59 JST）で、まだ日記が空のときだけ通知する。

    Mac がスリープ中に 22:00 を過ぎると、launchd は復帰時にまとめて実行する。
    翌朝に復帰した場合は「新しい日」の日記で通知してしまうので、時間帯で弾く。
    """
    return now.hour >= NIGHT_START_HOUR and not is_written(entry)


def build_message(name: str = USER_NAME, rng: random.Random | None = None) -> str:
    template = (rng or random).choice(MESSAGES)
    return template.format(name=name.strip() or "ユーザー")


def send_mac_notification(title: str, body: str) -> None:
    """osascript で通知センターに出す。文字列は引数で渡すので引用符のエスケープ不要。"""
    script = [
        "-e", "on run argv",
        "-e", "display notification (item 2 of argv) with title (item 1 of argv) sound name \"Glass\"",
        "-e", "end run",
    ]
    subprocess.run(["osascript", *script, title, body], check=True)


def _load_today_entry() -> dict[str, str]:
    # Qt の保存先（~/Library/Application Support/QuickDiaries/Quick Diaries）を
    # アプリ本体と揃えるため、QApplication を作らずに名前だけ設定する。
    from PySide6.QtCore import QCoreApplication

    QCoreApplication.setOrganizationName("QuickDiaries")
    QCoreApplication.setApplicationName("Quick Diaries")

    from models.diary import load_diary
    from utils.time_utils import today_jst

    return load_diary(today_jst())


# --- launchd への登録（scripts/install_night_reminder.py と配布用アプリで共通） ---

LABEL = "com.quickdiaries.night-reminder"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
LOG = Path.home() / "Library" / "Logs" / "QuickDiaries-night-reminder.log"


def build_plist(program_args: list[str], working_dir: str | None = None) -> dict:
    plist = {
        "Label": LABEL,
        "ProgramArguments": list(program_args),
        "StartCalendarInterval": {"Hour": REMINDER_HOUR, "Minute": REMINDER_MINUTE},
        "StandardOutPath": str(LOG),
        "StandardErrorPath": str(LOG),
    }
    if working_dir:
        plist["WorkingDirectory"] = working_dir
    return plist


def installed_program_args(plist_path: Path | None = None) -> list[str] | None:
    try:
        with (plist_path or PLIST).open("rb") as file:
            return list(plistlib.load(file).get("ProgramArguments", []))
    except (OSError, plistlib.InvalidFileException):
        return None


def _launchctl(*args: str) -> None:
    subprocess.run(["launchctl", *args], check=False)


def install_launch_agent(program_args: list[str], working_dir: str | None = None) -> None:
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    domain = f"gui/{os.getuid()}"
    _launchctl("bootout", domain, str(PLIST))  # 再登録のため、既存分は外しておく
    with PLIST.open("wb") as file:
        plistlib.dump(build_plist(program_args, working_dir), file)
    _launchctl("bootstrap", domain, str(PLIST))


def uninstall_launch_agent() -> None:
    _launchctl("bootout", f"gui/{os.getuid()}", str(PLIST))
    PLIST.unlink(missing_ok=True)


def ensure_registered_for_app(executable: str) -> bool:
    """配布用アプリ（.app）から呼ぶ。未登録か、別の場所のアプリを指していれば登録し直す。

    登録したら True を返す。アプリを移動しても、次に開いたときに直る。
    """
    program_args = [executable, "--night-reminder"]
    if installed_program_args() == program_args:
        return False
    install_launch_agent(program_args)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="今日の日記が未記入なら通知する")
    parser.add_argument("--force", action="store_true", help="時刻・記入状況に関係なく通知する（動作確認用）")
    parser.add_argument("--dry-run", action="store_true", help="通知せず、判定結果だけ表示する")
    args = parser.parse_args(argv)

    from utils.time_utils import now_jst

    entry = _load_today_entry()
    remind = args.force or should_remind(now_jst(), entry)
    body = build_message()
    if args.dry_run:
        print(f"remind={remind} message={body!r}")
        return 0
    if remind:
        send_mac_notification(TITLE, body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
