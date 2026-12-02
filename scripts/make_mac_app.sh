#!/bin/bash
# Quick Diaries を「ダブルクリックで開けるアプリ」にするスクリプト（macOS 用）
#
# 使い方（プロジェクトのフォルダで実行）:
#   bash scripts/make_mac_app.sh            # ~/Applications に「Quick Diaries.app」を作る
#   bash scripts/make_mac_app.sh --login    # 上に加えて、ログイン時に自動で開くよう登録
#   bash scripts/make_mac_app.sh --no-login # ログイン時の自動起動だけ解除
#   bash scripts/make_mac_app.sh --uninstall# アプリと自動起動の登録を両方削除
#
# 作られるアプリは、このフォルダの .venv/bin/python で main.py を起動するだけの
# 小さな入口です。日記のデータ（SQLite）の場所は今までと変わりません。
# プロジェクトのフォルダを移動したら、もう一度このスクリプトを実行してください。

set -euo pipefail

if [[ "$(uname)" != "Darwin" ]]; then
    echo "このスクリプトは macOS 専用です。" >&2
    exit 1
fi

APP_NAME="Quick Diaries"
BUNDLE_ID="jp.quickdiaries.QuickDiaries"
AGENT_LABEL="jp.quickdiaries.QuickDiaries.login"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DIR="${HOME}/Applications/${APP_NAME}.app"
AGENT_PLIST="${HOME}/Library/LaunchAgents/${AGENT_LABEL}.plist"
LOG_DIR="${HOME}/Library/Logs/QuickDiaries"

remove_login_item() {
    if [[ -f "${AGENT_PLIST}" ]]; then
        launchctl bootout "gui/$(id -u)" "${AGENT_PLIST}" 2>/dev/null || true
        rm -f "${AGENT_PLIST}"
        echo "ログイン時の自動起動を解除しました。"
    else
        echo "ログイン時の自動起動は登録されていません。"
    fi
}

install_login_item() {
    mkdir -p "$(dirname "${AGENT_PLIST}")" "${LOG_DIR}"
    cat > "${AGENT_PLIST}" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>${AGENT_LABEL}</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/open</string>
        <string>-a</string>
        <string>${APP_DIR}</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>StandardErrorPath</key>
    <string>${LOG_DIR}/login-item.log</string>
</dict>
</plist>
PLIST
    launchctl bootout "gui/$(id -u)" "${AGENT_PLIST}" 2>/dev/null || true
    # bootstrap すると RunAtLoad によりその場で一度開くので、登録だけにとどめる
    plutil -lint "${AGENT_PLIST}" >/dev/null
    echo "ログイン時に「${APP_NAME}」が開くよう登録しました（次回ログインから有効）。"
    echo "  解除: bash scripts/make_mac_app.sh --no-login"
}

build_app() {
    if [[ ! -x "${PROJECT_DIR}/.venv/bin/python" ]]; then
        echo "注意: ${PROJECT_DIR}/.venv がまだありません。先に次を実行してください:" >&2
        echo "  python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt" >&2
    fi

    rm -rf "${APP_DIR}"
    mkdir -p "${APP_DIR}/Contents/MacOS" "${APP_DIR}/Contents/Resources"

    cat > "${APP_DIR}/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>${APP_NAME}</string>
    <key>CFBundleDisplayName</key>
    <string>${APP_NAME}</string>
    <key>CFBundleIdentifier</key>
    <string>${BUNDLE_ID}</string>
    <key>CFBundleExecutable</key>
    <string>QuickDiaries</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>0.1</string>
    <key>LSMinimumSystemVersion</key>
    <string>12.0</string>
    <key>NSHighResolutionCapable</key>
    <true/>
</dict>
</plist>
PLIST

    # PROJECT_DIR はここで埋め込む（アプリはプロジェクトのフォルダを直接使う）
    cat > "${APP_DIR}/Contents/MacOS/QuickDiaries" <<LAUNCHER
#!/bin/bash
PROJECT_DIR="${PROJECT_DIR}"
LOG_DIR="\${HOME}/Library/Logs/QuickDiaries"
mkdir -p "\${LOG_DIR}"
PYTHON="\${PROJECT_DIR}/.venv/bin/python"

if [[ ! -x "\${PYTHON}" ]]; then
    /usr/bin/osascript -e 'display alert "Quick Diaries を起動できません" message "プロジェクトのフォルダに .venv が見つかりません。フォルダを移動した場合は scripts/make_mac_app.sh をもう一度実行してください。" as critical' >/dev/null
    exit 1
fi

cd "\${PROJECT_DIR}" || exit 1
exec "\${PYTHON}" main.py >>"\${LOG_DIR}/app.log" 2>&1
LAUNCHER
    chmod +x "${APP_DIR}/Contents/MacOS/QuickDiaries"

    # Finder / Launchpad / Spotlight にすぐ反映させる
    touch "${APP_DIR}"
    /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister \
        -f "${APP_DIR}" >/dev/null 2>&1 || true

    echo "「${APP_DIR}」を作りました。Finder の「アプリケーション」(ホーム内) からダブルクリックで開けます。"
    echo "Dock に置く場合は、開いている間に Dock のアイコンを右クリック >「オプション」>「Dock に追加」。"
}

case "${1:-}" in
    "")          build_app ;;
    --login)     build_app; install_login_item ;;
    --no-login)  remove_login_item ;;
    --uninstall) remove_login_item; rm -rf "${APP_DIR}"; echo "「${APP_DIR}」を削除しました。" ;;
    *) echo "不明なオプション: $1  (--login / --no-login / --uninstall)" >&2; exit 2 ;;
esac
