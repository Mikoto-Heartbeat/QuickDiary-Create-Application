"""「これで完了」のときの演出と、たまっていく日記の滴の計算。

iPhone 版 web/logic/pulse.js と同じ計算（tests/test_pulse.py で一致を確かめる）。
画面（Qt）に依存しない純粋な計算にしている。

順番（12/16 みこと決定）：
1. ぽわん：画面の真ん中に、大きなしずくがふくらんで現れる（appear）
2. きらきら：しずくが虹色に光りながら、いちばん奥（記入欄やダイアの後ろ）を落ちていく（rainbow_stops / glow）
3. ぽちゃん：画面の下の「滴だまり」に着地。残る色はその日の気持ちの色
4. ドクン：着地の瞬間に1回だけ、画面の色が鼓動のように広がって戻る（heartbeat）。色も気持ちの色
滴だまり：日記の数だけ、画面の下にうっすらたまって残る（pool_ratio / pool_stops / pool_wave）
"""

import math

# ドクン（着地の瞬間に1回だけ）
BEATS = ((0, 1.0),)              # （着地から始まる時刻ミリ秒, 強さ）
BEAT_PEAK_MS = 110               # 広がりきるまで
BEAT_FADE_MS = 420               # 戻るまで
BEAT_ALPHA = 0.45                # いちばん強いときの色の濃さ
BEAT_MIN_RADIUS = 0.25           # 広がりの大きさ（画面の対角線に対する割合）
BEAT_MAX_RADIUS = 1.0

APPEAR_MS = 360                  # 真ん中でしずくがふくらむまで
DROP_GRAVITY = 0.0011            # px / ミリ秒²（大きなしずくなので、前よりゆっくり。虹色が見えるように）
DROP_RADIUS = 30                 # しずくの丸い部分の半径（px）。前の 12 から大きく
SPLASH_MS = 700                  # 滴だまりに落ちてから、波がおさまるまで

RAINBOW_DEG_PER_MS = 0.45        # 虹色がめぐる速さ（色相の度 / ミリ秒）
RAINBOW_STOPS = 6                # しずくの中に並べる色の数
RAINBOW_SATURATION = 0.9
RAINBOW_LIGHTNESS = 0.64
GLOW_MS = 260                    # きらきら光る間隔

POOL_ALPHA = 0.38                # 滴だまりの濃さ（うっすら）
POOL_MIN = 0.10                  # 日記が1日分のときの高さ（画面の高さに対する割合）
POOL_MAX = 0.30                  # どれだけ書いても、ここまで
POOL_HALF_DAYS = 30              # この日数で、最大までの残りの半分だけ高くなる
WAVE_PX = 3.0                    # ふだんの波の高さ（px）
SPLASH_WAVE_PX = 9.0             # 滴が落ちた直後の波の高さ（px）


def _js_round(value: float) -> int:
    return math.floor(value + 0.5)


def heartbeat(t: float) -> float:
    """着地から t ミリ秒目の鼓動の強さ（0〜1）。着地の前（t < 0）は 0。"""
    strength = 0.0
    for start, power in BEATS:
        d = t - start
        if d < 0:
            continue
        if d < BEAT_PEAK_MS:
            level = math.sin(d / BEAT_PEAK_MS * math.pi / 2)
        else:
            level = max(0.0, 1 - (d - BEAT_PEAK_MS) / BEAT_FADE_MS) ** 2
        strength = max(strength, level * power)
    return strength


def beat_radius(strength: float) -> float:
    """鼓動の色の広がり（画面の対角線に対する割合）。"""
    return BEAT_MIN_RADIUS + (BEAT_MAX_RADIUS - BEAT_MIN_RADIUS) * strength


def appear(t: float) -> float:
    """しずくの大きさ（0〜1、少しだけ大きくなりすぎてから戻る「ぽわん」）。"""
    if t >= APPEAR_MS:
        return 1.0
    p = max(t, 0) / APPEAR_MS - 1
    return 1 + 2.70158 * p ** 3 + 1.70158 * p ** 2


def _hsl_hex(hue: float, saturation: float, lightness: float) -> str:
    """色相（度）・あざやかさ・明るさ から #rrggbb。iPhone 版と同じ丸め方。"""
    c = (1 - abs(2 * lightness - 1)) * saturation
    h = (hue % 360) / 60
    x = c * (1 - abs(h % 2 - 1))
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][min(int(h), 5)]
    m = lightness - c / 2
    return "#" + "".join(f"{_js_round((v + m) * 255):02x}" for v in (r, g, b))


def rainbow_hue(t: float) -> float:
    """t ミリ秒目の、しずくのいちばん上の色相（度）。時間とともにめぐる。"""
    return (t * RAINBOW_DEG_PER_MS) % 360


def rainbow_stops(t: float) -> list[tuple[float, str]]:
    """t ミリ秒目のしずくの虹色（斜めのグラデーション：位置 0〜1 と色）。"""
    base = rainbow_hue(t)
    n = RAINBOW_STOPS
    return [
        (i / (n - 1), _hsl_hex(base + 300 * i / (n - 1), RAINBOW_SATURATION, RAINBOW_LIGHTNESS))
        for i in range(n)
    ]


def glow(t: float) -> float:
    """しずくのまわりの光の強さ（0.5〜1）。きらきらと明るくなったり暗くなったりする。"""
    return 0.75 + 0.25 * math.sin(2 * math.pi * t / GLOW_MS)


def completion_frame(t: float, drop_from: float, drop_to: float, still: bool = False) -> dict:
    """「これで完了」から t ミリ秒目の演出。

    drop_from：しずくが現れる高さ（画面の真ん中）、drop_to：滴だまりの水面の高さ（どちらも画面の px）。
    drop：しずくの中心の高さ（出ていないときは None）/ scale：しずくの大きさ 0〜1 /
    hue：虹色の色相 / glow：光の強さ / beat：鼓動の強さ（着地の瞬間から）/
    splash：着地してからの進み具合 0〜1（着地の前は None）/ fill：水面が新しい高さまで上がった割合 0〜1 /
    done：演出がすべて終わったか。
    still=True（「視差効果を減らす」）：しずくは落とさず、ドクンを1回だけ。滴だまりはすぐ新しい高さ。
    """
    beats_end = BEATS[-1][0] + BEAT_PEAK_MS + BEAT_FADE_MS
    if still:
        return {"drop": None, "scale": 0.0, "hue": 0.0, "glow": 0.0, "beat": heartbeat(t),
                "splash": None, "fill": 1.0, "done": t >= beats_end}
    distance = max(drop_to - drop_from, 0)
    fall_ms = math.sqrt(2 * distance / DROP_GRAVITY)
    impact = APPEAR_MS + fall_ms
    drop = None
    splash = None
    fill = 0.0
    if t < impact:
        d = max(t - APPEAR_MS, 0)
        drop = _js_round(drop_from + DROP_GRAVITY * d * d / 2)
    else:
        splash = min(1.0, (t - impact) / SPLASH_MS)
        fill = 1 - (1 - splash) ** 3
    done = t >= impact + max(SPLASH_MS, beats_end)
    return {
        "drop": drop,
        "scale": appear(t) if drop is not None else 0.0,
        "hue": rainbow_hue(t),
        "glow": glow(t),
        "beat": heartbeat(t - impact),
        "splash": splash,
        "fill": fill,
        "done": done,
    }


def pool_ratio(count: int) -> float:
    """日記 count 日分の滴だまりの高さ（画面の高さに対する割合）。0日なら 0。"""
    if count <= 0:
        return 0.0
    return POOL_MIN + (POOL_MAX - POOL_MIN) * (1 - 0.5 ** ((count - 1) / POOL_HALF_DAYS))


def pool_stops(colors: list[str]) -> list[tuple[float, str]]:
    """滴だまりの色の重なり（上=0 〜 下=1）。古い日記ほど下、新しい日記ほど水面の近く。"""
    n = len(colors)
    return [((n - 1 - i + 0.5) / n, color) for i, color in enumerate(colors)]


def pool_wave(x: float, splash: float | None = None) -> float:
    """水面の波（px）。x は画面の幅に対する位置 0〜1。滴が落ちた直後は大きくゆれる。"""
    if splash is None:
        amplitude, phase = WAVE_PX, 0.0
    else:
        amplitude = WAVE_PX + (SPLASH_WAVE_PX - WAVE_PX) * (1 - splash) ** 2
        phase = splash * 1.5
    return amplitude * (
        0.6 * math.sin(2 * math.pi * (1.3 * x + phase))
        + 0.4 * math.sin(2 * math.pi * (3.1 * x + 0.37 + 1.7 * phase))
    )


def ripple(splash: float) -> tuple[float, float]:
    """滴が落ちたところに広がる輪（横の半径 px, 濃さ 0〜1）。"""
    return 12 + 90 * (1 - (1 - splash) ** 2), (1 - splash) * 0.6
