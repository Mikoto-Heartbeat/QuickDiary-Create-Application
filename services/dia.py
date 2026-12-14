"""ダイアちゃんの反応を、今日の3つの質問に答えたかどうかと、育った性格から決める。

画面（Qt）に依存しない純粋なロジックにして、テストしやすくしている。
罰は与えず、書いた日をほめることだけに使う。
性格（personality）は育つ日記（services/growth.py）が気持ちの地図から計算する。
省略すると、まだ育っていないデフォルトのダイアとして話す。
"""

from dataclasses import dataclass
from datetime import date

from config.settings import USER_NAME
from services.growth import Personality, completion_message, waiting_message

DEFAULT_PERSONALITY = Personality(energy=0.0, warmth=0.0, support=0.0, seed=0)


@dataclass(frozen=True)
class DiaReaction:
    state: str      # 画像ファイル名に使うキー（assets/dia/<state>.png）
    face: str       # 画像がないときに表示する仮の顔
    message: str


def _name() -> str:
    return f"{USER_NAME}さん" if USER_NAME else "きみ"


def reaction_for(wrote_today: bool, personality: Personality | None = None) -> DiaReaction:
    """普段の表示。今日まだ書いていなければ待ち、書いていれば喜ぶ。"""
    personality = personality or DEFAULT_PERSONALITY
    if not wrote_today:
        return DiaReaction("waiting", "(・ω・)", waiting_message(personality))
    return DiaReaction(
        "happy", "(＾▽＾)",
        "今日の心の記録、ちゃんと残ってるよ。ありがとう！",
    )


def completion_reaction(
    personality: Personality | None = None,
    today: date | None = None,
    today_scores: dict[str, float] | None = None,
) -> DiaReaction:
    """「これで完了」を押した直後のひとこと。性格と今日の気持ちで言い方が変わる。"""
    personality = personality or DEFAULT_PERSONALITY
    message = completion_message(personality, today or date.today(), today_scores)
    return DiaReaction("happy", "(＾▽＾)", message.replace("きみ", _name()))
