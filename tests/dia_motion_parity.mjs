// tests/test_dia_motion.py から呼ばれる。標準入力の性格ごとに、iPhone 版（web/logic/dia-sprite.js）の
// 動きの台本と、台本に出てくる全部の見た目の絵（文字の地図）を JSON で返す。
import { readFileSync } from "node:fs";
import {
  beckonTimeline, composeGrid, idleTimeline, joyTimeline, paint, routine, yawnTimeline,
} from "../web/logic/dia-sprite.js";

const { sprite, personalities, accent } = JSON.parse(readFileSync(0, "utf8"));
const results = personalities.map((p) => {
  const timelines = {
    idle: idleTimeline(p), yawn: yawnTimeline(p), beckon: beckonTimeline(p), joy: joyTimeline(p),
    waiting: routine("waiting", p), happy: routine("happy", p),
  };
  const grids = {};
  for (const timeline of Object.values(timelines)) {
    for (const { state } of timeline) {
      const key = JSON.stringify(state, Object.keys(state).sort());
      if (!(key in grids)) grids[key] = composeGrid(sprite, state).map((row) => row.join(""));
    }
  }
  return { timelines, grids };
});
const painted = Array.from(paint(sprite, composeGrid(sprite, { eyes: "happy", fx: [["sparkle"]] }), accent));
process.stdout.write(JSON.stringify({ results, painted }));
