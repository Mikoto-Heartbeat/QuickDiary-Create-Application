// 「これで完了」のときの演出と、たまっていく日記の滴の計算
// （services/pulse.py を JavaScript に移したもの。tests/test_pulse.py で一致を確かめる）。
// 1. ドクン、ドクン：画面の色が心臓の鼓動のように2回、ふわっと広がって戻る（heartbeat）
// 2. ぽちゃん：今夜の日記の色の滴が1つ落ちて、画面の下の「滴だまり」に加わる（completionFrame）
// 3. 滴だまり：日記の数だけ、画面の下にうっすらたまって残る（poolRatio / poolStops / poolWave）

export const BEATS = [[0, 1.0], [330, 0.8]]; // [始まる時刻ミリ秒, 強さ]
export const BEAT_PEAK_MS = 110;
export const BEAT_FADE_MS = 420;
export const BEAT_ALPHA = 0.45;
export const BEAT_MIN_RADIUS = 0.25;
export const BEAT_MAX_RADIUS = 1.0;

export const DROP_AT_MS = 760;
export const DROP_GRAVITY = 0.0025;
export const DROP_RADIUS = 12;
export const SPLASH_MS = 700;

export const POOL_ALPHA = 0.38;
export const POOL_MIN = 0.10;
export const POOL_MAX = 0.30;
export const POOL_HALF_DAYS = 30;
export const WAVE_PX = 3.0;
export const SPLASH_WAVE_PX = 9.0;

// t ミリ秒目の鼓動の強さ（0〜1）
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

// 「これで完了」から t ミリ秒目の演出。dropFrom：滴が落ち始める高さ、dropTo：滴だまりの水面の高さ（px）
export function completionFrame(t, dropFrom, dropTo) {
  const beat = heartbeat(t);
  const distance = Math.max(dropTo - dropFrom, 0);
  const fallMs = Math.sqrt((2 * distance) / DROP_GRAVITY);
  const impact = DROP_AT_MS + fallMs;
  const beatsEnd = BEATS[BEATS.length - 1][0] + BEAT_PEAK_MS + BEAT_FADE_MS;
  let drop = null;
  let splash = null;
  let fill = 0;
  if (t >= DROP_AT_MS && t < impact) {
    const d = t - DROP_AT_MS;
    drop = Math.round(dropFrom + (DROP_GRAVITY * d * d) / 2);
  } else if (t >= impact) {
    splash = Math.min(1, (t - impact) / SPLASH_MS);
    fill = 1 - (1 - splash) ** 3;
  }
  const done = t >= Math.max(impact + SPLASH_MS, beatsEnd);
  return { beat, drop, splash, fill, done };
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
