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
  const pixels = new Uint8ClampedArray(SIZE * SIZE * 4);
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

// ---------------------------------------------------------------- 画面に出す

export class DiaAnimator {
  constructor(canvas, sprite, { accent, still = false } = {}) {
    this.canvas = canvas;
    this.still = still; // 「動きを減らす」設定の人には、最初の1枚だけを見せる
    this.sprite = sprite;
    this.accent = accent;
    canvas.width = sprite.size;
    canvas.height = sprite.size;
    this.ctx = canvas.getContext("2d");
    this.image = this.ctx.createImageData(sprite.size, sprite.size);
    this.cache = new Map();
    this.timeline = [{ ms: 1000, state: { eyes: "open" } }];
    this.loop = true;
    this.elapsed = 0;
    this.last = null;
    this.shownKey = null;
  }

  setAccent(accent) {
    if (accent === this.accent) return;
    this.accent = accent;
    this.cache.clear();
    this.shownKey = null;
  }

  play(timeline, { loop = false, then = null } = {}) {
    this.timeline = timeline;
    this.loop = loop;
    this.then = then;
    this.elapsed = 0;
  }

  draw(state) {
    const key = JSON.stringify(state) + this.accent;
    if (key === this.shownKey) return;
    let pixels = this.cache.get(key);
    if (!pixels) {
      pixels = paint(this.sprite, composeGrid(this.sprite, state), this.accent);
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
