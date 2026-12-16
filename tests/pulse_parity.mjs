// tests/test_pulse.py から呼ばれる。標準入力の材料ごとに、iPhone 版（web/logic）の
// のぞき込み・せりふの文字送り・虹色のしずくと鼓動・滴だまりの計算結果を JSON で返す。
import { readFileSync } from "node:fs";
import { peekGrid, peekHomeOffset, peekTimeline, routine, joyTimeline, typingDelays } from "../web/logic/dia-sprite.js";
import { dropColor, poolColors } from "../web/logic/growth.js";
import {
  appear, beatRadius, completionFrame, heartbeat, rainbowStops, poolRatio, poolStops, poolWave, ripple,
} from "../web/logic/pulse.js";

const { sprite, personalities, states, texts, entries, frames, rainbowTimes, counts, waves } = JSON.parse(readFileSync(0, "utf8"));
const result = {
  peekTimelines: personalities.map((p) => [
    peekTimeline(routine("waiting", p)), peekTimeline(routine("happy", p)), peekTimeline(joyTimeline(p)),
  ]),
  peekGrids: states.map((s) => peekGrid(sprite, s).map((row) => row.join(""))),
  homeOffsets: states.map((s) => peekHomeOffset(s)),
  typing: texts.map(typingDelays),
  dropColors: entries.map(dropColor),
  poolColors: poolColors(Object.fromEntries(entries.map((e, i) => [`2026-12-${String(i + 1).padStart(2, "0")}`, e]))),
  beats: frames.map(([t]) => [heartbeat(t), beatRadius(heartbeat(t))]),
  frames: frames.map(([t, from, to, still]) => completionFrame(t, from, to, still)),
  rainbows: rainbowTimes.map(rainbowStops),
  appears: rainbowTimes.map(appear),
  ratios: counts.map(poolRatio),
  stops: poolStops(["#111111", "#222222", "#333333"]),
  waves: waves.map(([x, splash]) => poolWave(x, splash)),
  ripples: [0, 0.25, 0.5, 1].map(ripple),
};
process.stdout.write(JSON.stringify(result));
