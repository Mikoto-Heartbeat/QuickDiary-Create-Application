#!/bin/bash
# 家族に配る「Quick Diaries.app」を作るスクリプト（macOS 用）
#
# 使い方（プロジェクトのフォルダで実行）:
#   bash scripts/build_family_app.sh
#
# できるもの:
#   dist/QuickDiaries-mac.zip  … 「Quick Diaries.app」と「はじめに読んでください.txt」が入った zip
#
# make_mac_app.sh との違い:
#   make_mac_app.sh はこのフォルダの .venv を使う「自分用の入口」です。
#   こちらは Python ごとアプリに詰め込むので、Python が入っていない Mac でも開けます。
#   作ったアプリは、このスクリプトを実行した Mac と同じ種類の CPU（Apple シリコン／Intel）向けです。

set -euo pipefail

if [[ "$(uname)" != "Darwin" ]]; then
    echo "このスクリプトは macOS 専用です。" >&2
    exit 1
fi

APP_NAME="Quick Diaries"
BUNDLE_ID="jp.quickdiaries.QuickDiaries"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
BUILD_VENV="${PROJECT_DIR}/.build-venv"
BUILD_DIR="${PROJECT_DIR}/build"
DIST_DIR="${PROJECT_DIR}/dist"
PYINSTALLER_VERSION="6.22.3"
PYSIDE_VERSION="$(sed -n 's/^PySide6_Essentials==//p' "${PROJECT_DIR}/requirements.txt")"

cd "${PROJECT_DIR}"

echo "1/3 ビルド用の環境を準備しています…"
if [[ ! -x "${BUILD_VENV}/bin/python" ]]; then
    "${PYTHON}" -m venv "${BUILD_VENV}"
fi
# 画面に必要な PySide6 の基本部分だけを入れ、アプリを小さくする。
"${BUILD_VENV}/bin/python" -m pip install --quiet --upgrade pip
"${BUILD_VENV}/bin/python" -m pip install --quiet \
    "PySide6_Essentials==${PYSIDE_VERSION}" "pyinstaller==${PYINSTALLER_VERSION}"

echo "2/3 アプリを作っています…"
rm -rf "${BUILD_DIR}" "${DIST_DIR}"
"${BUILD_VENV}/bin/pyinstaller" --noconfirm --clean --windowed \
    --name "${APP_NAME}" \
    --osx-bundle-identifier "${BUNDLE_ID}" \
    --distpath "${BUILD_DIR}/dist" --workpath "${BUILD_DIR}/work" --specpath "${BUILD_DIR}" \
    --add-data "${PROJECT_DIR}/assets:assets" \
    --add-data "${PROJECT_DIR}/services/CalendarHelper.swift:services" \
    "${PROJECT_DIR}/main.py"

echo "3/3 zip にまとめています…"
STAGE="${BUILD_DIR}/stage/${APP_NAME}"
mkdir -p "${STAGE}" "${DIST_DIR}"
cp -R "${BUILD_DIR}/dist/${APP_NAME}.app" "${STAGE}/"
cp "${PROJECT_DIR}/md/家族向けの使い方.md" "${STAGE}/はじめに読んでください.txt"
ditto -c -k --keepParent "${STAGE}" "${DIST_DIR}/QuickDiaries-mac.zip"

echo "できました: ${DIST_DIR}/QuickDiaries-mac.zip"
