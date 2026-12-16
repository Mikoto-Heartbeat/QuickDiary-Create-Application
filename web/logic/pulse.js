// 「これで完了」のときの演出と、たまっていく日記の滴の計算
// （services/pulse.py を JavaScript に移したもの。tests/test_pulse.py で一致を確かめる）。
// 順番（12/16 みこと決定）：
// 1. ぽわん：画面の真ん中に、大きなしずくがふくらんで現れる（appear）
// 2. きらきら：しずくが虹色に光りながら、いちばん奥（記入欄やダイアの後ろ）を落ちていく（rainbowStops / glow）
// 3. ぽちゃん：画面の下の「滴だまり」に着地。残る色はその日の気持ちの色
// 4. ドクン：着地の瞬間に1回だけ、画面の色が鼓動のように広がって戻る（heartbeat）。色も気持ちの色
// 滴だまり：日記の数だけ、画面の下にうっすらたまって残る（poolRatio / poolStops / poolWave）

export const BEATS = [[0, 1.0]]; // [着地から始まる時刻ミリ秒, 強さ]
export const BEAT_PEAK_MS = 110;
export const BEAT_FADE_MS = 420;
export const BEAT_ALPHA = 0.45;
export const BEAT_MIN_RADIUS = 0.25;
export const BEAT_MAX_RADIUS = 1.0;

export const APPEAR_MS = 360;
export const DROP_GRAVITY = 0.0011;
export const DROP_RADIUS = 30;
export const SPLASH_MS = 700;

export const RAINBOW_DEG_PER_MS = 0.45;
export const RAINBOW_STOPS = 6;
export const RAINBOW_SATURATION = 0.9;
export const RAINBOW_LIGHTNESS = 0.64;
export const GLOW_MS = 260;

export const POOL_ALPHA = 0.38;
export const POOL_MIN = 0.10;
export const POOL_MAX = 0.30;
export const POOL_HALF_DAYS = 30;
export const WAVE_PX = 3.0;
export const SPLASH_WAVE_PX = 9.0;

// Python の % と同じ（負の数でも 0 以上になる）
const mod = (a, b) => ((a % b) + b) % b;

// 着地から t ミリ秒目の鼓動の強さ（0〜1）。着地の前（t < 0）は 0
export function heartbeat(t) {
  let strength = 0;
  for (const [start, power] of BEATS) {
    const d = t - start;
    if (d < 0) continue;
    const level = d < BEAT_PEAK_MS
      ? Math.sin((d / BEAT_PEAK_MS) * Math.PI / 2)
      : Math.max(0, 1 - (d - BEAT_PEAK_MS) / BEAT_FADE_MS) ** 2;
    strength = Math.max(strength, level * power);
  }
  return strength;
}

// 鼓動の色の広がり（画面の対角線に対する割合）
export function beatRadius(strength) {
  return BEAT_MIN_RADIUS + (BEAT_MAX_RADIUS - BEAT_MIN_RADIUS) * strength;
}

// しずくの大きさ（0〜1、少しだけ大きくなりすぎてから戻る「ぽわん」）
export function appear(t) {
  if (t >= APPEAR_MS) return 1;
  const p = Math.max(t, 0) / APPEAR_MS - 1;
  return 1 + 2.70158 * p ** 3 + 1.70158 * p ** 2;
}

// 色相（度）・あざやかさ・明るさ から #rrggbb
function hslHex(hue, saturation, lightness) {
  const c = (1 - Math.abs(2 * lightness - 1)) * saturation;
  const h = mod(hue, 360) / 60;
  const x = c * (1 - Math.abs((h % 2) - 1));
  const [r, g, b] = [[c, x, 0], [x, c, 0], [0, c, x], [0, x, c], [x, 0, c], [c, 0, x]][Math.min(Math.floor(h), 5)];
  const m = lightness - c / 2;
  return `#${[r, g, b].map((v) => Math.floor((v + m) * 255 + 0.5).toString(16).padStart(2, "0")).join("")}`;
}

// t ミリ秒目の、しずくのいちばん上の色相（度）。時間とともにめぐる
export function rainbowHue(t) {
  return mod(t * RAINBOW_DEG_PER_MS, 360);
}

// t ミリ秒目のしずくの虹色（斜めのグラデーション：[位置 0〜1, 色]）
export function rainbowStops(t) {
  const base = rainbowHue(t);
  const n = RAINBOW_STOPS;
  return Array.from({ length: n }, (_, i) => [
    i / (n - 1), hslHex(base + (300 * i) / (n - 1), RAINBOW_SATURATION, RAINBOW_LIGHTNESS),
  ]);
}

// しずくのまわりの光の強さ（0.5〜1）。きらきらと明るくなったり暗くなったりする
export function glow(t) {
  return 0.75 + 0.25 * Math.sin((2 * Math.PI * t) / GLOW_MS);
}

// 「これで完了」から t ミリ秒目の演出。dropFrom：しずくが現れる高さ（画面の真ん中）、dropTo：滴だまりの水面の高さ（px）。
// still=true（「視差効果を減らす」）：しずくは落とさず、ドクンを1回だけ。滴だまりはすぐ新しい高さ
export function completionFrame(t, dropFrom, dropTo, still = false) {
  const beatsEnd = BEATS[BEATS.length - 1][0] + BEAT_PEAK_MS + BEAT_FADE_MS;
  if (still) {
    return { drop: null, scale: 0, hue: 0, glow: 0, beat: heartbeat(t), splash: null, fill: 1, done: t >= beatsEnd };
  }
  const distance = Math.max(dropTo - dropFrom, 0);
  const fallMs = Math.sqrt((2 * distance) / DROP_GRAVITY);
  const impact = APPEAR_MS + fallMs;
  let drop = null;
  let splash = null;
  let fill = 0;
  if (t < impact) {
    const d = Math.max(t - APPEAR_MS, 0);
    drop = Math.round(dropFrom + (DROP_GRAVITY * d * d) / 2);
  } else {
    splash = Math.min(1, (t - impact) / SPLASH_MS);
    fill = 1 - (1 - splash) ** 3;
  }
  return {
    drop,
    scale: drop !== null ? appear(t) : 0,
    hue: rainbowHue(t),
    glow: glow(t),
    beat: heartbeat(t - impact),
    splash,
    fill,
    done: t >= impact + Math.max(SPLASH_MS, beatsEnd),
  };
}

// 日記 count 日分の滴だまりの高さ（画面の高さに対する割合）。0日なら 0
export function poolRatio(count) {
  if (count <= 0) return 0;
  return POOL_MIN + (POOL_MAX - POOL_MIN) * (1 - 0.5 ** ((count - 1) / POOL_HALF_DAYS));
}

// 滴だまりの色の重なり（上=0 〜 下=1）。古い日記ほど下、新しい日記ほど水面の近く
export function poolStops(colors) {
  const n = colors.length;
  return colors.map((color, i) => [(n - 1 - i + 0.5) / n, color]);
}

// 水面の波（px）。x は画面の幅に対する位置 0〜1。滴が落ちた直後は大きくゆれる
export function poolWave(x, splash = null) {
  let amplitude = WAVE_PX;
  let phase = 0;
  if (splash !== null) {
    amplitude = WAVE_PX + (SPLASH_WAVE_PX - WAVE_PX) * (1 - splash) ** 2;
    phase = splash * 1.5;
  }
  return amplitude * (
    0.6 * Math.sin(2 * Math.PI * (1.3 * x + phase))
    + 0.4 * Math.sin(2 * Math.PI * (3.1 * x + 0.37 + 1.7 * phase))
  );
}

// 滴が落ちたところに広がる輪（[横の半径 px, 濃さ 0〜1]）
export function ripple(splash) {
  return [12 + 90 * (1 - (1 - splash) ** 2), (1 - splash) * 0.6];
}
