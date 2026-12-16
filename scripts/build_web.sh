#!/usr/bin/env bash
# iPhone 版（ホーム画面に追加する Web アプリ）を build/web にまとめる。
# GitHub Pages へはこのフォルダをそのまま公開する（日記データは含まれない）。
set -euo pipefail
cd "$(dirname "$0")/.."

OUT=build/web
rm -rf "$OUT"
mkdir -p "$OUT/dia"
cp -R web/. "$OUT/"

# ダイアの画像は Mac 版と同じ assets/dia/ のものを使う
DIA=()
for image in assets/dia/*.gif assets/dia/*.png; do
  [ -e "$image" ] || continue
  cp "$image" "$OUT/dia/"
  DIA+=("\"$(basename "$image")\"")
done
(IFS=,; echo "[${DIA[*]-}]") > "$OUT/dia/index.json"
# ドット絵のダイア（パーツと色）。Mac 版と同じ assets/dia/sprite.json
cp assets/dia/sprite.json "$OUT/dia/sprite.json"

# オフライン用にしまうファイルの一覧と、版の名前（変わるたびに新しい版へ入れかわる）
BUILD_ID="$(git rev-parse --short HEAD 2>/dev/null || date +%s)-$(find "$OUT" -type f ! -name sw.js -exec cat {} + | shasum | cut -c1-8)"
FILES=$(cd "$OUT" && find . -type f ! -name sw.js | sed 's|^\./||' | sort | awk 'BEGIN{printf "[\"./\""} {printf ",\"%s\"", $0} END{printf "]"}')
python3 - "$OUT/sw.js" "$BUILD_ID" "$FILES" <<'PY'
import sys
path, build_id, files = sys.argv[1:]
text = open(path, encoding="utf-8").read()
text = text.replace("__BUILD__", build_id).replace("__FILES__", files)
open(path, "w", encoding="utf-8").write(text)
PY
echo "build/web を作りました（版: $BUILD_ID）"
