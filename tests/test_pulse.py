"""のぞき込むダイア・せりふの文字送り・「これで完了」の鼓動と滴・日記の滴だまり のテスト。

iPhone 版（web/logic）と同じ計算になることも確かめる。
"""

import json
import shutil
import subprocess
from itertools import pairwise
from pathlib import Path

import pytest

from services import dia_motion, pulse
from services.growth import drop_color, pool_colors
from tests.test_dia_motion import CALM, SPRITE, personalities

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")

STATES = [
    {}, {"eyes": "happy", "headY": 1}, {"armR": "beckon1", "eyes": "happy"},
    {"armL": "mouth3", "eyes": "squeeze", "mouth": "yawn"}, {"armL": "up2", "armR": "up2", "y": -3},
    {"armL": "up1", "rise": 4}, {"eyes": "wide", "y": -2, "fx": [["pop"]]},
]
TEXTS = ["", "あ", "今夜の3つの質問、待ってたよ！さくっといこう！", "すごいすごい！今日は「うれしい」が多めだったね。",
         "えっ…？！", "ありがとう♪また明日。", "ABC, def!"]
ENTRIES = [
    {"good": "", "improve": "", "tomorrow": "", "oneline": ""},
    {"good": "宿題が終わってうれしかった", "improve": "", "tomorrow": "", "oneline": ""},
    {"good": "ほっとした", "improve": "くやしい", "tomorrow": "わくわく", "oneline": ""},
    {"good": "", "improve": "不安でつかれた", "tomorrow": "", "oneline": "いらいら"},
    {"good": "ありがとう", "improve": "", "tomorrow": "楽しみ", "oneline": ""},
]
FRAMES = [[t, f, to, still] for t in range(0, 2600, 37) for f, to in ((300, 700), (100, 900), (500, 500))
          for still in (False, True)]
COUNTS = [0, 1, 2, 7, 30, 31, 100, 365, 2000]
RAINBOW_TIMES = [0, 1, 37, 133.3, 400, 799, 800, 1234.5, 5000, 99999]
WAVES = [[x / 10, s] for x in range(11) for s in (None, 0, 0.3, 1)]


def test_peek_hides_the_body_behind_the_card():
    grid = dia_motion.peek_grid(SPRITE, {})
    assert len(grid) == dia_motion.PEEK_HEIGHT and all(len(row) == 48 for row in grid)
    below = grid[dia_motion.PEEK_EDGE:]
    # 縁より下に見えているのは、縁にかけた手だけ
    hands = {(x, y) for y, row in enumerate(dia_motion.PEEK_HAND) for x, c in enumerate(row) if c != "."}
    for y, row in enumerate(below, dia_motion.PEEK_EDGE):
        for x, c in enumerate(row):
            if c != ".":
                inside = [(x - left, y - dia_motion.PEEK_HAND_TOP) in hands for left in dia_motion.PEEK_HAND_X.values()]
                assert any(inside), (x, y)
    # 顔（目）は縁より上に見えている
    assert any("E" in "".join(row) for row in grid[:dia_motion.PEEK_EDGE])


def test_arm_moves_raise_the_body_and_free_that_hand():
    beckon = dia_motion.peek_grid(SPRITE, {"armR": "beckon1"})
    still = dia_motion.peek_grid(SPRITE, {})
    right = slice(dia_motion.PEEK_HAND_X["armR"], dia_motion.PEEK_HAND_X["armR"] + 6)
    left = slice(dia_motion.PEEK_HAND_X["armL"], dia_motion.PEEK_HAND_X["armL"] + 6)
    edge = dia_motion.PEEK_EDGE + 1
    assert set(beckon[edge][right]) == {"."}           # 右手は縁から離れて手招き
    assert set(beckon[edge][left]) != {"."}            # 左手は縁にかけたまま
    assert set(still[edge][right]) != {"."}
    first_row = lambda g: next(i for i, row in enumerate(g) if set(row) != {"."})
    assert first_row(beckon) == first_row(still) - dia_motion.PEEK_RISE


def test_peek_timeline_eases_between_peek_and_raised():
    timeline = dia_motion.peek_timeline(dia_motion.routine("waiting", CALM))
    rises = [step["state"]["rise"] for step in timeline]
    assert set(rises) == {0, dia_motion.PEEK_RISE // 2, dia_motion.PEEK_RISE}
    for a, b in pairwise(rises):
        assert abs(a - b) <= dia_motion.PEEK_RISE // 2   # いきなり飛び出さない
    total = dia_motion.total_ms(dia_motion.routine("waiting", CALM))
    assert dia_motion.total_ms(timeline) > total


def test_typing_pauses_after_punctuation():
    delays = dia_motion.typing_delays("待ってたよ！さくっと、いこう。")
    assert len(delays) == len("待ってたよ！さくっと、いこう。") and delays[-1] == 0
    assert delays[0] == dia_motion.TYPE_MS
    assert delays[5] == dia_motion.TYPE_STOP_MS   # 「！」のあと
    assert delays[10] == dia_motion.TYPE_COMMA_MS  # 「、」のあと
    assert dia_motion.typing_delays("よ！」")[1] == dia_motion.TYPE_MS  # 「！」」は続けて出す
    assert dia_motion.typing_delays("") == []


def test_heartbeat_beats_once_then_rests():
    levels = [pulse.heartbeat(t) for t in range(-200, 1200, 10)]
    peaks = [i for i in range(1, len(levels) - 1) if levels[i - 1] < levels[i] >= levels[i + 1]]
    assert len(peaks) == 1                      # ドクン（1回だけ）
    assert pulse.heartbeat(1200) == 0 and pulse.heartbeat(-5) == 0


def test_drop_appears_in_the_middle_falls_then_beats_on_landing():
    middle, surface = 400, 800
    frames = [(t, pulse.completion_frame(t, middle, surface)) for t in range(0, 4000, 10)]
    falling = [(t, f) for t, f in frames if f["drop"] is not None]
    drops = [f["drop"] for _, f in falling]
    # 1. 画面の真ん中で、ぽわんとふくらんでから
    assert drops[0] == middle and falling[0][1]["scale"] < 0.1
    assert all(f["drop"] == middle for t, f in falling if t <= pulse.APPEAR_MS)
    assert max(f["scale"] for _, f in falling) > 1  # 少しふくらみすぎてから戻る
    assert falling[-1][1]["scale"] == 1
    # 2. 虹色に光りながら下へ落ちる（落ちている間はドクンしない）
    assert drops == sorted(drops) and drops[-1] <= surface
    assert all(f["beat"] == 0 for _, f in falling)
    assert len({f["hue"] for _, f in falling}) > 20
    # 3. 着地して滴だまりが上がり、4. その瞬間にドクンが1回
    landing = next(t for t, f in frames if f["drop"] is None)
    after = [f for t, f in frames if t >= landing]
    beats = [f["beat"] for f in after]
    peaks = [i for i in range(1, len(beats) - 1) if beats[i - 1] < beats[i] >= beats[i + 1]]
    assert len(peaks) == 1 and peaks[0] * 10 <= pulse.BEAT_PEAK_MS + 10
    fills = [f["fill"] for _, f in frames]
    assert fills == sorted(fills) and fills[-1] == 1
    assert frames[-1][1]["done"] and not frames[0][1]["done"]


def test_rainbow_drop_shows_many_colors_and_moves():
    stops = pulse.rainbow_stops(0)
    assert len(stops) == pulse.RAINBOW_STOPS and stops[0][0] == 0 and stops[-1][0] == 1
    assert len({color for _, color in stops}) == pulse.RAINBOW_STOPS
    assert stops[0][1] == "#f65151"  # 赤からはじまる
    assert pulse.rainbow_stops(200) != stops  # 時間とともに色がめぐる
    assert all(0.5 <= pulse.glow(t) <= 1 for t in range(0, 1000, 7))


def test_drop_is_bigger_than_before():
    assert pulse.DROP_RADIUS >= 2 * 12


def test_reduced_motion_only_beats_once_without_falling():
    frames = [pulse.completion_frame(t, 400, 800, still=True) for t in range(0, 1000, 10)]
    assert all(f["drop"] is None and f["fill"] == 1 and f["splash"] is None for f in frames)
    assert frames[0]["beat"] == 0 and max(f["beat"] for f in frames) > 0.9
    assert frames[-1]["done"]


def test_pool_grows_with_each_diary_and_stays_faint():
    ratios = [pulse.pool_ratio(n) for n in range(400)]
    assert ratios[0] == 0 and ratios[1] == pulse.POOL_MIN
    assert all(a < b for a, b in pairwise(ratios[1:]))
    assert ratios[-1] < pulse.POOL_MAX
    assert pulse.POOL_ALPHA < 0.5
    stops = pulse.pool_stops(["#000001", "#000002"])
    assert stops == [(0.75, "#000001"), (0.25, "#000002")]  # 新しい日記ほど水面の近く


def test_drop_color_follows_the_feelings_of_that_day():
    plain = drop_color(ENTRIES[0])
    happy = drop_color(ENTRIES[1])
    worried = drop_color(ENTRIES[3])
    assert len({plain, happy, worried}) == 3
    assert pool_colors({"2026-12-02": ENTRIES[1], "2026-12-01": ENTRIES[3]}) == [worried, happy]


@pytest.mark.skipif(NODE is None, reason="Node.js がないため iPhone 版の突き合わせをスキップ")
def test_web_matches_python():
    cases = personalities()[:12]
    payload = {"sprite": SPRITE, "personalities": cases, "states": STATES, "texts": TEXTS, "entries": ENTRIES,
               "frames": FRAMES, "rainbowTimes": RAINBOW_TIMES, "counts": COUNTS, "waves": WAVES}
    output = subprocess.run(
        [NODE, str(ROOT / "tests" / "pulse_parity.mjs")],
        input=json.dumps(payload, ensure_ascii=False), capture_output=True, text=True, check=True, encoding="utf-8",
    )
    web = json.loads(output.stdout)
    for p, timelines in zip(cases, web["peekTimelines"]):
        assert timelines == [
            dia_motion.peek_timeline(dia_motion.routine("waiting", p)),
            dia_motion.peek_timeline(dia_motion.routine("happy", p)),
            dia_motion.peek_timeline(dia_motion.joy_timeline(p)),
        ]
    for state, rows in zip(STATES, web["peekGrids"]):
        assert ["".join(row) for row in dia_motion.peek_grid(SPRITE, state)] == rows, state
    assert web["homeOffsets"] == [dia_motion.peek_home_offset(s) for s in STATES]
    assert web["typing"] == [dia_motion.typing_delays(t) for t in TEXTS]
    assert web["dropColors"] == [drop_color(e) for e in ENTRIES]
    assert web["poolColors"] == pool_colors({f"2026-12-{i + 1:02d}": e for i, e in enumerate(ENTRIES)})
    for (t, *_), (beat, radius) in zip(FRAMES, web["beats"]):
        assert beat == pytest.approx(pulse.heartbeat(t), abs=1e-12)
        assert radius == pytest.approx(pulse.beat_radius(pulse.heartbeat(t)), abs=1e-12)
    for (t, f, to, still), frame in zip(FRAMES, web["frames"]):
        expected = pulse.completion_frame(t, f, to, still)
        assert {k: frame[k] for k in ("drop", "done")} == {k: expected[k] for k in ("drop", "done")}, (t, f, to)
        for key in ("beat", "fill", "scale", "hue", "glow"):
            assert frame[key] == pytest.approx(expected[key], abs=1e-9), (key, t, f, to, still)
        assert (frame["splash"] is None) == (expected["splash"] is None)
        if expected["splash"] is not None:
            assert frame["splash"] == pytest.approx(expected["splash"], abs=1e-12)
    assert [[tuple(s) for s in stops] for stops in web["rainbows"]] == [pulse.rainbow_stops(t) for t in RAINBOW_TIMES]
    assert web["appears"] == pytest.approx([pulse.appear(t) for t in RAINBOW_TIMES], abs=1e-12)
    assert web["ratios"] == pytest.approx([pulse.pool_ratio(n) for n in COUNTS], abs=1e-12)
    assert [tuple(s) for s in web["stops"]] == pulse.pool_stops(["#111111", "#222222", "#333333"])
    assert web["waves"] == pytest.approx([pulse.pool_wave(x, s) for x, s in WAVES], abs=1e-9)
    assert web["ripples"] == [list(pulse.ripple(s)) for s in (0, 0.25, 0.5, 1)]
