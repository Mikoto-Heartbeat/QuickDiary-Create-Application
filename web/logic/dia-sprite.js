// ダイアちゃんのドット絵アニメ（48×48ドット・全身）。
// 絵は dia-sprite.json の「パーツ」（髪・顔・目・口・腕・エフェクト）を重ねて作る。
// 動きの台本（タイムライン）は育った性格（元気さ・おだやかさ・寄り添い度）から毎回計算するので、
// 性格の数値が少し違えば、動きの速さや最後のしぐさも少しずつ変わる。

const NO_OUTLINE = new Set([".", "K", "T", "L"]); // これらの隣には外側の線を引かない

function hexToRgb(hex) {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
}

function darken(hex, amount) {
  return "#" + hexToRgb(hex).map((c) => Math.round(c * (1 - amount)).toString(16).padStart(2, "0")).join("");
}

// ある瞬間の見た目（state）から、重ねるパーツの一覧を作る
export function layersFor(state) {
  const y = state.y || 0; // 全身ごと上下（ジャンプなど）
  const head = [state.headX || 0, (state.headY || 0) + y];
  const layers = [
    ["hairBack", ...head],
    ["body", 0, y],
    ["face", ...head],
    ["blush", ...head],
    [`eyes.${state.eyes || "open"}`, ...head],
    [`mouth.${state.mouth || "smile"}`, ...head],
    ["hairFront", ...head],
    [`ahoge.${state.ahoge || "0"}`, ...head],
    ["clip", ...head],
  ];
  for (const [name, dx = 0, dy = 0] of state.fx || []) layers.push([name, dx + head[0], dy + head[1]]);
  layers.push([`armR.${state.armR || "down"}`, 0, y]);
  layers.push([`armL.${state.armL || "down"}`, 0, y]);
  return layers;
}

// パーツを重ね、外側の線と「髪と顔のさかいめの線」を引いた 64×64 の文字の地図を返す
export function composeGrid(sprite, state) {
  const SIZE = sprite.size;
  const grid = Array.from({ length: SIZE }, () => new Array(SIZE).fill("."));
  for (const [name, dx, dy] of layersFor(state)) {
    const part = sprite.parts[name];
    if (!part) continue;
    part.rows.forEach((row, ry) => {
      for (let rx = 0; rx < row.length; rx++) {
        const c = row[rx];
        const x = part.x + rx + dx;
        const y = part.y + ry + dy;
        if (c !== "." && x >= 0 && x < SIZE && y >= 0 && y < SIZE) grid[y][x] = c;
      }
    });
  }
  const at = (x, y) => (x >= 0 && x < SIZE && y >= 0 && y < SIZE ? grid[y][x] : ".");
  const out = grid.map((r) => r.slice());
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const c = grid[y][x];
      const near = [at(x + 1, y), at(x - 1, y), at(x, y + 1), at(x, y - 1)];
      if (c === "." && near.some((v) => !NO_OUTLINE.has(v))) out[y][x] = "K";
      else if (sprite.hair.includes(c) && near.some((v) => sprite.skin.includes(v))) out[y][x] = "k";
    }
  }
  return out;
}

// 地図を色にする。accent を渡すと、星のヘアピンやきらきらがその色に染まる
export function paint(sprite, grid, accent) {
  const SIZE = sprite.size;
  const palette = { ...sprite.palette };
  if (accent) {
    palette.A = accent;
    palette.a = darken(accent, 0.3);
  }
  const rgb = Object.fromEntries(Object.entries(palette).map(([k, v]) => [k, hexToRgb(v)]));
  const pixels = new Uint8ClampedArray(grid.length * SIZE * 4); // のぞき込みの絵は縦が短い
  grid.forEach((row, y) => row.forEach((c, x) => {
    if (c === ".") return;
    const i = (y * SIZE + x) * 4;
    pixels.set([...rgb[c], 255], i);
  }));
  return pixels;
}

// ---------------------------------------------------------------- 動きの台本

// 性格の数値（0〜1）から決まる「小さな乱数」。同じ性格なら毎回同じ動きになる
function jitter(seed, salt) {
  let h = (seed ^ (salt * 2654435761)) >>> 0;
  h = Math.imul(h ^ (h >>> 15), 2246822507) >>> 0;
  h = Math.imul(h ^ (h >>> 13), 3266489909) >>> 0;
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296; // 0〜1
}

function tempoOf(p) {
  // 元気なほど速く、寄り添い度が高いほどゆっくり
  return 1 + 0.5 * p.energy - 0.35 * p.support;
}

// ふだん（待っている間）：呼吸で頭が1ドット上下し、ときどきまばたき
export function idleTimeline(p) {
  const t = tempoOf(p);
  const ms = (v) => Math.round(v / t);
  const blinkAt = 0.3 + 0.4 * jitter(p.seed, 1);
  const sway = p.energy > 0.3; // 元気な子はアホ毛がゆれる
  const steps = [
    { ms: ms(1600 * blinkAt), state: { eyes: "open" } },
    { ms: 110, state: { eyes: "closed" } },
    { ms: ms(1600 * (1 - blinkAt)), state: { eyes: "open", ahoge: sway ? "1" : "0" } },
    { ms: ms(900), state: { eyes: "open", headY: 1, ahoge: sway ? "2" : "0" } },
    { ms: ms(700), state: { eyes: "open" } },
  ];
  if (p.warmth > 0.3) steps[4].state.eyes = "happy"; // おだやかな子は、ふと目を細める
  return steps;
}

// あくび：目がとろん → 手を口に → 大あくび（なみだ・息） → 性格ごとのしめくくり
export function yawnTimeline(p) {
  const t = tempoOf(p);
  const ms = (v) => Math.round(v / t);
  const hold = 1 + 0.8 * p.support; // 寄り添い度が高いほど、ゆっくり大きなあくび
  const big = { eyes: "squeeze", mouth: "yawn", armL: "mouth3", headY: -1 };
  const steps = [
    { ms: ms(500), state: { eyes: "open" } },
    { ms: ms(300), state: { eyes: "half" } },
    { ms: ms(180), state: { eyes: "sleepy", mouth: "o", armL: "mouth1" } },
    { ms: ms(180), state: { eyes: "squeeze", mouth: "yawn1", armL: "mouth2", headY: -1 } },
    { ms: ms(260), state: { ...big, fx: [["tear"], ["breath.1"]] } },
    { ms: ms(260), state: { ...big, fx: [["tear"], ["breath.2"]] } },
    { ms: ms(420 * hold), state: { ...big, fx: [["tear"], ["breath.3"]] } },
    { ms: ms(200), state: { eyes: "sleepy", mouth: "yawn1", armL: "mouth2", fx: [["tear"]] } },
    { ms: ms(200), state: { eyes: "sleepy", mouth: "o", armL: "mouth1" } },
  ];
  if (p.support > 0.3) {
    // ねむそうに、こくり…とうなずく
    steps.push(
      { ms: ms(450), state: { eyes: "sleepy", headY: 1 } },
      { ms: ms(350), state: { eyes: "closed", headY: 2 } },
      { ms: ms(300), state: { eyes: "half", headY: 0 } },
    );
  }
  if (p.energy > 0.3) {
    // ぷるぷるっとねむけを飛ばして、ぴょこっ
    steps.push(
      { ms: ms(110), state: { eyes: "closed", headX: -1, ahoge: "2" } },
      { ms: ms(110), state: { eyes: "closed", headX: 1, ahoge: "1" } },
      { ms: ms(110), state: { eyes: "closed", headX: -1, ahoge: "2" } },
      { ms: ms(160), state: { eyes: "open", mouth: "open", y: -2, ahoge: "1", fx: [["sparkle"]] } },
      { ms: ms(220), state: { eyes: "open", mouth: "smile", ahoge: "0" } },
    );
  }
  if (p.warmth > 0.3) {
    // にっこりして、ハート
    steps.push({ ms: ms(800), state: { eyes: "happy", mouth: "smile", fx: [["heart"]] } });
  }
  steps.push({ ms: ms(500), state: { eyes: "open" } });
  return steps;
}

// 手招き（ホーム画面＝今夜の日記をまだ書いていないとき）：「おいで、おいで」
export function beckonTimeline(p) {
  const t = tempoOf(p);
  const ms = (v) => Math.round(v / t);
  const reps = 2 + Math.round(2 * p.energy);     // 元気な子ほどたくさん手をふる
  const tilt = p.warmth > 0.3 ? 1 : 0;            // おだやかな子は首をかしげる
  const face = { eyes: "happy", mouth: "open", headX: tilt };
  const steps = [
    { ms: ms(300), state: { eyes: "open", armR: "up1" } },
  ];
  for (let i = 0; i < reps; i++) {
    steps.push(
      { ms: ms(260), state: { ...face, armR: "beckon1" } },
      { ms: ms(260), state: { ...face, mouth: "smile", armR: "beckon2", ahoge: p.energy > 0.3 ? "1" : "0" } },
    );
  }
  if (p.energy > 0.3) {
    steps.push({ ms: ms(180), state: { ...face, armR: "beckon1", y: -1, fx: [["sparkle"]] } });
  }
  if (p.support > 0.3) {
    // 「だいじょうぶ、ここにいるよ」と、ゆっくりうなずく
    steps.push(
      { ms: ms(400), state: { eyes: "happy", mouth: "smile", headY: 1 } },
      { ms: ms(400), state: { eyes: "open", mouth: "smile" } },
    );
  }
  if (p.warmth > 0.3) steps.push({ ms: ms(700), state: { eyes: "happy", mouth: "smile", headX: tilt, fx: [["heart"]] } });
  steps.push({ ms: ms(500), state: { eyes: "open" } });
  return steps;
}

// 喜ぶ（「これで完了」を押したとき）：ばんざいしてジャンプ
export function joyTimeline(p) {
  const t = tempoOf(p);
  const ms = (v) => Math.round(v / t);
  const jumps = 1 + Math.round(2 * p.energy);     // 元気な子ほど何度もジャンプ
  const height = p.support > 0.5 ? 1 : 3 - (p.warmth > 0.5 ? 1 : 0);
  const steps = [{ ms: ms(160), state: { eyes: "open", mouth: "o", armL: "up1", armR: "up1" } }];
  for (let i = 0; i < jumps; i++) {
    steps.push(
      { ms: ms(110), state: { eyes: "happy", mouth: "open", armL: "up1", armR: "up1", y: 1 } },
      { ms: ms(220), state: { eyes: "happy", mouth: "open", armL: "up2", armR: "up2", y: -height, ahoge: "1", fx: [["sparkle"]] } },
      { ms: ms(140), state: { eyes: "happy", mouth: "open", armL: "up2", armR: "up2", y: -Math.ceil(height / 2), ahoge: "2" } },
    );
  }
  steps.push({ ms: ms(200), state: { eyes: "happy", mouth: "smile", armL: "up1", armR: "up1" } });
  if (p.warmth > 0.3) steps.push({ ms: ms(800), state: { eyes: "happy", mouth: "smile", fx: [["heart"]] } });
  if (p.support > 0.3) {
    // 「よくがんばったね」とやさしくうなずく
    steps.push(
      { ms: ms(400), state: { eyes: "closed", mouth: "smile", headY: 1 } },
      { ms: ms(400), state: { eyes: "happy", mouth: "smile" } },
    );
  }
  steps.push({ ms: ms(600), state: { eyes: "happy", mouth: "smile" } });
  return steps;
}

// ふだんのくり返し。mode は "waiting"（まだ書いていない）か "happy"（書いた）。
// 待っている間は、ときどき手招きとあくび。書いたあとは、のんびりしてときどきあくび。
export function routine(mode, p) {
  const idle = idleTimeline(p);
  if (mode === "waiting") return [...idle, ...beckonTimeline(p), ...idle, ...idle, ...yawnTimeline(p), ...idle];
  const calm = idle.map((step) => ({ ...step, state: { ...step.state, mouth: "smile" } }));
  return [...calm, ...calm, ...calm, ...yawnTimeline(p)];
}

// ---------------------------------------------------------------- さわったときの反応
// （Mac 版 services/dia_motion.py と同じ計算。tests/test_dia_motion.py で一致を確かめる）

// 連打：DIZZY_WINDOW_MS ミリ秒のあいだに DIZZY_TAPS 回たたくと、目を回す
export const DIZZY_TAPS = 5;
export const DIZZY_WINDOW_MS = 1500;

// たたいた時刻（ミリ秒）の一覧から、"poke"（つつかれた）か "dizzy"（目を回す）を決める
export function tapKind(tapTimes) {
  if (!tapTimes.length) return "poke";
  const last = tapTimes[tapTimes.length - 1];
  const recent = tapTimes.filter((t) => last - t < DIZZY_WINDOW_MS);
  return recent.length >= DIZZY_TAPS ? "dizzy" : "poke";
}

const timer = (p) => {
  const t = tempoOf(p);
  return (v) => Math.round(v / t);
};

// 1回つつかれた：「わっ」とびっくりして、ぴょこっと跳ねる
export function pokeTimeline(p) {
  const ms = timer(p);
  const steps = [
    { ms: ms(90), state: { eyes: "wide", mouth: "o", fx: [["pop"]] } },
    { ms: ms(130), state: { eyes: "wide", mouth: "o", y: -2, ahoge: "1", fx: [["pop"]] } },
    { ms: ms(120), state: { eyes: "open", mouth: "o", y: -1, ahoge: "2" } },
  ];
  if (p.energy > 0.3) steps.push({ ms: ms(140), state: { eyes: "happy", mouth: "open", y: -2, ahoge: "1", fx: [["sparkle"]] } });
  if (p.warmth > 0.3) steps.push({ ms: ms(600), state: { eyes: "happy", mouth: "smile", fx: [["heart"]] } });
  else if (p.support > 0.3) steps.push({ ms: ms(600), state: { eyes: "open", mouth: "smile", headX: 1 } });
  steps.push({ ms: ms(400), state: { eyes: "happy", mouth: "smile" } });
  return steps;
}

// 連打された：目がぐるぐる、頭の上を星が回る。ふらふらしてから、性格ごとに立ち直る
export function dizzyTimeline(p) {
  const ms = timer(p);
  const spins = 3 + Math.round(2 * p.support); // 寄り添い型は、ちょっと長めにふらふら
  const steps = [{ ms: ms(140), state: { eyes: "dizzy", mouth: "o", y: 1, fx: [["pop"]] } }];
  const sway = [-1, 0, 1, 0];
  for (let i = 0; i < spins * 3; i++) {
    steps.push({ ms: ms(130), state: {
      eyes: "spiral", mouth: "wavy", headX: sway[i % 4], ahoge: String(i % 3), fx: [[`dizzy.${(i % 3) + 1}`]],
    } });
  }
  steps.push(
    { ms: ms(260), state: { eyes: "closed", mouth: "wavy", headY: 1 } },
    { ms: ms(260), state: { eyes: "half", mouth: "o", fx: [["sweat"]] } },
  );
  if (p.energy > 0.3) {
    steps.push(
      { ms: ms(100), state: { eyes: "closed", headX: -1, ahoge: "2" } },
      { ms: ms(100), state: { eyes: "closed", headX: 1, ahoge: "1" } },
      { ms: ms(160), state: { eyes: "open", mouth: "open", y: -2, fx: [["sparkle"]] } },
    );
  }
  if (p.warmth > 0.3) steps.push({ ms: ms(700), state: { eyes: "happy", mouth: "smile", fx: [["heart"]] } });
  steps.push({ ms: ms(500), state: { eyes: "open", mouth: "smile" } });
  return steps;
}

// つかまれてぶら下がっている間（くり返す）：手をばたばた
export function dangleTimeline(p) {
  const ms = timer(p);
  return [
    { ms: ms(160), state: { eyes: "wide", mouth: "o", armL: "up1", armR: "up2", headX: -1, ahoge: "1" } },
    { ms: ms(160), state: { eyes: "wide", mouth: "o", armL: "up2", armR: "up1", headX: 1, ahoge: "2" } },
  ];
}

// はしごを登っている間（くり返す）：右手・左手を交互に上へ
export function climbTimeline(p) {
  const ms = timer(p);
  const face = { eyes: p.support <= 0.3 ? "squeeze" : "closed", mouth: "o" };
  return [
    { ms: ms(200), state: { ...face, armL: "up2", armR: "up1", fx: [["sweat"]] } },
    { ms: ms(200), state: { ...face, armL: "up1", armR: "up2", y: -1, fx: [["sweat"]] } },
  ];
}

// 登りきって元の場所にもどった：「ふぅ」とひと息、それから性格ごとのしめくくり
export function backTimeline(p) {
  const ms = timer(p);
  const steps = [
    { ms: ms(350), state: { eyes: "closed", mouth: "o", fx: [["sweat"], ["breath.1"]] } },
    { ms: ms(300), state: { eyes: "closed", mouth: "smile", fx: [["sweat"]] } },
  ];
  if (p.energy > 0.3) steps.push({ ms: ms(300), state: { eyes: "happy", mouth: "open", armL: "up2", armR: "up2", y: -2, fx: [["sparkle"]] } });
  if (p.warmth > 0.3) steps.push({ ms: ms(700), state: { eyes: "happy", mouth: "smile", fx: [["heart"]] } });
  if (p.support > 0.3) {
    steps.push(
      { ms: ms(400), state: { eyes: "happy", mouth: "smile", headY: 1 } },
      { ms: ms(300), state: { eyes: "open", mouth: "smile" } },
    );
  }
  steps.push({ ms: ms(500), state: { eyes: "happy", mouth: "smile" } });
  return steps;
}

// ドラッグして放したあとの「落ちる → はしごで登ってくる」の位置（画面の点＝px）
export const FALL_GRAVITY = 0.003; // px / ミリ秒²（だんだん速く落ちる）
export const LADDER_WAIT_MS = 450; // 画面の外に消えてから、はしごが出てくるまで
export const LADDER_RISE_MS = 350; // はしごが下からのびてくる時間
export const CLIMB_MAX_MS = 2600;  // 登るのにかける時間の上限

// 登る速さ（px / ミリ秒）。元気な子ほど速い
export function climbSpeed(p) {
  return 0.22 * tempoOf(p);
}

function timelineState(timeline, elapsed) {
  let t = elapsed;
  for (const step of timeline) {
    if (t < step.ms) return step.state;
    t -= step.ms;
  }
  return timeline[timeline.length - 1].state;
}

// 放してから t ミリ秒後のダイアの位置と見た目。
// start：放したときのダイアの上端、floor：ここより下に行くと画面から消える、home：元の上端。
// phase は "fall"（落ちている）/"wait"（画面の外）/"climb"（登っている）/"done"（もどった）。
// ladder ははしごの上端（出ていないときは null）。
export function dropFrame(p, time, start, floor, home) {
  let t = time;
  const distance = Math.max(floor - start, 0);
  const fallMs = Math.sqrt((2 * distance) / FALL_GRAVITY);
  const fallen = { eyes: "squeeze", mouth: "open", armL: "up2", armR: "up2", ahoge: "1", fx: [["sweat"]] };
  if (t < fallMs) {
    return { phase: "fall", y: Math.round(start + (FALL_GRAVITY * t * t) / 2), atHome: false, ladder: null, state: fallen };
  }
  t -= fallMs;
  if (t < LADDER_WAIT_MS + LADDER_RISE_MS) {
    const rise = Math.max(t - LADDER_WAIT_MS, 0) / LADDER_RISE_MS;
    return {
      phase: "wait", y: Math.round(floor), atHome: true,
      ladder: rise > 0 ? Math.round(floor - (floor - home) * rise) : null, state: fallen,
    };
  }
  t -= LADDER_WAIT_MS + LADDER_RISE_MS;
  const speed = Math.max(climbSpeed(p), (floor - home) / CLIMB_MAX_MS);
  const climbMs = (floor - home) / speed;
  if (t < climbMs) {
    const climb = climbTimeline(p);
    const total = climb.reduce((sum, s) => sum + s.ms, 0);
    return { phase: "climb", y: Math.round(floor - speed * t), atHome: true, ladder: Math.round(home), state: timelineState(climb, t % total) };
  }
  return { phase: "done", y: Math.round(home), atHome: true, ladder: null, state: { eyes: "open" } };
}

// はしごのドット絵（幅48・高さ height ドット）。R=木の色、r=影、K=線
export function ladderRows(height) {
  const rows = [];
  for (let y = 0; y < height; y++) {
    const row = new Array(48).fill(".");
    if (y % 6 === 2 || y % 6 === 3) {
      const c = y % 6 === 2 ? "R" : "r";
      row[12] = "K";
      for (let x = 13; x < 35; x++) row[x] = c;
      row[35] = "K";
    }
    for (const [x, c] of [[11, "K"], [12, "R"], [13, "r"], [14, "K"], [33, "K"], [34, "R"], [35, "r"], [36, "K"]]) row[x] = c;
    rows.push(row.join(""));
  }
  if (rows.length) rows[0] = rows[0].slice(0, 11) + "KKKK" + rows[0].slice(15, 33) + "KKKK" + rows[0].slice(37);
  return rows;
}

// ---------------------------------------------------------------- のぞき込み（記入欄の上の縁から）
// ふだんのダイアは、記入欄の上の縁から顔と手だけを出して「のぞき込んで」いる。
// 体は記入欄のうしろにかくれていて、腕を使う動き（手招き・あくび・ばんざい など）のときだけ
// 体をぐっと持ち上げて、腕まで見せる。
// 絵は幅48・高さ PEEK_HEIGHT ドット。上から PEEK_EDGE ドット目が記入欄の上の縁の高さ。
// （Mac 版 services/dia_motion.py と同じ計算）

export const PEEK_EDGE = 34;
export const PEEK_HEIGHT = 37;
export const PEEK_SINK = 9;
export const PEEK_RISE = 8;
export const PEEK_STEP_MS = 80;
export const PEEK_HAND = [".KKKK.", "KSSSSK", "KsSsSK", "KSSSSK", ".KKKK."];
export const PEEK_HAND_X = { armL: 9, armR: 33 };
export const PEEK_HAND_TOP = PEEK_EDGE - 2;

// この見た目のとき、体をどれだけ持ち上げるか。腕を使っていれば PEEK_RISE
export function peekRise(state) {
  if ("rise" in state) return state.rise;
  const armsUsed = ["armL", "armR"].some((arm) => (state[arm] || "down") !== "down");
  return armsUsed ? PEEK_RISE : 0;
}

// 台本を「のぞき込み」用にする。体を持ち上げる・沈めるところに、途中の1コマをはさむ
export function peekTimeline(timeline) {
  const out = [];
  let previous = 0;
  for (const step of timeline) {
    const rise = peekRise(step.state);
    if (rise !== previous) {
      out.push({ ms: PEEK_STEP_MS, state: { ...step.state, rise: Math.floor((rise + previous) / 2) } });
    }
    out.push({ ms: step.ms, state: { ...step.state, rise } });
    previous = rise;
  }
  return out;
}

// のぞき込んでいるダイアの文字の地図（幅48・高さ PEEK_HEIGHT）
export function peekGrid(sprite, state) {
  const full = composeGrid(sprite, state);
  const SIZE = sprite.size;
  const offset = PEEK_SINK - peekRise(state);
  const grid = [];
  for (let y = 0; y < PEEK_HEIGHT; y++) {
    const source = y - offset;
    grid.push(y < PEEK_EDGE && source >= 0 && source < SIZE ? full[source].slice() : new Array(SIZE).fill("."));
  }
  // 腕を使っていない側の手は、記入欄の縁にちょこんとかける
  for (const [arm, left] of Object.entries(PEEK_HAND_X)) {
    if ((state[arm] || "down") !== "down") continue;
    PEEK_HAND.forEach((row, ry) => {
      for (let rx = 0; rx < row.length; rx++) {
        if (row[rx] !== ".") grid[PEEK_HAND_TOP + ry][left + rx] = row[rx];
      }
    });
  }
  return grid;
}

// のぞき込みの絵の上端から、全身の絵の上端までの差（ドット）
export function peekHomeOffset(state = null) {
  return PEEK_SINK - (state ? peekRise(state) : 0);
}

// ---------------------------------------------------------------- せりふの文字送り
// ゲームのように、せりふを1文字ずつ出す（音は出さない）

export const TYPE_MS = 45;
export const TYPE_COMMA_MS = 180;
export const TYPE_STOP_MS = 320;
const COMMA_CHARS = "、，,";
const STOP_CHARS = "。！？!?…♪";

// i 文字目を出してから i+1 文字目を出すまでの待ち時間（ミリ秒）。最後は 0
export function typingDelays(text) {
  const chars = [...text];
  return chars.map((c, i) => {
    if (i === chars.length - 1) return 0;
    if (STOP_CHARS.includes(c) && !(STOP_CHARS + "」』）)").includes(chars[i + 1])) return TYPE_STOP_MS;
    if (COMMA_CHARS.includes(c)) return TYPE_COMMA_MS;
    return TYPE_MS;
  });
}

// ---------------------------------------------------------------- 画面に出す

export class DiaAnimator {
  constructor(canvas, sprite, { accent, still = false, peek = false } = {}) {
    this.canvas = canvas;
    this.peek = peek; // true：記入欄の上の縁から「のぞき込む」絵（体は記入欄のうしろ）
    this.still = still; // 「動きを減らす」設定の人には、最初の1枚だけを見せる
    this.sprite = sprite;
    this.accent = accent;
    this.ctx = canvas.getContext("2d");
    this.cache = new Map();
    this.setPeek(peek);
    this.timeline = [{ ms: 1000, state: { eyes: "open" } }];
    this.loop = true;
    this.elapsed = 0;
    this.last = null;
    this.shownKey = null;
    this.override = null;
  }

  // のぞき込み（peek=true）と全身（ドラッグ・落下・はしごの間）を切りかえる
  setPeek(peek) {
    this.peek = peek;
    const height = peek ? PEEK_HEIGHT : this.sprite.size;
    this.canvas.width = this.sprite.size;
    this.canvas.height = height;
    this.image = this.ctx.createImageData(this.sprite.size, height);
    this.shownKey = null;
  }

  setAccent(accent) {
    if (accent === this.accent) return;
    this.accent = accent;
    this.cache.clear();
    this.shownKey = null;
  }

  play(timeline, { loop = false, then = null } = {}) {
    this.timeline = this.peek ? peekTimeline(timeline) : timeline;
    this.loop = loop;
    this.then = then;
    this.elapsed = 0;
  }

  draw(state) {
    const key = JSON.stringify(state) + this.accent + (this.peek ? "peek" : "");
    if (key === this.shownKey) return;
    let pixels = this.cache.get(key);
    if (!pixels) {
      const grid = this.peek ? peekGrid(this.sprite, state) : composeGrid(this.sprite, state);
      pixels = paint(this.sprite, grid, this.accent);
      this.cache.set(key, pixels);
    }
    this.image.data.set(pixels);
    this.ctx.putImageData(this.image, 0, 0);
    this.shownKey = key;
  }

  stateAt(time) {
    let t = time;
    for (const step of this.timeline) {
      if (t < step.ms) return step.state;
      t -= step.ms;
    }
    return null;
  }

  tick(now) {
    if (this.last !== null) this.elapsed += now - this.last;
    this.last = now;
    const total = this.timeline.reduce((sum, s) => sum + s.ms, 0);
    if (this.elapsed >= total) {
      if (this.then) {
        const next = this.then;
        this.then = null;
        next();
      } else if (this.loop) this.elapsed %= total;
      else this.elapsed = total - 1;
    }
    if (this.override) {
      this.draw(this.override); // ドラッグ中・落下中は、画面側が決めた見た目を出す
      return;
    }
    const state = this.still ? this.timeline[0].state : this.stateAt(this.elapsed);
    this.draw(state || this.timeline[this.timeline.length - 1].state);
  }

  start() {
    const frame = (now) => {
      this.tick(now);
      this.raf = requestAnimationFrame(frame);
    };
    this.raf = requestAnimationFrame(frame);
  }
}
