// ダイアちゃんの反応（services/dia.py を JavaScript に移したもの）。
// 罰は与えず、書いた日をほめることだけに使う。

import { completionMessage, waitingMessage } from "./growth.js";

export const DEFAULT_PERSONALITY = { energy: 0, warmth: 0, support: 0, seed: 0 };

function name(userName) {
  return userName ? `${userName}さん` : "きみ";
}

export function reactionFor(wroteToday, personality = null) {
  const p = personality || DEFAULT_PERSONALITY;
  if (!wroteToday) return { state: "waiting", face: "(・ω・)", message: waitingMessage(p) };
  return { state: "happy", face: "(＾▽＾)", message: "今日の心の記録、ちゃんと残ってるよ。ありがとう！" };
}

export function completionReaction(personality, today, todayScores = null, userName = "") {
  const p = personality || DEFAULT_PERSONALITY;
  const message = completionMessage(p, today, todayScores).replaceAll("きみ", name(userName));
  return { state: "happy", face: "(＾▽＾)", message };
}
