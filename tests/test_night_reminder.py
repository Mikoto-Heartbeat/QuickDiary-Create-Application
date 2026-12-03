import random
from datetime import datetime

from config.settings import JST
from services.night_reminder import MESSAGES, build_message, should_remind

EMPTY = {"good": "", "improve": "", "tomorrow": ""}
WRITTEN = {"good": "散歩した", "improve": "", "tomorrow": ""}


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 2, hour, minute, tzinfo=JST)


def test_reminds_at_night_when_empty():
    assert should_remind(at(22), EMPTY)
    assert should_remind(at(23, 59), EMPTY)


def test_whitespace_only_counts_as_empty():
    assert should_remind(at(22), {"good": "  \n", "improve": "", "tomorrow": ""})


def test_no_reminder_when_written():
    assert not should_remind(at(22), WRITTEN)


def test_no_reminder_outside_night_window():
    # スリープ復帰で翌朝に遅れて動いた場合など
    assert not should_remind(at(8), EMPTY)
    assert not should_remind(at(21, 59), EMPTY)


def test_message_uses_default_name():
    rng = random.Random(0)
    for _ in range(20):
        message = build_message("", rng)
        assert "{name}" not in message
    assert build_message("", random.Random(1)) in {m.format(name="ユーザー") for m in MESSAGES}


def test_message_uses_given_name():
    template_with_name = MESSAGES.index("{name}さん、日記書かなくていいのー？")
    rng = random.Random()
    rng.choice = lambda seq: seq[template_with_name]
    assert build_message("みこと", rng) == "みことさん、日記書かなくていいのー？"
