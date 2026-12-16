// tests/test_dia_motion.py から呼ばれる。標準入力の性格ごとに、iPhone 版（web/logic/dia-sprite.js）の
// 動きの台本と、台本に出てくる全部の見た目の絵（文字の地図）を JSON で返す。
import { readFileSync } from "node:fs";
import {
  backTimeline, beckonTimeline, climbTimeline, composeGrid, dangleTimeline, dizzyTimeline, dropFrame,
  idleTimeline, joyTimeline, ladderRows, paint, pokeTimeline, routine, tapKind, yawnTimeline,
} from "../web/logic/dia-sprite.js";

const { sprite, personalities, accent } = JSON.parse(readFileSync(0, "utf8"));
const results = personalities.map((p) => {
  const timelines = {
    idle: idleTimeline(p), yawn: yawnTimeline(p), beckon: beckonTimeline(p), joy: joyTimeline(p),
    waiting: routine("waiting", p), happy: routine("happy", p),
    poke: pokeTimeline(p), dizzy: dizzyTimeline(p), dangle: dangleTimeline(p),
    climb: climbTimeline(p), back: backTimeline(p),
  };
  const grids = {};
  for (const timeline of Object.values(timelines)) {
    for (const { state } of timeline) {
      const key = JSON.stringify(state, Object.keys(state).sort());
      if (!(key in grids)) grids[key] = composeGrid(sprite, state).map((row) => row.join(""));
    }
  }
  const drops = [];
  for (const [start, floor, home] of [[100, 800, 120], [500, 640, 60], [30, 2000, 30]]) {
    for (let t = 0; t < 6000; t += 37.5) drops.push(dropFrame(p, t, start, floor, home));
  }
  for (const drop of drops) {
    const key = JSON.stringify(drop.state, Object.keys(drop.state).sort());
    if (!(key in grids)) grids[key] = composeGrid(sprite, drop.state).map((row) => row.join(""));
  }
  return { timelines, grids, drops };
});
const painted = Array.from(paint(sprite, composeGrid(sprite, { eyes: "happy", fx: [["sparkle"]] }), accent));
const taps = [[], [0], [0, 100, 200, 300], [0, 100, 200, 300, 400], [0, 300, 600, 900, 1200, 1499],
  [0, 1500, 1600, 1700, 1800], [0, 400, 800, 1200, 1600, 2000]].map(tapKind);
const ladder = ladderRows(40);
process.stdout.write(JSON.stringify({ results, painted, taps, ladder }));
