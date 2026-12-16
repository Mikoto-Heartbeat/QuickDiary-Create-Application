# ダイアちゃんの絵

## ドット絵（ふだん使う絵）

`sprite.json` は 48×48 ドット・全身のダイアの「パーツ」（髪・顔・目・口・腕・アホ毛・エフェクト）と色です。
Mac 版（`pages/dia_widget.py` → `services/dia_motion.py`）も iPhone 版（`web/logic/dia-sprite.js`）も、
これを重ねて1枚の絵にし、3倍に拡大して動かします。

| 場面 | 動き |
|---|---|
| 今夜まだ書いていない | のんびり（呼吸・まばたき）しながら、ときどき手招きとあくび |
| 書いたあと | のんびりして、ときどきあくび |
| 「これで完了」を押したとき | ばんざいジャンプで喜ぶ |
| タップ／クリック | 「わっ」とびっくりして、ぴょこっと跳ねる |
| すばやく5回たたく（1.5秒以内） | 目がぐるぐる、頭の上を星が回って目を回す |
| つかんでドラッグ → 放す | 画面（Mac はウィンドウ）の下へ落ちて消え、はしごで元の場所まで登ってきて「ふぅ」 |

iPhone の「視差効果を減らす（動きを減らす）」がオンのときは、表情が変わるだけで、落ちる動きは出しません。

動きの速さやしぐさは育った性格で変わります（元気さ→速く・ジャンプ多め・アホ毛がゆれる、
おだやかさ→首をかしげる・ハート、寄り添い度→ゆっくり・うなずく）。星のヘアピンは育った画面の色に染まります。

絵を直すときは `scripts/dia_pixel/parts48.py` を編集して、次のコマンドで作り直します。

```
python3 scripts/dia_pixel/export48.py > assets/dia/sprite.json
python3 scripts/dia_pixel/build_preview.py /tmp/dia-preview.html   # ブラウザで動きを確認
```

動きの台本を変えるときは、`services/dia_motion.py` と `web/logic/dia-sprite.js` の両方を同じように直します
（`tests/test_dia_motion.py` が一致を確かめます）。

## 以前の画像（予備）

`sprite.json` が読めないときだけ、次の順で最初に見つかった画像を表示します（GIF はアニメーションとして再生）。

1. 状態ごとの画像：`waiting` / `happy` の `.gif` または `.png`
2. 通常時の画像：`normal.gif` または `normal.png`
3. どれもなければ顔文字

キャラクターシートは `md/images/dia-character-sheet.png` にあります。
