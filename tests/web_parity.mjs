// tests/test_web_parity.py から呼ばれる。標準入力の日記セットごとに、
// iPhone 版（web/logic）の計算結果を JSON で返す。
import { readFileSync } from "node:fs";
import { analyzeEntry } from "../web/logic/emotions.js";
import {
  buildMap, describePersonality, makePersonality, makeTheme, waitingMessage,
} from "../web/logic/growth.js";
import { completionReaction } from "../web/logic/dia.js";

const cases = JSON.parse(readFileSync(0, "utf8"));
const results = cases.map(({ entries, today, latest }) => {
  const emotionMap = buildMap(entries, today);
  const personality = makePersonality(emotionMap);
  const scores = analyzeEntry(latest);
  return {
    scores,
    shares: emotionMap.shares,
    growth: emotionMap.growth,
    ranked: emotionMap.ranked().map(([key]) => key),
    signature: emotionMap.signature(),
    theme: makeTheme(emotionMap),
    seed: personality.seed,
    describe: describePersonality(personality),
    waiting: waitingMessage(personality),
    completion: completionReaction(personality, today, scores).message,
  };
});
process.stdout.write(JSON.stringify(results));
