"""育つ日記：気持ちの地図から、色・デザイン・ダイアの性格を計算する。

md/作り方.md 6.2〜6.3 の実装。決まった種類から選ぶのではなく、気持ちの割合
（連続した数値）からその都度計算するので、割合が少し違えば見た目も性格も変わる。
画面（Qt）にも DB にも依存しない純粋な計算にして、テストしやすくしている。
"""

import colorsys
import hashlib
import math
from dataclasses import dataclass
from datetime import date

from services.emotions import BY_KEY, EMOTIONS, EMOTION_KEYS, analyze_entry, empty_scores

# 古い日記の影響を少しずつ薄める半減期（日）。最近の自分も反映されるようにする。
HALF_LIFE_DAYS = 30
# この日数ぶん日記がたまると「育ちきった」色になる。それまではデフォルトから少しずつ色づく。
DAYS_TO_GROW = 14
# まだ何も育っていないときの色（青みのある落ち着いたグレー）
DEFAULT_HUE = 210.0


@dataclass(frozen=True)
class EmotionMap:
    """その人の気持ちの地図。shares は合計1の割合、growth は育ち具合（0〜1）。"""
    shares: dict[str, float]
    growth: float
    days: int

    def ranked(self) -> list[tuple[str, float]]:
        return sorted(
            ((key, share) for key, share in self.shares.items() if share > 0),
            key=lambda item: item[1], reverse=True,
        )

    def share(self, *keys: str) -> float:
        return sum(self.shares.get(key, 0.0) for key in keys)

    def signature(self) -> str:
        """気持ちの地図を短い文字列にしたもの。せりふの組み合わせを選ぶ種に使う。"""
        raw = ",".join(f"{key}:{self.shares[key]:.3f}" for key in EMOTION_KEYS)
        return hashlib.sha256(raw.encode()).hexdigest()


def build_map(entries: dict[str, dict[str, str]], today: date) -> EmotionMap:
    """日付 → 日記 の辞書から、気持ちの地図を作る。新しい日記ほど重く数える。"""
    totals = empty_scores()
    days = 0
    for entry_date, entry in entries.items():
        scores = analyze_entry(entry)
        if not any(scores.values()):
            continue
        days += 1
        age = max(0, (today - date.fromisoformat(entry_date)).days)
        weight = 0.5 ** (age / HALF_LIFE_DAYS)
        for key, value in scores.items():
            totals[key] += value * weight
    total = sum(totals.values())
    shares = {key: (value / total if total else 0.0) for key, value in totals.items()}
    return EmotionMap(shares=shares, growth=min(1.0, days / DAYS_TO_GROW), days=days)


# ---------------------------------------------------------------- 色

def _hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(max(0.0, min(1.0, c)) * 255):02x}" for c in rgb)


def _from_hls(hue: float, lightness: float, saturation: float) -> str:
    return _hex(colorsys.hls_to_rgb((hue % 360) / 360, lightness, saturation))


def _luminance(hex_color: str) -> float:
    def channel(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a: str, b: str) -> float:
    """2色の明るさの差（WCAG のコントラスト比、1〜21）。"""
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _mixed_hue(emotion_map: EmotionMap) -> tuple[float, float]:
    """気持ちの色相を割合で混ぜる。戻り値は（色相, まとまり具合0〜1）。"""
    x = y = 0.0
    for emotion in EMOTIONS:
        share = emotion_map.shares.get(emotion.key, 0.0)
        x += share * math.cos(math.radians(emotion.hue))
        y += share * math.sin(math.radians(emotion.hue))
    if x == 0 and y == 0:
        return DEFAULT_HUE, 0.0
    return math.degrees(math.atan2(y, x)) % 360, min(1.0, math.hypot(x, y))


def _blend_hue(start: float, end: float, amount: float) -> float:
    diff = ((end - start + 180) % 360) - 180
    return (start + diff * amount) % 360


def _darken_until_readable(hue: float, saturation: float, lightness: float, text: str) -> str:
    """ボタンの色を、白い文字が読める（コントラスト4.5以上）まで暗くする。"""
    while lightness > 0.05:
        color = _from_hls(hue, lightness, saturation)
        if contrast(color, text) >= 4.5:
            return color
        lightness -= 0.02
    return _from_hls(hue, 0.05, saturation)


def drop_color(entry: dict[str, str]) -> str:
    """その日の日記1つ分の「滴の色」。その日に出てきた気持ちの色を混ぜる（気持ちがなければ空色）。"""
    scores = analyze_entry(entry)
    total = sum(scores.values())
    if not total:
        return _from_hls(DEFAULT_HUE, 0.66, 0.30)
    shares = {key: value / total for key, value in scores.items()}
    hue, unity = _mixed_hue(EmotionMap(shares=shares, growth=1.0, days=1))
    return _from_hls(hue, 0.62, 0.35 + 0.4 * unity)


def pool_colors(entries: dict[str, dict[str, str]]) -> list[str]:
    """日記の滴の色を、古い日付から順に並べる（画面の下の滴だまりに使う）。"""
    return [drop_color(entries[day]) for day in sorted(entries)]


@dataclass(frozen=True)
class Theme:
    primary: str        # ボタンなどのメインの色
    accent: str         # 2番目に多い気持ちの色（枠線・強調）
    hover: str          # ボタンにマウスを乗せたときの色（白い文字が読める濃さ）
    background: str     # 画面の背景（グラデーションの始まり）
    background_end: str # 背景のグラデーションの終わり
    panel: str          # ダイアの吹き出しなどの面
    text: str
    radius: int         # 角の丸さ（px）
    padding: int        # 余白（px）
    border: int         # 枠線の太さ（px）
    bold: bool          # 文字を太くするか
    gradient_angle: int # 背景グラデーションの向き（度）


def make_theme(emotion_map: EmotionMap) -> Theme:
    growth = emotion_map.growth
    mixed, unity = _mixed_hue(emotion_map)
    hue = _blend_hue(DEFAULT_HUE, mixed, growth)
    positive = emotion_map.share(*(e.key for e in EMOTIONS if e.positive))
    ranked = emotion_map.ranked()
    accent_hue = BY_KEY[ranked[1][0]].hue if len(ranked) > 1 else hue
    accent_hue = _blend_hue(DEFAULT_HUE, accent_hue, growth)

    # 気持ちがまとまっているほど、前向きなほど鮮やかに。まだ育っていない間は控えめ。
    saturation = 0.12 + growth * (0.25 + 0.25 * unity + 0.2 * positive)
    text = "#1f1f24"
    background = _from_hls(hue, 0.955 - 0.02 * (1 - positive) * growth, saturation * 0.8)
    background_end = _from_hls(
        _blend_hue(hue, accent_hue, 0.6), 0.93, saturation * 0.7
    )
    panel = _from_hls(hue, 0.985, saturation * 0.5)
    primary = _darken_until_readable(hue, min(0.85, saturation + 0.15), 0.5, "#ffffff")
    accent = _from_hls(accent_hue, 0.62, min(0.8, saturation + 0.2))
    hover = _darken_until_readable(accent_hue, min(0.85, saturation + 0.15), 0.45, "#ffffff")

    # デザインのつまみ。やわらかい気持ちほど丸く、ゆとりのある気持ちほど余白を広く。
    softness = emotion_map.share("relief", "gratitude", "tired") * growth
    energy = emotion_map.share("joy", "excitement", "irritation") * growth
    tension = emotion_map.share("frustration", "anxiety", "irritation") * growth
    return Theme(
        primary=primary,
        accent=accent,
        hover=hover,
        background=background,
        background_end=background_end,
        panel=panel,
        text=text,
        radius=round(4 + 16 * softness),
        padding=round(6 + 10 * (softness + (1 - tension)) / 2),
        border=1 + round(2 * tension),
        bold=energy > 0.45,
        gradient_angle=round(hue) % 360,
    )


def stylesheet(theme: Theme) -> str:
    """Qt のスタイルシート。どんな色になっても文字が読めるよう、文字色は固定の濃い色。"""
    angle = math.radians(theme.gradient_angle)
    x2, y2 = 0.5 + 0.5 * math.cos(angle), 0.5 + 0.5 * math.sin(angle)
    x1, y1 = 1 - x2, 1 - y2
    weight = "bold" if theme.bold else "normal"
    return f"""
QMainWindow, QTabWidget > QWidget {{
    background: qlineargradient(x1:{x1:.2f}, y1:{y1:.2f}, x2:{x2:.2f}, y2:{y2:.2f},
        stop:0 {theme.background}, stop:1 {theme.background_end});
    color: {theme.text};
}}
QLabel {{ color: {theme.text}; background: transparent; }}
QTextEdit, QListWidget {{
    background: #ffffff; color: {theme.text};
    border: {theme.border}px solid {theme.accent}; border-radius: {theme.radius}px;
    padding: {theme.padding // 2}px;
}}
QPushButton {{
    background: {theme.primary}; color: #ffffff; font-weight: {weight};
    border: none; border-radius: {theme.radius}px; padding: {theme.padding}px {theme.padding * 2}px;
}}
QPushButton:hover {{ background: {theme.hover}; }}
QFrame#diaryCard {{
    background: {theme.panel}; border: {theme.border + 1}px solid {theme.accent};
    border-radius: {theme.radius + 8}px;
}}
QLabel#diaMessage {{ font-size: 14px; }}
QTabBar::tab {{
    background: {theme.panel}; color: {theme.text}; padding: 6px 14px;
    border: 1px solid {theme.accent}; border-top-left-radius: {theme.radius}px;
    border-top-right-radius: {theme.radius}px;
}}
QTabBar::tab:selected {{ background: {theme.primary}; color: #ffffff; }}
QLabel#growthSummary {{ font-weight: {weight}; }}
QLabel#stepCount {{ color: {theme.primary}; font-weight: bold; }}
QLabel#stepQuestion {{ font-weight: bold; font-size: 16px; }}
QLabel#stepHint {{ font-size: 11px; }}
QPushButton:disabled {{ background: {theme.panel}; color: #8a8a96; border: 1px solid {theme.accent}; }}
"""


def see_through_stylesheet(theme: Theme) -> str:
    """「これで完了」の虹色のしずくが後ろを落ちている間だけ足す、記入欄を少し透けさせる指定。"""
    panel = theme.panel.lstrip("#")
    r, g, b = (int(panel[i:i + 2], 16) for i in (0, 2, 4))
    return f"""
QFrame#diaryCard {{ background: rgba({r}, {g}, {b}, 90); }}
QFrame#diaryCard QTextEdit {{ background: rgba(255, 255, 255, 77); }}
"""


# ---------------------------------------------------------------- ダイアの性格

@dataclass(frozen=True)
class Personality:
    energy: float      # 元気さ（0〜1）
    warmth: float      # おだやかさ・ていねいさ
    support: float     # 寄り添い度（くやしい・不安・つかれた が多いほど高い）
    seed: int          # せりふの部品を選ぶ種（気持ちの地図ごとに違う）

    def describe(self) -> str:
        traits = []
        if self.energy >= 0.4:
            traits.append("元気いっぱい")
        if self.warmth >= 0.3:
            traits.append("おだやかでていねい")
        if self.support >= 0.4:
            traits.append("そっと寄り添う")
        return "・".join(traits) if traits else "まだ育ちはじめ"


def make_personality(emotion_map: EmotionMap) -> Personality:
    growth = emotion_map.growth
    return Personality(
        energy=emotion_map.share("joy", "excitement", "irritation") * growth,
        warmth=emotion_map.share("gratitude", "relief") * growth,
        support=emotion_map.share("frustration", "anxiety", "tired") * growth,
        seed=int(emotion_map.signature()[:8], 16),
    )


# せりふの部品。性格のつまみで候補が決まり、種と日付で組み合わせが変わる。
_PRAISE = {
    "energy": ("やったね！", "今日もナイス！", "すごいすごい！", "いいね、その調子！"),
    "warmth": ("今日もおつかれさまでした。", "ていねいに書いてくれてありがとう。",
               "ゆっくり書けたね。", "今日のきみを受け取りました。"),
    "support": ("書いてくれてうれしいよ。", "今日もよくがんばったね。",
                "うまくいかない日も、ちゃんと残せたね。", "ここまで来たきみ、えらいよ。"),
    "plain": ("書けたね！", "おつかれさま！", "今日の記録、受け取ったよ。"),
}
_ENDING = {
    "energy": ("また明日も会おうね！", "明日もいっしょに行こう！", "ダイア、踊っちゃう！"),
    "warmth": ("また明日の夜にお待ちしています。", "どうぞゆっくり休んでくださいね。",
               "明日もおだやかな一日になりますように。"),
    "support": ("無理しないで、ゆっくり休んでね。", "明日はきっと少し軽くなるよ。",
                "ダイアはいつでもここにいるよ。"),
    "plain": ("また明日の夜ね。", "ゆっくり休んでね。"),
}
_WAITING = {
    "energy": "今夜の3つの質問、待ってたよ！ さくっといこう！",
    "warmth": "今夜も3つの質問、ゆっくりで大丈夫ですよ。",
    "support": "今日はどうだった？ ひとことだけでも聞かせてね。",
    "plain": "今夜の3つの質問、待ってるね。30秒でいいよ。",
}


def _strongest(personality: Personality) -> str:
    traits = {
        "energy": personality.energy,
        "warmth": personality.warmth,
        "support": personality.support,
    }
    key = max(traits, key=lambda k: traits[k])
    return key if traits[key] >= 0.2 else "plain"


def _pick(options: tuple[str, ...], seed: int, salt: str) -> str:
    digest = hashlib.sha256(f"{seed}:{salt}".encode()).digest()
    return options[digest[0] % len(options)]


def waiting_message(personality: Personality) -> str:
    return _WAITING[_strongest(personality)]


def completion_message(
    personality: Personality, today: date, today_scores: dict[str, float] | None = None
) -> str:
    """「これで完了」のせりふ。性格（つまみ）×種×日付で、部品の組み合わせが変わる。"""
    trait = _strongest(personality)
    salt = today.isoformat()
    parts = [_pick(_PRAISE[trait], personality.seed, salt + "praise")]
    if today_scores and any(today_scores.values()):
        key = max(today_scores, key=lambda k: today_scores[k])
        parts.append(f"今日は「{BY_KEY[key].label}」が多めだったね。")
    parts.append(_pick(_ENDING[trait], personality.seed, salt + "ending"))
    return "".join(parts)
