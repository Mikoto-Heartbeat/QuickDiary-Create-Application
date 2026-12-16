"""試作のプレビューページを作る。使い方: python3 scripts/dia_pixel/build_preview.py 出力先.html"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
js = (ROOT / 'web/logic/dia-sprite.js').read_text().replace('export ', '')
sprite = (ROOT / 'assets/dia/sprite.json').read_text()
html = f'''<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ダイアちゃん ドット絵 3つの動き</title>
<style>
body{{margin:0;font-family:-apple-system,"Hiragino Sans",sans-serif;background:#f3f2fb;color:#1f1f24;padding:20px}}
h1{{font-size:20px;margin:0 0 4px}} p.lead{{margin:0 0 16px;color:#555;font-size:14px;line-height:1.6}}
.row{{display:flex;flex-wrap:wrap;gap:14px}}
.card{{background:#fff;border-radius:16px;padding:12px;width:200px;box-shadow:0 1px 4px #0001;text-align:center}}
.card h2{{font-size:15px;margin:6px 0 2px}} .card small{{color:#666;font-size:12px;line-height:1.5;display:block;min-height:36px}}
canvas{{width:192px;height:192px;image-rendering:pixelated;border-radius:12px}}
label{{display:flex;align-items:center;gap:8px;font-size:13px;margin:4px 0}} input[type=range]{{flex:1}}
.custom{{width:auto;max-width:420px;display:flex;gap:14px;text-align:left;align-items:center}}
button{{background:#5a49c8;color:#fff;border:0;border-radius:10px;padding:8px 14px;font-size:14px;margin-top:6px}}
</style></head><body>
<h1>ダイアちゃん ドット絵（48×48・全身）3つの動き</h1>
<p class="lead">手招き・あくび・喜ぶの3つの動きが、育った性格で変わります。4人の「育ち方」を並べました。下のつまみで自由に混ぜることもできます。</p>
<div class="row" id="presets"></div>
<h2 style="font-size:16px;margin:22px 0 8px">自分で混ぜてみる</h2>
<div class="card custom"><canvas id="custom"></canvas><div style="flex:1">
<label>元気さ <input type="range" id="energy" min="0" max="1" step="0.05" value="0.5"></label>
<label>おだやかさ <input type="range" id="warmth" min="0" max="1" step="0.05" value="0.5"></label>
<label>寄り添い度 <input type="range" id="support" min="0" max="1" step="0.05" value="0"></label>
<label>色 <input type="color" id="accent" value="#8c7cf4"></label>
<button id="yawnNow">あくび</button> <button id="beckonNow">手招き</button> <button id="joyNow">喜ぶ</button> <button id="pokeNow">つつく</button> <button id="dizzyNow">目を回す</button> <button id="climbNow">はしご</button></div></div>
<script type="module">
const SPRITE = {sprite};
{js}
const presets = [
  {{ name: "育ちはじめ", note: "日記がまだ少ないとき。ふつうのあくび", p: {{ energy: 0, warmth: 0, support: 0, seed: 1 }}, accent: "#8c7cf4" }},
  {{ name: "元気いっぱい", note: "うれしい・わくわくが多い人。速く、最後にぷるぷるっ", p: {{ energy: 0.8, warmth: 0, support: 0, seed: 2 }}, accent: "#f29b38" }},
  {{ name: "おだやか", note: "ありがとう・ほっとが多い人。にっこりしてハート", p: {{ energy: 0, warmth: 0.8, support: 0, seed: 3 }}, accent: "#4fb88a" }},
  {{ name: "そっと寄り添う", note: "くやしい・不安・つかれたが多い人。ゆっくり、こくり…", p: {{ energy: 0, warmth: 0, support: 0.8, seed: 4 }}, accent: "#5b8fe0" }},
];
function cycle(anim, p) {{
  anim.play([...beckonTimeline(p), ...idleTimeline(p), ...yawnTimeline(p), ...idleTimeline(p)], {{ then: () => anim.play(joyTimeline(p), {{ then: () => cycle(anim, p) }}) }});
}}
const row = document.getElementById("presets");
presets.forEach((pr, i) => {{
  const card = document.createElement("div"); card.className = "card";
  card.innerHTML = `<canvas data-i="${{i}}"></canvas><h2>${{pr.name}}</h2><small>${{pr.note}}</small>`;
  row.append(card);
  const anim = new DiaAnimator(card.querySelector("canvas"), SPRITE, {{ accent: pr.accent }});
  cycle(anim, pr.p); anim.start();
  window["dia" + i] = anim;
}});
const custom = new DiaAnimator(document.getElementById("custom"), SPRITE, {{ accent: "#8c7cf4" }});
const read = () => ({{ energy: +energy.value, warmth: +warmth.value, support: +support.value, seed: 9 }});
cycle(custom, read()); custom.start();
for (const id of ["energy", "warmth", "support"]) document.getElementById(id).addEventListener("change", () => cycle(custom, read()));
accent.addEventListener("input", () => {{ custom.accent = accent.value; custom.shownKey = null; }});
yawnNow.addEventListener("click", () => custom.play(yawnTimeline(read()), {{ then: () => cycle(custom, read()) }}));
beckonNow.addEventListener("click", () => custom.play(beckonTimeline(read()), {{ then: () => cycle(custom, read()) }}));
joyNow.addEventListener("click", () => custom.play(joyTimeline(read()), {{ then: () => cycle(custom, read()) }}));
pokeNow.addEventListener("click", () => custom.play(pokeTimeline(read()), {{ then: () => cycle(custom, read()) }}));
dizzyNow.addEventListener("click", () => custom.play(dizzyTimeline(read()), {{ then: () => cycle(custom, read()) }}));
climbNow.addEventListener("click", () => custom.play([...climbTimeline(read()), ...climbTimeline(read()), ...climbTimeline(read()), ...backTimeline(read())], {{ then: () => cycle(custom, read()) }}));
window.SPRITE = SPRITE; window.yawnTimeline = yawnTimeline; window.beckonTimeline = beckonTimeline; window.joyTimeline = joyTimeline; window.idleTimeline = idleTimeline; window.composeGrid = composeGrid; window.paint = paint;
window.presets = presets;
</script></body></html>'''
Path(sys.argv[1]).write_text(html, encoding='utf-8')
