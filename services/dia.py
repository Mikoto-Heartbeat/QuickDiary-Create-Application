"""ダイアちゃんの反応を、今日の3つの質問に答えたかどうかから決める。

画面（Qt）に依存しない純粋なロジックにして、テストしやすくしている。
罰は与えず、書いた日をほめることだけに使う。
（以前の「継続日数に応じて喜び方が変わる」反応は、2026-12-15 の方針で一旦削除した。）
"""

from dataclasses import dataclass

from config.settings import USER_NAME


@dataclass(frozen=True)
class DiaReaction:
    state: str      # 画像ファイル名に使うキー（assets/dia/<state>.png）
    face: str       # 画像がないときに表示する仮の顔
    message: str


def _name() -> str:
    return f"{USER_NAME}さん" if USER_NAME else "きみ"


def reaction_for(wrote_today: bool) -> DiaReaction:
    """普段の表示。今日まだ書いていなければ待ち、書いていれば喜ぶ。"""
    if not wrote_today:
        return DiaReaction(
            "waiting", "(・ω・)",
            "今夜の3つの質問、待ってるね。30秒でいいよ。",
        )
    return DiaReaction(
        "happy", "(＾▽＾)",
        "今日の心の記録、ちゃんと残ってるよ。ありがとう！",
    )


def completion_reaction() -> DiaReaction:
    """「これで完了」を押した直後のひとこと。普段の表示より少し大げさに喜ぶ。"""
    return DiaReaction(
        "happy", "(＾▽＾)",
        f"おつかれさま！{_name()}の今日、ちゃんと受け取ったよ。また明日の夜ね。",
    )
