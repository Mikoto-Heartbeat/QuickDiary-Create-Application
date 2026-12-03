"""ダイアちゃんの反応を、継続日数と今日の記録状況から決める。

画面（Qt）に依存しない純粋なロジックにして、テストしやすくしている。
罰は与えず、書いた日をほめることだけに使う。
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


def reaction_for(streak: int, wrote_today: bool) -> DiaReaction:
    """普段の表示。継続日数が伸びるほど、ダイアの喜び方が大きくなる。"""
    if not wrote_today:
        if streak > 0:
            return DiaReaction(
                "waiting", "(・ω・)",
                f"昨日まで{streak}日連続だよ！今日もひとことだけ書いてみよう。",
            )
        return DiaReaction(
            "waiting", "(・ω・)",
            "今日のひとこと、待ってるね。1行だけでも立派な日記だよ。",
        )
    if streak >= 7:
        return DiaReaction(
            "celebrate", "＼(≧▽≦)／",
            f"{streak}日連続！{_name()}、本当にすごい。ダイア、踊っちゃう！",
        )
    if streak >= 4:
        return DiaReaction(
            "excited", "(*≧ω≦)",
            f"{streak}日連続！もう習慣になってきたね。",
        )
    return DiaReaction(
        "happy", "(＾▽＾)",
        f"今日も書けたね。{streak}日連続だよ、ありがとう！",
    )


def completion_reaction(streak: int) -> DiaReaction:
    """「これで完了」を押した直後のひとこと。普段の表示より少し大げさに喜ぶ。"""
    base = reaction_for(streak, wrote_today=True)
    if streak == 1:
        message = "書けたね！今日から記録スタートだよ。また明日も会おうね。"
    elif streak in (3, 7, 14, 30, 50, 100):
        message = f"{streak}日連続達成！{_name()}の毎日、ちゃんと積み重なってるよ。"
    else:
        message = f"おつかれさま！{base.message}"
    return DiaReaction(base.state, base.face, message)
