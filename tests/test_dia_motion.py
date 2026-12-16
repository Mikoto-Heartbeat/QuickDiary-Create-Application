"""ダイアのドット絵アニメ（services/dia_motion.py）のテスト。

iPhone 版（web/logic/dia-sprite.js）と同じ台本・同じ絵になることも確かめる。
"""

import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from services import dia_motion
from services.growth import Personality

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
SPRITE = dia_motion.load_sprite()
CALM = {"energy": 0.0, "warmth": 0.0, "support": 0.0, "seed": 0}


def personalities() -> list[dict]:
    rng = random.Random(20261216)
    cases = [CALM, {"energy": 0.8, "warmth": 0, "support": 0, "seed": 2},
             {"energy": 0, "warmth": 0.8, "support": 0, "seed": 3},
             {"energy": 0, "warmth": 0, "support": 0.8, "seed": 4}]
    for _ in range(40):
        cases.append({
            "energy": rng.random() * 0.9, "warmth": rng.random() * 0.9,
            "support": rng.random() * 0.9, "seed": rng.randrange(0, 2 ** 32),
        })
    return cases


def all_timelines(p) -> dict:
    return {
        "idle": dia_motion.idle_timeline(p), "yawn": dia_motion.yawn_timeline(p),
        "beckon": dia_motion.beckon_timeline(p), "joy": dia_motion.joy_timeline(p),
        "waiting": dia_motion.routine("waiting", p), "happy": dia_motion.routine("happy", p),
        "poke": dia_motion.poke_timeline(p), "dizzy": dia_motion.dizzy_timeline(p),
        "dangle": dia_motion.dangle_timeline(p), "climb": dia_motion.climb_timeline(p),
        "back": dia_motion.back_timeline(p),
    }


TAP_CASES = [[], [0], [0, 100, 200, 300], [0, 100, 200, 300, 400], [0, 300, 600, 900, 1200, 1499],
             [0, 1500, 1600, 1700, 1800], [0, 400, 800, 1200, 1600, 2000]]


def all_drops(p) -> list[dict]:
    drops = []
    for start, floor, home in ((100, 800, 120), (500, 640, 60), (30, 2000, 30)):
        t = 0.0
        while t < 6000:
            drops.append(dia_motion.drop_frame(p, t, start, floor, home))
            t += 37.5
    return drops


def test_sprite_is_bundled_and_square():
    assert SPRITE is not None
    assert SPRITE["size"] == 48
    for name, part in SPRITE["parts"].items():
        assert len({len(row) for row in part["rows"]}) == 1, name


def test_every_state_uses_existing_parts():
    for p in personalities():
        for timeline in all_timelines(p).values():
            for step in timeline:
                assert step["ms"] > 0
                for name, _, _ in dia_motion.layers_for(step["state"]):
                    assert name in SPRITE["parts"], name
        for drop in all_drops(p):
            for name, _, _ in dia_motion.layers_for(drop["state"]):
                assert name in SPRITE["parts"], name


def test_personality_changes_the_motion():
    calm = all_timelines(CALM)
    lively = all_timelines({"energy": 0.8, "warmth": 0, "support": 0, "seed": 0})
    gentle = all_timelines({"energy": 0, "warmth": 0, "support": 0.8, "seed": 0})
    # 元気な子は速く、何度もジャンプする。寄り添い型はゆっくり
    assert dia_motion.total_ms(lively["idle"]) < dia_motion.total_ms(calm["idle"]) < dia_motion.total_ms(gentle["idle"])
    jumps = lambda t: sum(1 for s in t if s["state"].get("armL") == "up2" and s["state"].get("y", 0) < -1)
    assert jumps(lively["joy"]) > jumps(calm["joy"])
    # おだやかな子は最後にハート
    warm = all_timelines({"energy": 0, "warmth": 0.8, "support": 0, "seed": 0})
    has_heart = lambda t: any(["heart"] in s["state"].get("fx", []) for s in t)
    assert has_heart(warm["joy"]) and not has_heart(calm["joy"])


def test_waiting_beckons_and_happy_does_not():
    beckons = lambda t: any(s["state"].get("armR", "").startswith("beckon") for s in t)
    assert beckons(dia_motion.routine("waiting", CALM))
    assert not beckons(dia_motion.routine("happy", CALM))


def test_accepts_growth_personality():
    p = Personality(energy=0.5, warmth=0.1, support=0.2, seed=123)
    assert dia_motion.idle_timeline(p) == dia_motion.idle_timeline(
        {"energy": 0.5, "warmth": 0.1, "support": 0.2, "seed": 123})


def test_state_at_holds_last_frame():
    timeline = [{"ms": 100, "state": {"eyes": "open"}}, {"ms": 100, "state": {"eyes": "closed"}}]
    assert dia_motion.state_at(timeline, 50) == {"eyes": "open"}
    assert dia_motion.state_at(timeline, 150) == {"eyes": "closed"}
    assert dia_motion.state_at(timeline, 999) == {"eyes": "closed"}


def test_paint_uses_accent_color():
    grid = dia_motion.compose_grid(SPRITE, {})
    plain = dia_motion.paint(SPRITE, grid)
    tinted = dia_motion.paint(SPRITE, grid, "#ff0000")
    assert len(plain) == 48 * 48 * 4
    assert plain != tinted
    assert bytes((255, 0, 0, 255)) in tinted


@pytest.mark.skipif(NODE is None, reason="Node.js がないため iPhone 版の突き合わせをスキップ")
def test_web_motion_matches_python():
    cases = personalities()
    payload = {"sprite": SPRITE, "personalities": cases, "accent": "#4fb88a"}
    output = subprocess.run(
        [NODE, str(ROOT / "tests" / "dia_motion_parity.mjs")],
        input=json.dumps(payload), capture_output=True, text=True, check=True, encoding="utf-8",
    )
    web = json.loads(output.stdout)
    for p, result in zip(cases, web["results"]):
        assert result["timelines"] == all_timelines(p)
        assert result["drops"] == all_drops(p)
        for key, rows in result["grids"].items():
            grid = dia_motion.compose_grid(SPRITE, json.loads(key))
            assert ["".join(row) for row in grid] == rows, key
    expected = dia_motion.paint(
        SPRITE, dia_motion.compose_grid(SPRITE, {"eyes": "happy", "fx": [["sparkle"]]}), "#4fb88a")
    assert bytes(web["painted"]) == expected
    assert web["taps"] == [dia_motion.tap_kind(t) for t in TAP_CASES]
    assert web["ladder"] == dia_motion.ladder_rows(40)


def test_many_quick_taps_make_dia_dizzy():
    assert [dia_motion.tap_kind(t) for t in TAP_CASES] == [
        "poke", "poke", "poke", "dizzy", "dizzy", "poke", "poke"]
    has_stars = lambda t: any(fx[0].startswith("dizzy.") for s in t for fx in s["state"].get("fx", []))
    assert has_stars(dia_motion.dizzy_timeline(CALM))
    # 寄り添い型は長めにふらふら、元気な子は早く立ち直る
    gentle = {"energy": 0, "warmth": 0, "support": 0.8, "seed": 0}
    lively = {"energy": 0.8, "warmth": 0, "support": 0, "seed": 0}
    assert dia_motion.total_ms(dia_motion.dizzy_timeline(gentle)) > dia_motion.total_ms(dia_motion.dizzy_timeline(lively))


def test_drop_falls_off_screen_then_climbs_back_on_a_ladder():
    frames = [dia_motion.drop_frame(CALM, t, 100, 800, 120) for t in range(0, 6000, 20)]
    phases = [f["phase"] for f in frames]
    # 落ちる → 画面の外 → 登る → もどる、の順に1回ずつ
    order = [ph for i, ph in enumerate(phases) if i == 0 or phases[i - 1] != ph]
    assert order == ["fall", "wait", "climb", "done"]
    fall = [f["y"] for f in frames if f["phase"] == "fall"]
    assert fall == sorted(fall) and fall[0] == 100
    climb = [f for f in frames if f["phase"] == "climb"]
    assert all(f["ladder"] == 120 for f in climb)
    assert [f["y"] for f in climb] == sorted((f["y"] for f in climb), reverse=True)
    assert frames[-1]["y"] == 120 and frames[-1]["ladder"] is None
    # 長い画面でも、登る時間は上限まで
    done = next(t for t in range(0, 20000, 20) if dia_motion.drop_frame(CALM, t, 0, 5000, 0)["phase"] == "done")
    fall_ms = (2 * 5000 / dia_motion.FALL_GRAVITY) ** 0.5
    assert done <= fall_ms + dia_motion.LADDER_WAIT_MS + dia_motion.LADDER_RISE_MS + dia_motion.CLIMB_MAX_MS + 20
