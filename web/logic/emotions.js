// 日記から気持ちを読み取る（services/emotions.py を JavaScript に移したもの）。
// 日記の文章はどこにも送らず、この辞書と照らし合わせて数えるだけ。
// Mac 版と同じ結果になるよう、tests/test_web_parity.py で突き合わせている。

export const EMOTIONS = [
  { key: "joy", label: "うれしい", hue: 48, positive: true },
  { key: "relief", label: "ほっとする", hue: 150, positive: true },
  { key: "excitement", label: "わくわく", hue: 22, positive: true },
  { key: "gratitude", label: "感謝", hue: 335, positive: true },
  { key: "frustration", label: "くやしい", hue: 275, positive: false },
  { key: "anxiety", label: "不安", hue: 215, positive: false },
  { key: "tired", label: "つかれた", hue: 185, positive: false },
  { key: "irritation", label: "いらいら", hue: 0, positive: false },
];
export const EMOTION_KEYS = EMOTIONS.map((e) => e.key);
export const BY_KEY = Object.fromEntries(EMOTIONS.map((e) => [e.key, e]));

export const LEXICON = {
  joy: [
    "うれし", "嬉し", "たのし", "楽し", "よかった", "良かった", "できた", "出来た",
    "達成", "やった", "成功", "笑", "最高", "幸せ", "しあわせ", "褒め", "ほめ",
    "おいし", "美味し", "合格", "勝っ", "きれい", "綺麗", "好き",
  ],
  relief: [
    "ほっと", "ホッと", "安心", "落ち着", "おちつ", "ゆっくり", "のんびり", "癒", "いやされ",
    "休め", "ひと息", "一息", "無事", "穏やか", "おだやか", "リラックス",
  ],
  excitement: [
    "わくわく", "ワクワク", "楽しみ", "たのしみ", "やりたい", "挑戦", "ちょうせん",
    "はじめて", "初めて", "新しい", "あたらしい", "ドキドキ", "どきどき", "がんばる",
    "頑張る", "目標", "いってみたい", "行ってみたい", "やってみ",
  ],
  gratitude: [
    "ありがと", "感謝", "おかげ", "助かっ", "たすかっ", "助けて", "優し", "やさし",
    "支え", "もらった", "くれた",
  ],
  frustration: [
    "くやし", "悔し", "惜し", "おしかった", "あと少し", "あとちょっと", "ぎりぎり",
    "間に合わ", "できなかった", "出来なかった", "失敗", "ミス", "負け", "うまくいかな",
    "上手くいかな", "反省", "忘れ",
  ],
  anxiety: [
    "不安", "ふあん", "心配", "しんぱい", "こわ", "怖", "緊張", "きんちょう",
    "大丈夫かな", "どうしよう", "迷", "まよ", "焦", "あせ",
  ],
  tired: [
    "つかれ", "疲れ", "ねむ", "眠", "だる", "しんど", "くたくた", "へとへと",
    "寝不足", "ぐったり", "体調", "頭痛",
  ],
  irritation: [
    "いらいら", "イライラ", "むかつ", "ムカつ", "腹が立", "腹立", "うるさ", "めんどう",
    "面倒", "めんどくさ", "最悪", "ストレス", "怒",
  ],
};

export const QUESTION_HINTS = {
  good: { joy: 0.4 },
  improve: { frustration: 0.4 },
  tomorrow: { excitement: 0.4 },
};

export function emptyScores() {
  return Object.fromEntries(EMOTION_KEYS.map((k) => [k, 0]));
}

// Python の str.count と同じ「重ならない数え方」
function countWord(text, word) {
  return text.split(word).length - 1;
}

export function analyzeText(text) {
  const scores = emptyScores();
  if (!text.trim()) return scores;
  for (const [key, words] of Object.entries(LEXICON)) {
    scores[key] += words.reduce((sum, w) => sum + countWord(text, w), 0);
  }
  return scores;
}

export function analyzeEntry(entry) {
  const scores = emptyScores();
  for (const field of ["good", "improve", "tomorrow", "oneline"]) {
    const text = entry[field] || "";
    if (!text.trim()) continue;
    for (const [key, value] of Object.entries(analyzeText(text))) scores[key] += value;
    for (const [key, value] of Object.entries(QUESTION_HINTS[field] || {})) scores[key] += value;
  }
  return scores;
}

// Python の max(dict, key=...) と同じく、同点なら先に出てきた方を選ぶ
export function maxKey(scores) {
  let best = null;
  for (const key of Object.keys(scores)) {
    if (best === null || scores[key] > scores[best]) best = key;
  }
  return best;
}

export function topEmotion(scores) {
  const key = maxKey(scores);
  if (key === null || scores[key] <= 0) return null;
  return BY_KEY[key];
}
