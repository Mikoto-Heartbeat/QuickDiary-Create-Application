// iPhone 版（ホーム画面に追加する Web アプリ）の画面。
// 中身の計算は web/logic/（Mac 版の services/ と同じ計算）を使い、
// 日記はこの端末のブラウザの中（localStorage）だけに保存する。

import { BY_KEY, analyzeEntry } from "./logic/emotions.js";
import { buildMap, describePersonality, makePersonality, makeTheme } from "./logic/growth.js";
import { pyFixed } from "./logic/pynum.js";
import { completionReaction, reactionFor } from "./logic/dia.js";
import { DiaAnimator, joyTimeline, routine } from "./logic/dia-sprite.js";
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
    if (reaction.state !== diaMode && !diaCelebrating) {
      diaMode = reaction.state;
      playDiaRoutine();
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
  refreshGrowth();
  refreshHistory();
}

function complete(event) {
  event.preventDefault();
  const values = currentAnswers();
  if (!hasAnswers(values)) {
    setStatus("どれか1つの質問に、ひとことだけ答えてみましょう。");
    answers.good.focus();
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
  const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  dia = new DiaAnimator(canvas, diaSprite, { still });
  dia.start();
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
  showDate();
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
