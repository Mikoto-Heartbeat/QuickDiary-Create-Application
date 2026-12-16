// 育つ日記：気持ちの地図から、色・デザイン・ダイアの性格を計算する
// （services/growth.py を JavaScript に移したもの）。画面にも保存にも依存しない。

import { BY_KEY, EMOTIONS, EMOTION_KEYS, analyzeEntry, emptyScores, maxKey } from "./emotions.js";
import { degrees, pyFixed, pyMod, pyRound, radians } from "./pynum.js";
import { sha256Bytes, sha256Hex } from "./sha256.js";

export const HALF_LIFE_DAYS = 30;
export const DAYS_TO_GROW = 14;
export const DEFAULT_HUE = 210.0;

function daysBetween(fromIso, toIso) {
  const [y1, m1, d1] = fromIso.split("-").map(Number);
  const [y2, m2, d2] = toIso.split("-").map(Number);
  return Math.round((Date.UTC(y2, m2 - 1, d2) - Date.UTC(y1, m1 - 1, d1)) / 86400000);
}

export class EmotionMap {
  constructor(shares, growth, days) {
    this.shares = shares;
    this.growth = growth;
    this.days = days;
  }

  ranked() {
    // Python の sorted(..., reverse=True) と同じく、同点は元の順番を保つ
    return Object.entries(this.shares)
      .filter(([, share]) => share > 0)
      .map((item, index) => [item, index])
      .sort((a, b) => b[0][1] - a[0][1] || a[1] - b[1])
      .map(([item]) => item);
  }

  share(...keys) {
    return keys.reduce((sum, key) => sum + (this.shares[key] || 0), 0);
  }

  signature() {
    const raw = EMOTION_KEYS.map((key) => `${key}:${pyFixed(this.shares[key], 3)}`).join(",");
    return sha256Hex(raw);
  }
}

// entries: { "YYYY-MM-DD": {good, improve, tomorrow, oneline} }, today: "YYYY-MM-DD"
export function buildMap(entries, today) {
  const totals = emptyScores();
  let days = 0;
  for (const [entryDate, entry] of Object.entries(entries)) {
    const scores = analyzeEntry(entry);
    if (!Object.values(scores).some((v) => v)) continue;
    days += 1;
    const age = Math.max(0, daysBetween(entryDate, today));
    const weight = 0.5 ** (age / HALF_LIFE_DAYS);
    for (const [key, value] of Object.entries(scores)) totals[key] += value * weight;
  }
  let total = 0;
  for (const value of Object.values(totals)) total += value;
  const shares = Object.fromEntries(
    Object.entries(totals).map(([key, value]) => [key, total ? value / total : 0]),
  );
  return new EmotionMap(shares, Math.min(1, days / DAYS_TO_GROW), days);
}

// ---------------------------------------------------------------- 色

function hex(rgb) {
  return "#" + rgb.map((c) => pyRound(Math.max(0, Math.min(1, c)) * 255).toString(16).padStart(2, "0")).join("");
}

const ONE_THIRD = 1.0 / 3.0;
const ONE_SIXTH = 1.0 / 6.0;
const TWO_THIRD = 2.0 / 3.0;

function v(m1, m2, hue) {
  hue = pyMod(hue, 1.0);
  if (hue < ONE_SIXTH) return m1 + (m2 - m1) * hue * 6.0;
  if (hue < 0.5) return m2;
  if (hue < TWO_THIRD) return m1 + (m2 - m1) * (TWO_THIRD - hue) * 6.0;
  return m1;
}

function hlsToRgb(h, l, s) {
  if (s === 0) return [l, l, l];
  const m2 = l <= 0.5 ? l * (1.0 + s) : l + s - l * s;
  const m1 = 2.0 * l - m2;
  return [v(m1, m2, h + ONE_THIRD), v(m1, m2, h), v(m1, m2, h - ONE_THIRD)];
}

function fromHls(hue, lightness, saturation) {
  return hex(hlsToRgb(pyMod(hue, 360) / 360, lightness, saturation));
}

function luminance(hexColor) {
  const channel = (value) => {
    const c = value / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hexColor.slice(i, i + 2), 16));
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

export function contrast(a, b) {
  const [la, lb] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (la + 0.05) / (lb + 0.05);
}

function mixedHue(emotionMap) {
  let x = 0;
  let y = 0;
  for (const emotion of EMOTIONS) {
    const share = emotionMap.shares[emotion.key] || 0;
    x += share * Math.cos(radians(emotion.hue));
    y += share * Math.sin(radians(emotion.hue));
  }
  if (x === 0 && y === 0) return [DEFAULT_HUE, 0];
  return [pyMod(degrees(Math.atan2(y, x)), 360), Math.min(1, Math.hypot(x, y))];
}

function blendHue(start, end, amount) {
  const diff = pyMod(end - start + 180, 360) - 180;
  return pyMod(start + diff * amount, 360);
}

function darkenUntilReadable(hue, saturation, lightness, text) {
  while (lightness > 0.05) {
    const color = fromHls(hue, lightness, saturation);
    if (contrast(color, text) >= 4.5) return color;
    lightness -= 0.02;
  }
  return fromHls(hue, 0.05, saturation);
}

// その日の日記1つ分の「滴の色」。その日に出てきた気持ちの色を混ぜる（気持ちがなければ空色）
export function dropColor(entry) {
  const scores = analyzeEntry(entry);
  let total = 0;
  for (const value of Object.values(scores)) total += value;
  if (!total) return fromHls(DEFAULT_HUE, 0.66, 0.30);
  const shares = Object.fromEntries(Object.entries(scores).map(([key, value]) => [key, value / total]));
  const [hue, unity] = mixedHue(new EmotionMap(shares, 1, 1));
  return fromHls(hue, 0.62, 0.35 + 0.4 * unity);
}

// 日記の滴の色を、古い日付から順に並べる（画面の下の滴だまりに使う）
export function poolColors(entries) {
  return Object.keys(entries).sort().map((day) => dropColor(entries[day]));
}

export function makeTheme(emotionMap) {
  const growth = emotionMap.growth;
  const [mixed, unity] = mixedHue(emotionMap);
  const hue = blendHue(DEFAULT_HUE, mixed, growth);
  const positive = emotionMap.share(...EMOTIONS.filter((e) => e.positive).map((e) => e.key));
  const ranked = emotionMap.ranked();
  let accentHue = ranked.length > 1 ? BY_KEY[ranked[1][0]].hue : hue;
  accentHue = blendHue(DEFAULT_HUE, accentHue, growth);

  const saturation = 0.12 + growth * (0.25 + 0.25 * unity + 0.2 * positive);
  const text = "#1f1f24";
  const background = fromHls(hue, 0.955 - 0.02 * (1 - positive) * growth, saturation * 0.8);
  const backgroundEnd = fromHls(blendHue(hue, accentHue, 0.6), 0.93, saturation * 0.7);
  const panel = fromHls(hue, 0.985, saturation * 0.5);
  const primary = darkenUntilReadable(hue, Math.min(0.85, saturation + 0.15), 0.5, "#ffffff");
  const accent = fromHls(accentHue, 0.62, Math.min(0.8, saturation + 0.2));
  const hover = darkenUntilReadable(accentHue, Math.min(0.85, saturation + 0.15), 0.45, "#ffffff");

  const softness = emotionMap.share("relief", "gratitude", "tired") * growth;
  const energy = emotionMap.share("joy", "excitement", "irritation") * growth;
  const tension = emotionMap.share("frustration", "anxiety", "irritation") * growth;
  return {
    primary,
    accent,
    hover,
    background,
    background_end: backgroundEnd,
    panel,
    text,
    radius: pyRound(4 + 16 * softness),
    padding: pyRound(6 + (10 * (softness + (1 - tension))) / 2),
    border: 1 + pyRound(2 * tension),
    bold: energy > 0.45,
    gradient_angle: pyMod(pyRound(hue), 360),
  };
}

// ---------------------------------------------------------------- ダイアの性格

export function describePersonality(p) {
  const traits = [];
  if (p.energy >= 0.4) traits.push("元気いっぱい");
  if (p.warmth >= 0.3) traits.push("おだやかでていねい");
  if (p.support >= 0.4) traits.push("そっと寄り添う");
  return traits.length ? traits.join("・") : "まだ育ちはじめ";
}

export function makePersonality(emotionMap) {
  const growth = emotionMap.growth;
  return {
    energy: emotionMap.share("joy", "excitement", "irritation") * growth,
    warmth: emotionMap.share("gratitude", "relief") * growth,
    support: emotionMap.share("frustration", "anxiety", "tired") * growth,
    seed: parseInt(emotionMap.signature().slice(0, 8), 16),
  };
}

const PRAISE = {
  energy: ["やったね！", "今日もナイス！", "すごいすごい！", "いいね、その調子！"],
  warmth: ["今日もおつかれさまでした。", "ていねいに書いてくれてありがとう。",
    "ゆっくり書けたね。", "今日のきみを受け取りました。"],
  support: ["書いてくれてうれしいよ。", "今日もよくがんばったね。",
    "うまくいかない日も、ちゃんと残せたね。", "ここまで来たきみ、えらいよ。"],
  plain: ["書けたね！", "おつかれさま！", "今日の記録、受け取ったよ。"],
};
const ENDING = {
  energy: ["また明日も会おうね！", "明日もいっしょに行こう！", "ダイア、踊っちゃう！"],
  warmth: ["また明日の夜にお待ちしています。", "どうぞゆっくり休んでくださいね。",
    "明日もおだやかな一日になりますように。"],
  support: ["無理しないで、ゆっくり休んでね。", "明日はきっと少し軽くなるよ。",
    "ダイアはいつでもここにいるよ。"],
  plain: ["また明日の夜ね。", "ゆっくり休んでね。"],
};
const WAITING = {
  energy: "今夜の3つの質問、待ってたよ！ さくっといこう！",
  warmth: "今夜も3つの質問、ゆっくりで大丈夫ですよ。",
  support: "今日はどうだった？ ひとことだけでも聞かせてね。",
  plain: "今夜の3つの質問、待ってるね。30秒でいいよ。",
};

function strongest(p) {
  const traits = { energy: p.energy, warmth: p.warmth, support: p.support };
  const key = maxKey(traits);
  return traits[key] >= 0.2 ? key : "plain";
}

function pick(options, seed, salt) {
  return options[sha256Bytes(`${seed}:${salt}`)[0] % options.length];
}

export function waitingMessage(p) {
  return WAITING[strongest(p)];
}

export function completionMessage(p, today, todayScores = null) {
  const trait = strongest(p);
  const parts = [pick(PRAISE[trait], p.seed, today + "praise")];
  if (todayScores && Object.values(todayScores).some((v) => v)) {
    parts.push(`今日は「${BY_KEY[maxKey(todayScores)].label}」が多めだったね。`);
  }
  parts.push(pick(ENDING[trait], p.seed, today + "ending"));
  return parts.join("");
}
