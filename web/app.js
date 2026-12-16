// iPhone 版（ホーム画面に追加する Web アプリ）の画面。
// 中身の計算は web/logic/（Mac 版の services/ と同じ計算）を使い、
// 日記はこの端末のブラウザの中（localStorage）だけに保存する。

import { BY_KEY, analyzeEntry } from "./logic/emotions.js";
import { buildMap, describePersonality, makePersonality, makeTheme } from "./logic/growth.js";
import { pyFixed } from "./logic/pynum.js";
import { completionReaction, reactionFor } from "./logic/dia.js";
import {
  DiaAnimator, backTimeline, dangleTimeline, dizzyTimeline, dropFrame, joyTimeline, ladderRows,
  pokeTimeline, routine, tapKind,
} from "./logic/dia-sprite.js";
import { createStore } from "./logic/store.js";

const AUTOSAVE_MS = 1000;
const QUESTION_KEYS = ["good", "improve", "tomorrow"];
const QUESTION_LABELS = { good: "達成したことは？", improve: "惜しかったことは？", tomorrow: "明日やりたいことは？" };
const EMPTY_DIARY_MESSAGE = "今夜はまだ日記がありません。3つの質問に、ひとことずつで大丈夫です。";
const LOADED_DIARY_MESSAGE = "保存済みの日記を読み込みました。編集内容は自動保存します。";

const $ = (id) => document.getElementById(id);
const store = createStore();
const answers = Object.fromEntries(QUESTION_KEYS.map((key) => [key, $(`q-${key}`)]));

let entryDate = todayJst();
let personality = null;
let celebration = null; // 「これで完了」直後のダイアの反応。次に入力するまで出し続ける
let saveTimer = null;
let diaImages = [];
// ドット絵のダイア（dia/sprite.json が読めたときだけ使う。読めなければ以前の画像表示）
let diaSprite = null;
let dia = null;
let diaMode = "";            // "waiting"（まだ書いていない）/ "happy"（書いた）
let diaCelebrating = false;  // 「これで完了」の喜びを再生中
let diaTraits = { energy: 0, warmth: 0, support: 0, seed: 0 };
let selectedHistoryDate = null;
let reduceMotion = false;    // iPhone の「視差効果を減らす」（動きを減らす）がオンか
let step = 0;                // いま表示している質問（0〜2）
let tapTimes = [];           // ダイアをたたいた時刻（連打の判定用）
let diaAct = null;           // ドラッグ・落下・はしごの最中の情報

function todayJst() {
  // Mac 版と同じく、日本時間の日付で日記を分ける
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Tokyo", year: "numeric", month: "2-digit", day: "2-digit",
  }).format(new Date());
}

function percent(share) {
  return `${pyFixed(share * 100, 0)}%`;
}

function currentAnswers() {
  return Object.fromEntries(QUESTION_KEYS.map((key) => [key, answers[key].value]));
}

function hasAnswers(values) {
  return QUESTION_KEYS.some((key) => (values[key] || "").trim());
}

// ---------------------------------------------------------------- 育つ日記

function applyTheme(theme) {
  const root = document.documentElement.style;
  root.setProperty("--primary", theme.primary);
  root.setProperty("--accent", theme.accent);
  root.setProperty("--hover", theme.hover);
  root.setProperty("--background", theme.background);
  root.setProperty("--background-end", theme.background_end);
  root.setProperty("--panel", theme.panel);
  root.setProperty("--text", theme.text);
  root.setProperty("--radius", `${theme.radius}px`);
  root.setProperty("--padding", `${theme.padding}px`);
  root.setProperty("--border", `${theme.border}px`);
  root.setProperty("--weight", theme.bold ? "bold" : "normal");
  // Mac 版（Qt）のグラデーションの向きを CSS の角度に直す
  root.setProperty("--angle", `${(theme.gradient_angle + 90) % 360}deg`);
  document.querySelector('meta[name="theme-color"]').setAttribute("content", theme.background);
}

function refreshGrowth() {
  const emotionMap = buildMap(store.loadAll(), todayJst());
  personality = makePersonality(emotionMap);
  const theme = makeTheme(emotionMap);
  applyTheme(theme);
  setDiaGrowth(personality, theme.accent);
  const ranked = emotionMap.ranked().slice(0, 3);
  $("growthSummary").textContent = ranked.length
    ? `よく出てくる気持ち：${ranked.map(([key, share]) => `${BY_KEY[key].label} ${percent(share)}`).join("、")}` +
      `（育ち具合 ${percent(emotionMap.growth)}）　ダイアの性格：${describePersonality(personality)}`
    : "日記が増えるほど、きみの気持ちでこの画面とダイアが育っていきます。";
  refreshDia();
}

// ---------------------------------------------------------------- ダイア

function findImage(state) {
  for (const name of [state, "normal"]) {
    for (const suffix of [".gif", ".png"]) {
      if (diaImages.includes(name + suffix)) return `dia/${name}${suffix}`;
    }
  }
  return null;
}

function playDiaRoutine() {
  dia.play(routine(diaMode, diaTraits), { loop: true });
}

// 育った性格と色をダイアに伝える。変わったら、今の動きを新しい性格で作り直す
function setDiaGrowth(p, accent) {
  if (!dia) return;
  dia.setAccent(accent);
  const next = { energy: p.energy, warmth: p.warmth, support: p.support, seed: p.seed };
  if (JSON.stringify(next) === JSON.stringify(diaTraits)) return;
  diaTraits = next;
  if (diaMode && !diaCelebrating) playDiaRoutine();
}

// 「これで完了」の喜び。ばんざいジャンプのあと、書いたあとの様子にもどる
function celebrateDia() {
  if (!dia) return;
  diaMode = "happy";
  diaCelebrating = true;
  dia.play(joyTimeline(diaTraits), { then: () => { diaCelebrating = false; playDiaRoutine(); } });
}

function showReaction(reaction) {
  $("diaMessage").textContent = `ダイア：「${reaction.message}」`;
  const picture = $("diaPicture");
  if (dia) {
    if (reaction.state !== diaMode) {
      diaMode = reaction.state;
      if (!diaCelebrating) playDiaRoutine(); // 反応の最中なら、終わってから新しい様子にする
    }
    return;
  }
  const src = findImage(reaction.state);
  const current = picture.querySelector("img");
  if (src && current && current.getAttribute("src") === src) return; // アニメを最初からやり直さない
  picture.textContent = "";
  if (!src) {
    picture.textContent = reaction.face;
    return;
  }
  const img = document.createElement("img");
  img.src = src;
  img.alt = "";
  img.onerror = () => { picture.textContent = reaction.face; };
  picture.append(img);
}

function refreshDia() {
  showReaction(celebration || reactionFor(store.listDates().includes(entryDate), personality));
}

// ---------------------------------------------------------------- ダイアにさわる

// たたいた・ドラッグしたあとの反応が終わったら、ふだんの動きにもどる
function playDiaOnce(timeline) {
  diaCelebrating = true;
  dia.play(timeline, { then: () => { diaCelebrating = false; playDiaRoutine(); } });
}

function tapDia() {
  const now = performance.now();
  tapTimes = [...tapTimes.filter((t) => now - t < 3000), now];
  if (tapKind(tapTimes) === "dizzy") {
    tapTimes = [];
    playDiaOnce(dizzyTimeline(diaTraits));
  } else {
    playDiaOnce(pokeTimeline(diaTraits));
  }
}

function drawLadder(canvas, top) {
  const height = Math.max(1, Math.ceil((window.innerHeight - top) / 3));
  if (canvas.height !== height) {
    canvas.width = 48;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    const image = ctx.createImageData(48, height);
    const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    ladderRows(height).forEach((row, y) => {
      for (let x = 0; x < 48; x++) {
        if (row[x] !== ".") image.data.set([...rgb(diaSprite.palette[row[x]]), 255], (y * 48 + x) * 4);
      }
    });
    ctx.putImageData(image, 0, 0);
    canvas.style.width = "144px";
    canvas.style.height = `${height * 3}px`;
  }
  canvas.style.transform = `translate(${diaAct.homeX}px, ${top}px)`;
}

function moveDiaCanvas(x, y) {
  dia.canvas.style.transform = `translate(${x}px, ${y}px)`;
}

function startDrag(event) {
  const rect = $("diaPicture").getBoundingClientRect();
  diaAct = {
    phase: "drag", grabX: event.clientX - rect.left, grabY: event.clientY - rect.top,
    homeX: rect.left, x: rect.left, y: rect.top,
  };
  $("diaStage").append(dia.canvas); // 画面全体の舞台に移して、どこへでも動けるようにする
  moveDiaCanvas(rect.left, rect.top);
  dia.override = null;
  diaCelebrating = true;
  dia.play(dangleTimeline(diaTraits), { loop: true });
}

function dragTo(event) {
  diaAct.x = event.clientX - diaAct.grabX;
  diaAct.y = event.clientY - diaAct.grabY;
  moveDiaCanvas(diaAct.x, diaAct.y);
}

// 放したら、画面の下へ落ちて消え、はしごで元の場所まで登ってくる
function dropDia() {
  const ladder = document.createElement("canvas");
  ladder.hidden = true;
  $("diaStage").prepend(ladder); // はしごはダイアの後ろ
  const began = performance.now();
  const start = diaAct.y;
  diaAct.phase = "drop";
  const frame = (now) => {
    const home = $("diaPicture").getBoundingClientRect();
    diaAct.homeX = home.left;
    const f = dropFrame(diaTraits, now - began, start, window.innerHeight, home.top);
    dia.override = f.state;
    moveDiaCanvas(f.atHome ? home.left : diaAct.x, f.y);
    ladder.hidden = f.ladder === null;
    if (f.ladder !== null) drawLadder(ladder, f.ladder);
    if (f.phase !== "done") {
      requestAnimationFrame(frame);
      return;
    }
    ladder.remove();
    dia.canvas.style.transform = "";
    $("diaPicture").append(dia.canvas);
    dia.override = null;
    diaAct = null;
    playDiaOnce(backTimeline(diaTraits));
  };
  requestAnimationFrame(frame);
}

function setupDiaTouch() {
  const picture = $("diaPicture");
  let press = null;
  picture.addEventListener("pointerdown", (event) => {
    if (!dia || diaAct) return;
    press = { x: event.clientX, y: event.clientY };
    picture.setPointerCapture(event.pointerId);
  });
  picture.addEventListener("pointermove", (event) => {
    if (!press) return;
    if (diaAct?.phase === "drag") {
      dragTo(event);
      return;
    }
    // 少し動かしたらドラッグ。「動きを減らす」の人には、落ちる動きは出さない
    const moved = Math.hypot(event.clientX - press.x, event.clientY - press.y);
    if (moved > 10 && !reduceMotion && !diaAct) {
      startDrag(event);
      dragTo(event);
    }
  });
  const release = () => {
    if (!press) return;
    press = null;
    if (diaAct?.phase === "drag") dropDia();
    else if (!diaAct) tapDia();
  };
  picture.addEventListener("pointerup", release);
  picture.addEventListener("pointercancel", () => {
    press = null;
    if (diaAct?.phase === "drag") dropDia();
  });
}

// ---------------------------------------------------------------- 1つずつの質問

function showStep(next, { focus = true } = {}) {
  const target = Math.max(0, Math.min(QUESTION_KEYS.length - 1, next));
  const direction = target < step ? "from-prev" : "";
  step = target;
  for (const panel of document.querySelectorAll(".step")) {
    const on = Number(panel.dataset.step) === step;
    panel.hidden = !on;
    if (on) {
      panel.classList.toggle("from-prev", direction === "from-prev");
      panel.style.animation = "none";
      void panel.offsetWidth; // 毎回スライドを最初から
      panel.style.animation = "";
    }
  }
  document.querySelectorAll(".step-dots i").forEach((dot, i) => dot.classList.toggle("on", i === step));
  $("stepCount").textContent = `${step + 1} / ${QUESTION_KEYS.length}`;
  $("prevStep").disabled = step === 0;
  const last = step === QUESTION_KEYS.length - 1;
  $("nextStep").hidden = last;
  $("completeButton").hidden = !last;
  if (focus) answers[QUESTION_KEYS[step]].focus({ preventScroll: true });
}

function setupSteps() {
  $("nextStep").addEventListener("click", () => showStep(step + 1));
  $("prevStep").addEventListener("click", () => showStep(step - 1));
  // 左右スワイプ：左へはらうと次、右へはらうと前
  let touch = null;
  $("steps").addEventListener("touchstart", (event) => {
    const t = event.changedTouches[0];
    touch = { x: t.clientX, y: t.clientY };
  }, { passive: true });
  $("steps").addEventListener("touchend", (event) => {
    if (!touch) return;
    const t = event.changedTouches[0];
    const dx = t.clientX - touch.x;
    const dy = t.clientY - touch.y;
    touch = null;
    if (Math.abs(dx) < 50 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
    showStep(step + (dx < 0 ? 1 : -1));
  });
  // キーボード（iPad やパソコンで開いたとき）：Tab で次、Shift+Tab で前
  for (const [index, key] of QUESTION_KEYS.entries()) {
    answers[key].addEventListener("keydown", (event) => {
      if (event.key !== "Tab" || event.isComposing) return;
      if (event.shiftKey && index > 0) {
        event.preventDefault();
        showStep(index - 1);
      } else if (!event.shiftKey && index < QUESTION_KEYS.length - 1) {
        event.preventDefault();
        showStep(index + 1);
      }
    });
  }
}

// ---------------------------------------------------------------- 保存

function setStatus(text) {
  $("saveStatus").textContent = text;
}

function save() {
  const values = currentAnswers();
  try {
    store.saveDiary(entryDate, values);
    setStatus(hasAnswers(values) ? "日記を保存しました。" : "日記は空欄です。入力すると自動保存します。");
    $("saveRetry").hidden = true;
    refreshGrowth();
    refreshHistory();
    return true;
  } catch (error) {
    setStatus(`日記を保存できませんでした。入力内容は画面に残っています。詳細: ${error.message}`);
    $("saveRetry").hidden = false;
    return false;
  }
}

function flushSave() {
  if (saveTimer !== null) {
    clearTimeout(saveTimer);
    saveTimer = null;
    save();
  }
}

function scheduleSave() {
  celebration = null;
  setStatus("入力中です。1秒後に自動保存します。");
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => { saveTimer = null; save(); }, AUTOSAVE_MS);
}

function fillDiary(values) {
  for (const key of QUESTION_KEYS) answers[key].value = values[key] || "";
  setStatus(hasAnswers(values) ? LOADED_DIARY_MESSAGE : EMPTY_DIARY_MESSAGE);
}

function showDate() {
  $("diaryDate").textContent = `今夜のダイアリー　${entryDate}`;
}

function checkDateRollover() {
  const today = todayJst();
  if (today === entryDate) return;
  // 前の日の答えを保存してから日付を切りかえる
  if (saveTimer !== null) clearTimeout(saveTimer);
  saveTimer = null;
  if (!save()) return; // 保存できなければ前の日のまま残し、次の確認で再試行
  entryDate = today;
  showDate();
  celebration = null;
  fillDiary(store.loadDiary(today));
  showStep(0, { focus: false });
  refreshGrowth();
  refreshHistory();
}

function complete(event) {
  event.preventDefault();
  const values = currentAnswers();
  if (!hasAnswers(values)) {
    setStatus("どれか1つの質問に、ひとことだけ答えてみましょう。");
    showStep(0);
    return;
  }
  clearTimeout(saveTimer);
  saveTimer = null;
  if (!save()) return;
  document.activeElement?.blur(); // キーボードを閉じてダイアの反応を見せる
  celebration = completionReaction(personality, todayJst(), analyzeEntry(values));
  showReaction(celebration);
  celebrateDia();
  setStatus("今夜の日記が完了しました。また明日ね。");
  $("diaPanel").scrollIntoView({ behavior: "smooth", block: "start" });
}

// ---------------------------------------------------------------- 過去の日記

function showHistoryEntry(date) {
  selectedHistoryDate = date;
  for (const button of $("historyDates").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.date === date));
  }
  const values = store.loadDiary(date);
  const detail = $("historyDetail");
  detail.textContent = "";
  const title = document.createElement("h2");
  title.textContent = date;
  detail.append(title);
  const sections = [];
  if ((values.oneline || "").trim()) sections.push(["ひとこと（以前のモード）", values.oneline]);
  for (const key of QUESTION_KEYS) sections.push([QUESTION_LABELS[key], values[key] || "（空欄）"]);
  for (const [heading, body] of sections) {
    const h = document.createElement("h3");
    h.textContent = heading;
    const p = document.createElement("p");
    p.textContent = body;
    detail.append(h, p);
  }
}

function refreshHistory() {
  const dates = store.listDates();
  const list = $("historyDates");
  list.textContent = "";
  for (const date of dates) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.date = date;
    button.textContent = date;
    button.addEventListener("click", () => showHistoryEntry(date));
    item.append(button);
    list.append(item);
  }
  if (!dates.length) {
    $("historyStatus").textContent = "まだ保存された日記はありません。日記を書くとここに記録されます。";
    $("historyDetail").textContent = "";
    return;
  }
  $("historyStatus").textContent = `保存した日記：${dates.length}日分`;
  showHistoryEntry(dates.includes(selectedHistoryDate) ? selectedHistoryDate : dates[0]);
}

// ---------------------------------------------------------------- 画面の切りかえ

function showPage(id) {
  for (const page of document.querySelectorAll(".page")) page.hidden = page.id !== id;
  for (const tab of document.querySelectorAll(".tabs button")) {
    if (tab.dataset.page === id) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  }
  window.scrollTo(0, 0);
}

// ---------------------------------------------------------------- 起動

async function loadDiaSprite() {
  try {
    const response = await fetch("dia/sprite.json");
    diaSprite = response.ok ? await response.json() : null;
  } catch {
    diaSprite = null;
  }
  if (!diaSprite) return;
  const canvas = document.createElement("canvas");
  canvas.className = "dia-canvas";
  $("diaPicture").textContent = "";
  $("diaPicture").append(canvas);
  dia = new DiaAnimator(canvas, diaSprite, { still: reduceMotion });
  dia.start();
  setupDiaTouch();
}

async function loadDiaImages() {
  try {
    const response = await fetch("dia/index.json");
    diaImages = response.ok ? await response.json() : [];
  } catch {
    diaImages = [];
  }
}

async function start() {
  reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  showDate();
  setupSteps();
  showStep(0, { focus: false });
  fillDiary(store.loadDiary(entryDate));
  for (const editor of Object.values(answers)) editor.addEventListener("input", scheduleSave);
  $("diaryForm").addEventListener("submit", complete);
  $("saveRetry").addEventListener("click", save);
  for (const tab of document.querySelectorAll(".tabs button")) {
    tab.addEventListener("click", () => { flushSave(); showPage(tab.dataset.page); });
  }
  // アプリを閉じる・切りかえるときに、最後の入力も必ず保存する
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") flushSave();
    else checkDateRollover();
  });
  window.addEventListener("pagehide", flushSave);
  setInterval(checkDateRollover, 30_000);

  await loadDiaSprite();
  refreshGrowth();
  refreshHistory();
  if (!dia) await loadDiaImages();
  refreshDia();

  // iPhone に「この日記を消さないで」とお願いする（対応している場合だけ）
  navigator.storage?.persist?.().catch(() => {});
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  }
}

start();
