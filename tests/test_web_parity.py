"""iPhone 版（web/logic の JavaScript）が Mac 版と同じ計算をしているかの突き合わせ。

同じ日記から、同じ気持ちの点数・色・デザイン・ダイアの性格とせりふになることを確かめる。
Node.js がない環境ではスキップする。
"""

import dataclasses
import json
import random
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from services.dia import completion_reaction
from services.emotions import LEXICON, analyze_entry
from services.growth import build_map, make_personality, make_theme, waiting_message

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
WORDS = [word for words in LEXICON.values() for word in words] + ["宿題", "ごはん", "。", "今日は"]


def make_cases() -> list[dict]:
    rng = random.Random(20261216)
    cases = [{"entries": {}, "today": "2026-12-16", "latest": {}}]
    for _ in range(120):
        today = date(2026, 12, 16) - timedelta(days=rng.randrange(0, 400))
        entries = {}
        for _ in range(rng.randrange(1, 40)):
            day = (today - timedelta(days=rng.randrange(0, 200))).isoformat()
            entries[day] = {
                field: "".join(rng.choice(WORDS) for _ in range(rng.randrange(0, 4)))
                for field in ("good", "improve", "tomorrow", "oneline")
            }
        latest = entries[max(entries)]
        cases.append({"entries": entries, "today": today.isoformat(), "latest": latest})
    return cases


def python_result(case: dict) -> dict:
    today = date.fromisoformat(case["today"])
    emotion_map = build_map(case["entries"], today)
    personality = make_personality(emotion_map)
    scores = analyze_entry(case["latest"])
    return {
        "scores": scores,
        "shares": emotion_map.shares,
        "growth": emotion_map.growth,
        "ranked": [key for key, _ in emotion_map.ranked()],
        "signature": emotion_map.signature(),
        "theme": dataclasses.asdict(make_theme(emotion_map)),
        "seed": personality.seed,
        "describe": personality.describe(),
        "waiting": waiting_message(personality),
        "completion": completion_reaction(personality, today, scores).message,
    }


@pytest.mark.skipif(NODE is None, reason="Node.js がないため iPhone 版の突き合わせをスキップ")
def test_web_logic_matches_python():
    cases = make_cases()
    output = subprocess.run(
        [NODE, str(ROOT / "tests" / "web_parity.mjs")],
        input=json.dumps(cases, ensure_ascii=False), capture_output=True, text=True,
        check=True, encoding="utf-8",
    )
    web_results = json.loads(output.stdout)
    assert len(web_results) == len(cases)
    for case, web in zip(cases, web_results):
        expected = python_result(case)
        for key in ("scores", "shares"):
            assert web[key] == pytest.approx(expected[key], abs=1e-12), key
        assert web["growth"] == pytest.approx(expected["growth"])
        for key in ("ranked", "signature", "theme", "seed", "describe", "waiting", "completion"):
            assert web[key] == expected[key], (key, case["today"])


@pytest.mark.skipif(NODE is None, reason="Node.js がないため iPhone 版の突き合わせをスキップ")
def test_web_rounding_matches_python():
    """ちょうど半分の数（0.0625 など）の丸め方も Python と同じになる。"""
    numbers = [0.0625, 0.1875, 0.5, 1.5, 2.5, 0.0005, 0.125, 0.375, 1 / 3, 127.5, 128.5, 0.0]
    script = (
        "import('./web/logic/pynum.js').then(({pyFixed, pyRound}) => {"
        f"const xs = {json.dumps(numbers)};"
        "console.log(JSON.stringify(xs.map(x => [pyFixed(x, 3), pyFixed(x, 0), pyRound(x)])));});"
    )
    output = subprocess.run(
        [NODE, "--input-type=module", "-e", script], cwd=ROOT,
        capture_output=True, text=True, check=True,
    )
    expected = [[f"{x:.3f}", f"{x:.0f}", round(x)] for x in numbers]
    assert json.loads(output.stdout) == expected
