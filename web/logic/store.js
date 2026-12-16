// 日記の保存場所：この iPhone（ブラウザ）の中だけ。外のサーバーには送らない。
// Mac 版の SQLite と同じ形（日付ごとに good / improve / tomorrow / oneline）で持つ。

const KEY = "quickdiaries.entries.v1";
const FIELDS = ["oneline", "good", "improve", "tomorrow"];

function blank() {
  return { oneline: "", good: "", improve: "", tomorrow: "" };
}

function hasText(entry) {
  return FIELDS.some((field) => (entry[field] || "").trim());
}

export function createStore(storage = globalThis.localStorage) {
  function readAll() {
    const raw = storage.getItem(KEY);
    return raw ? JSON.parse(raw) : {};
  }

  function writeAll(entries) {
    storage.setItem(KEY, JSON.stringify(entries));
  }

  return {
    loadDiary(date) {
      return { ...blank(), ...(readAll()[date] || {}) };
    },

    // 3つの質問の答えを保存する。以前のひとことは残す。全部空になった日は消す。
    saveDiary(date, { good, improve, tomorrow }) {
      const entries = readAll();
      const oneline = (entries[date] && entries[date].oneline) || "";
      const entry = { oneline, good, improve, tomorrow, updated_at: new Date().toISOString() };
      if (hasText(entry)) entries[date] = entry;
      else delete entries[date];
      writeAll(entries);
    },

    listDates() {
      const entries = readAll();
      return Object.keys(entries).filter((d) => hasText(entries[d])).sort().reverse();
    },

    // 育つ日記の計算用。古い日付から順に返す（Mac 版と足し算の順番をそろえる）
    loadAll() {
      const entries = readAll();
      const result = {};
      for (const date of Object.keys(entries).sort()) {
        if (!hasText(entries[date])) continue;
        result[date] = Object.fromEntries(FIELDS.map((f) => [f, entries[date][f] || ""]));
      }
      return result;
    },
  };
}
