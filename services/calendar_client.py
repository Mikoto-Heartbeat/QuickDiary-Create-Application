"""Build and call the bundled EventKit helper on macOS."""

import json
import platform
import plistlib
import shutil
import subprocess
import tempfile
from pathlib import Path

from PySide6.QtCore import QStandardPaths


BUNDLE_ID = "jp.quickdiaries.CalendarHelper"
USAGE_TEXT = "クイックダイアリーズに、今日の予定を表示するためカレンダーへのアクセスを許可してください。"


def _bundle_path() -> Path:
    app_data = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))
    return app_data / "CalendarHelper.app"


def _ensure_helper() -> Path:
    swiftc = shutil.which("swiftc")
    if not swiftc:
        raise RuntimeError("Swiftコンパイラが見つかりません。Xcodeのコマンドラインツールを確認してください。")

    source = Path(__file__).with_name("CalendarHelper.swift")
    bundle = _bundle_path()
    contents = bundle / "Contents"
    macos = contents / "MacOS"
    executable = macos / "CalendarHelper"
    info_plist = contents / "Info.plist"
    if executable.exists() and executable.stat().st_mtime >= source.stat().st_mtime:
        return bundle

    macos.mkdir(parents=True, exist_ok=True)
    info = {
        "CFBundleName": "Quick Diaries Calendar Helper",
        "CFBundleDisplayName": "Quick Diaries Calendar Helper",
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleExecutable": "CalendarHelper",
        "CFBundlePackageType": "APPL",
        "CFBundleVersion": "1",
        "LSUIElement": True,
        "NSCalendarsFullAccessUsageDescription": USAGE_TEXT,
    }
    with info_plist.open("wb") as file:
        plistlib.dump(info, file)

    target = f"{platform.machine()}-apple-macosx14.0"
    result = subprocess.run(
        [swiftc, "-O", "-parse-as-library", "-target", target, "-framework", "EventKit",
         str(source), "-o", str(executable)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "カレンダー連携を準備できませんでした。")
    codesign = "/usr/bin/codesign"
    if Path(codesign).exists():
        signed = subprocess.run(
            [codesign, "--force", "--deep", "--sign", "-", str(bundle)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if signed.returncode:
            raise RuntimeError(signed.stderr.strip() or "カレンダー連携を登録できませんでした。")
    return bundle


def fetch_events(entry_date: str) -> dict:
    if platform.system() != "Darwin":
        return {"status": "unavailable", "events": [], "message": "カレンダー連携はmacOSで利用できます。"}

    bundle = _ensure_helper()
    open_app = "/usr/bin/open"
    with tempfile.TemporaryDirectory(prefix="quick-diaries-calendar-") as temp_dir:
        output_path = Path(temp_dir) / "events.json"
        result = subprocess.run(
            [open_app, "-n", "-W", str(bundle), "--args", entry_date, str(output_path)],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "カレンダー連携を起動できませんでした。")
        if not output_path.exists():
            raise RuntimeError("カレンダーから応答がありませんでした。")
        return json.loads(output_path.read_text(encoding="utf-8"))
