"""育つ日記（気持ちの読み取り・気持ちの地図・色とデザイン・ダイアの性格）のテスト。"""

from datetime import date

import pytest

from models import database
from services.dia import completion_reaction, reaction_for
from services.emotions import analyze_entry, analyze_text, top_emotion
from services.growth import (
    DAYS_TO_GROW, build_map, contrast, make_personality, make_theme, stylesheet,
)

TODAY = date(2026, 12, 15)


def diaries(text: str, days: int, field: str = "good") -> dict[str, dict[str, str]]:
    entries = {}
    for offset in range(days):
        entry_date = date.fromordinal(TODAY.toordinal() - offset).isoformat()
        entries[entry_date] = {"good": "", "improve": "", "tomorrow": "", field: text}
    return entries


def test_lexicon_finds_feelings():
    assert analyze_text("テストに合格してうれしい！")["joy"] == 2
    assert analyze_text("あと少しで間に合わなかった、悔しい")["frustration"] == 3
    assert top_emotion(analyze_text("明日が不安で心配")).key == "anxiety"
    assert not any(analyze_text("   ").values())


def test_question_hint_counts_even_without_words():
    scores = analyze_entry({"good": "宿題", "improve": "", "tomorrow": ""})
    assert top_emotion(scores).key == "joy"


def test_empty_history_is_default_and_ungrown():
    emotion_map = build_map({}, TODAY)
    assert emotion_map.growth == 0 and emotion_map.ranked() == []
    assert make_theme(emotion_map) == make_theme(build_map({}, TODAY))


def test_growth_rises_with_days():
    assert build_map(diaries("楽しい", 3), TODAY).growth == pytest.approx(3 / DAYS_TO_GROW)
    assert build_map(diaries("楽しい", DAYS_TO_GROW + 5), TODAY).growth == 1


def test_recent_diaries_weigh_more():
    entries = {"2026-09-01": {"good": "疲れた疲れた", "improve": "", "tomorrow": ""}}
    entries["2026-12-15"] = {"good": "疲れた疲れた", "improve": "", "tomorrow": ""}
    entries["2026-12-14"] = {"good": "わくわく楽しみ", "improve": "", "tomorrow": ""}
    old_only = build_map({"2026-09-01": entries["2026-09-01"], "2026-12-14": entries["2026-12-14"]}, TODAY)
    new_only = build_map({"2026-12-15": entries["2026-12-15"], "2026-12-14": entries["2026-12-14"]}, TODAY)
    assert old_only.shares["tired"] < new_only.shares["tired"]


def test_different_people_get_different_designs():
    happy = make_theme(build_map(diaries("楽しい、ありがとう", 20), TODAY))
    worried = make_theme(build_map(diaries("不安で疲れた、悔しい", 20, "improve"), TODAY))
    assert happy.primary != worried.primary
    assert happy.background != worried.background
    assert (happy.radius, happy.border) != (worried.radius, worried.border)


@pytest.mark.parametrize("text", ["楽しい", "悔しい", "不安", "ありがとう", "イライラ", "疲れた", "ほっとした"])
def test_buttons_stay_readable_for_any_feeling(text):
    theme = make_theme(build_map(diaries(text, 30), TODAY))
    assert contrast(theme.primary, "#ffffff") >= 4.5
    assert contrast(theme.hover, "#ffffff") >= 4.5
    assert contrast(theme.background, theme.text) >= 4.5
    assert theme.primary in stylesheet(theme)


def test_dia_personality_follows_feelings():
    cheerful = make_personality(build_map(diaries("わくわく楽しい", 20), TODAY))
    gentle = make_personality(build_map(diaries("不安で疲れた", 20, "improve"), TODAY))
    assert cheerful.energy > gentle.energy
    assert gentle.support > cheerful.support
    assert reaction_for(False, cheerful).message != reaction_for(False, gentle).message


def test_completion_mentions_todays_feeling_and_varies_by_day():
    personality = make_personality(build_map(diaries("わくわく楽しい", 20), TODAY))
    scores = analyze_entry({"good": "", "improve": "悔しい", "tomorrow": ""})
    message = completion_reaction(personality, TODAY, scores).message
    assert "「くやしい」が多めだったね" in message
    messages = {
        completion_reaction(personality, date(2026, 12, day)).message for day in range(1, 29)
    }
    assert len(messages) > 3


def test_load_all_diaries(tmp_path, monkeypatch):
    monkeypatch.setenv("QUICK_DIARIES_DATA_DIR", str(tmp_path))
    database.save_diary("2026-12-14", "できた", "", "")
    database.save_diary("2026-12-13", "  ", "", "")
    assert database.load_all_diaries() == {
        "2026-12-14": {"oneline": "", "good": "できた", "improve": "", "tomorrow": ""},
    }
