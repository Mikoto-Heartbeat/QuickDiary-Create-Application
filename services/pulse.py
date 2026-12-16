"""「これで完了」のときの演出と、たまっていく日記の滴の計算。

iPhone 版 web/logic/pulse.js と同じ計算（tests/test_pulse.py で一致を確かめる）。
画面（Qt）に依存しない純粋な計算にしている。

1. ドクン、ドクン：画面の色が心臓の鼓動のように2回、ふわっと広がって戻る（heartbeat）
2. ぽちゃん：今夜の日記の色の滴が1つ落ちて、画面の下の「滴だまり」に加わる（completion_frame）
3. 滴だまり：日記の数だけ、画面の下にうっすらたまって残る（pool_ratio / pool_stops / pool_wave）
"""

import math

# ドクン（1回目）とドクン（2回目）。心臓の音のように、2回目は少し弱く、すぐあと。
BEATS = ((0, 1.0), (330, 0.8))   # （始まる時刻ミリ秒, 強さ）
BEAT_PEAK_MS = 110               # 広がりきるまで
BEAT_FADE_MS = 420               # 戻るまで
BEAT_ALPHA = 0.45                # いちばん強いときの色の濃さ
BEAT_MIN_RADIUS = 0.25           # 広がりの大きさ（画面の対角線に対する割合）
BEAT_MAX_RADIUS = 1.0

DROP_AT_MS = 760                 # 滴が落ち始める時刻
DROP_GRAVITY = 0.0025            # px / ミリ秒²
DROP_RADIUS = 12                 # 滴の丸い部分の半径（px）
SPLASH_MS = 700                  # 滴だまりに落ちてから、波がおさまるまで

POOL_ALPHA = 0.38                # 滴だまりの濃さ（うっすら）
POOL_MIN = 0.10                  # 日記が1日分のときの高さ（画面の高さに対する割合）
POOL_MAX = 0.30                  # どれだけ書いても、ここまで
POOL_HALF_DAYS = 30              # この日数で、最大までの残りの半分だけ高くなる
WAVE_PX = 3.0                    # ふだんの波の高さ（px）
SPLASH_WAVE_PX = 9.0             # 滴が落ちた直後の波の高さ（px）


def _js_round(value: float) -> int:
    return math.floor(value + 0.5)


def heartbeat(t: float) -> float:
    """t ミリ秒目の鼓動の強さ（0〜1）。"""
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


def completion_frame(t: float, drop_from: float, drop_to: float) -> dict:
    """「これで完了」から t ミリ秒目の演出。

    drop_from：滴が落ち始める高さ、drop_to：滴だまりの水面の高さ（どちらも画面の px）。
    beat：鼓動の強さ / drop：滴の中心の高さ（落ちていないときは None）/
    splash：落ちてからの進み具合 0〜1（落ちる前は None）/ fill：水面が新しい高さまで上がった割合 0〜1 /
    done：演出がすべて終わったか。
    """
    beat = heartbeat(t)
    distance = max(drop_to - drop_from, 0)
    fall_ms = math.sqrt(2 * distance / DROP_GRAVITY)
    impact = DROP_AT_MS + fall_ms
    beats_end = BEATS[-1][0] + BEAT_PEAK_MS + BEAT_FADE_MS
    drop = None
    splash = None
    fill = 0.0
    if DROP_AT_MS <= t < impact:
        d = t - DROP_AT_MS
        drop = _js_round(drop_from + DROP_GRAVITY * d * d / 2)
    elif t >= impact:
        splash = min(1.0, (t - impact) / SPLASH_MS)
        fill = 1 - (1 - splash) ** 3
    done = t >= max(impact + SPLASH_MS, beats_end)
    return {"beat": beat, "drop": drop, "splash": splash, "fill": fill, "done": done}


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
