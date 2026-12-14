"""日記から気持ちを読み取る（端末の中だけで完結する「気持ちの辞書」方式）。

md/作り方.md 6.1 の案A。日記の文章はどこにも送らず、アプリに同梱した辞書と
照らし合わせて、気持ちごとの点数を数えるだけにする。画面（Qt）にも DB にも依存しない。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Emotion:
    key: str
    label: str
    hue: float        # 色相（0〜360）。育つ日記の色づけに使う
    positive: bool    # 前向きな気持ちか（明るさ・鮮やかさに使う）


# 最初の8つ。あとから増やせるように、ここに足すだけで全体に反映される。
EMOTIONS: tuple[Emotion, ...] = (
    Emotion("joy", "うれしい", 48, True),
    Emotion("relief", "ほっとする", 150, True),
    Emotion("excitement", "わくわく", 22, True),
    Emotion("gratitude", "感謝", 335, True),
    Emotion("frustration", "くやしい", 275, False),
    Emotion("anxiety", "不安", 215, False),
    Emotion("tired", "つかれた", 185, False),
    Emotion("irritation", "いらいら", 0, False),
)
EMOTION_KEYS = tuple(emotion.key for emotion in EMOTIONS)
BY_KEY = {emotion.key: emotion for emotion in EMOTIONS}

# 言葉 → 気持ち。日記に含まれていれば、その気持ちに1点。
# ひらがな・漢字・カタカナのゆれは、よく使う形をいくつか並べて吸収する。
LEXICON: dict[str, tuple[str, ...]] = {
    "joy": (
        "うれし", "嬉し", "たのし", "楽し", "よかった", "良かった", "できた", "出来た",
        "達成", "やった", "成功", "笑", "最高", "幸せ", "しあわせ", "褒め", "ほめ",
        "おいし", "美味し", "合格", "勝っ", "きれい", "綺麗", "好き",
    ),
    "relief": (
        "ほっと", "ホッと", "安心", "落ち着", "おちつ", "ゆっくり", "のんびり", "癒", "いやされ",
        "休め", "ひと息", "一息", "無事", "穏やか", "おだやか", "リラックス",
    ),
    "excitement": (
        "わくわく", "ワクワク", "楽しみ", "たのしみ", "やりたい", "挑戦", "ちょうせん",
        "はじめて", "初めて", "新しい", "あたらしい", "ドキドキ", "どきどき", "がんばる",
        "頑張る", "目標", "いってみたい", "行ってみたい", "やってみ",
    ),
    "gratitude": (
        "ありがと", "感謝", "おかげ", "助かっ", "たすかっ", "助けて", "優し", "やさし",
        "支え", "もらった", "くれた",
    ),
    "frustration": (
        "くやし", "悔し", "惜し", "おしかった", "あと少し", "あとちょっと", "ぎりぎり",
        "間に合わ", "できなかった", "出来なかった", "失敗", "ミス", "負け", "うまくいかな",
        "上手くいかな", "反省", "忘れ",
    ),
    "anxiety": (
        "不安", "ふあん", "心配", "しんぱい", "こわ", "怖", "緊張", "きんちょう",
        "大丈夫かな", "どうしよう", "迷", "まよ", "焦", "あせ",
    ),
    "tired": (
        "つかれ", "疲れ", "ねむ", "眠", "だる", "しんど", "くたくた", "へとへと",
        "寝不足", "ぐったり", "体調", "頭痛",
    ),
    "irritation": (
        "いらいら", "イライラ", "むかつ", "ムカつ", "腹が立", "腹立", "うるさ", "めんどう",
        "面倒", "めんどくさ", "最悪", "ストレス", "怒",
    ),
}

# 質問ごとのヒント（md/作り方.md 6.1）。答えがある質問には、辞書で拾えなくても
# 出やすい気持ちを少しだけ足す。辞書の1点より小さくして、言葉の方を優先する。
QUESTION_HINTS: dict[str, dict[str, float]] = {
    "good": {"joy": 0.4},           # 達成したこと
    "improve": {"frustration": 0.4},  # 惜しかったこと
    "tomorrow": {"excitement": 0.4},  # 明日やりたいこと
}


def empty_scores() -> dict[str, float]:
    return {key: 0.0 for key in EMOTION_KEYS}


def analyze_text(text: str) -> dict[str, float]:
    """1つの文章に出てくる気持ちを数える。同じ言葉の繰り返しも数える。"""
    scores = empty_scores()
    if not text.strip():
        return scores
    for key, words in LEXICON.items():
        scores[key] += float(sum(text.count(word) for word in words))
    return scores


def analyze_entry(entry: dict[str, str]) -> dict[str, float]:
    """1日分の日記（3つの質問＋以前のひとこと）から、気持ちの点数を出す。"""
    scores = empty_scores()
    for field in ("good", "improve", "tomorrow", "oneline"):
        text = entry.get(field, "") or ""
        if not text.strip():
            continue
        for key, value in analyze_text(text).items():
            scores[key] += value
        for key, value in QUESTION_HINTS.get(field, {}).items():
            scores[key] += value
    return scores


def top_emotion(scores: dict[str, float]) -> Emotion | None:
    key = max(scores, key=lambda k: scores[k], default=None)
    if key is None or scores[key] <= 0:
        return None
    return BY_KEY[key]
