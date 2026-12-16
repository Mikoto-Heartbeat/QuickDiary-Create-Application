"""ダイアちゃんのドット絵アニメ（48×48ドット・全身）の計算。

iPhone 版 web/logic/dia-sprite.js と同じ計算を Python で行う（tests/test_web_parity.py で一致を確認）。
- 絵：assets/dia/sprite.json の「パーツ」（髪・顔・目・口・腕・エフェクト）を重ねて1枚にする。
  パーツは scripts/dia_pixel/ のスクリプトで作る。
- 動き：「この見た目を何ミリ秒」という台本（タイムライン）を、育った性格
  （元気さ・おだやかさ・寄り添い度）から毎回計算する。性格の数値が少し違えば、動きも少し変わる。
画面（Qt）に依存しない純粋な計算にして、テストしやすくしている。
"""

import json
import math
from pathlib import Path

SPRITE_PATH = Path(__file__).resolve().parent.parent / "assets" / "dia" / "sprite.json"
NO_OUTLINE = {".", "K", "T", "L"}  # これらの隣には外側の線を引かない
MASK = 0xFFFFFFFF


def load_sprite(path: Path = SPRITE_PATH) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- 絵

def layers_for(state: dict) -> list[tuple[str, int, int]]:
    """ある瞬間の見た目（state）から、重ねるパーツの一覧を作る。"""
    y = state.get("y", 0)
    hx, hy = state.get("headX", 0), state.get("headY", 0) + y
    layers = [
        ("hairBack", hx, hy),
        ("body", 0, y),
        ("face", hx, hy),
        ("blush", hx, hy),
        (f"eyes.{state.get('eyes', 'open')}", hx, hy),
        (f"mouth.{state.get('mouth', 'smile')}", hx, hy),
        ("hairFront", hx, hy),
        (f"ahoge.{state.get('ahoge', '0')}", hx, hy),
        ("clip", hx, hy),
    ]
    for fx in state.get("fx", []):
        name, dx, dy = (list(fx) + [0, 0])[:3]
        layers.append((name, dx + hx, dy + hy))
    layers.append((f"armR.{state.get('armR', 'down')}", 0, y))
    layers.append((f"armL.{state.get('armL', 'down')}", 0, y))
    return layers


def compose_grid(sprite: dict, state: dict) -> list[list[str]]:
    """パーツを重ね、外側の線と「髪と顔のさかいめの線」を引いた文字の地図を返す。"""
    size = sprite["size"]
    grid = [["."] * size for _ in range(size)]
    for name, dx, dy in layers_for(state):
        part = sprite["parts"].get(name)
        if part is None:
            continue
        for ry, row in enumerate(part["rows"]):
            for rx, c in enumerate(row):
                x, y = part["x"] + rx + dx, part["y"] + ry + dy
                if c != "." and 0 <= x < size and 0 <= y < size:
                    grid[y][x] = c

    def at(x: int, y: int) -> str:
        return grid[y][x] if 0 <= x < size and 0 <= y < size else "."

    out = [row[:] for row in grid]
    hair, skin = sprite["hair"], sprite["skin"]
    for y in range(size):
        for x in range(size):
            c = grid[y][x]
            near = (at(x + 1, y), at(x - 1, y), at(x, y + 1), at(x, y - 1))
            if c == "." and any(v not in NO_OUTLINE for v in near):
                out[y][x] = "K"
            elif c in hair and any(v in skin for v in near):
                out[y][x] = "k"
    return out


def _rgb(hex_color: str) -> tuple[int, int, int]:
    return tuple(int(hex_color[i:i + 2], 16) for i in (1, 3, 5))


def _darken(hex_color: str, amount: float) -> str:
    return "#" + "".join(f"{_js_round(c * (1 - amount)):02x}" for c in _rgb(hex_color))


def paint(sprite: dict, grid: list[list[str]], accent: str | None = None) -> bytes:
    """地図を RGBA のバイト列にする。accent を渡すと星のヘアピンやきらきらがその色に染まる。"""
    palette = dict(sprite["palette"])
    if accent:
        palette["A"] = accent
        palette["a"] = _darken(accent, 0.3)
    rgba = {key: bytes(_rgb(value)) + b"\xff" for key, value in palette.items()}
    clear = b"\x00\x00\x00\x00"
    return b"".join(rgba[c] if c != "." else clear for row in grid for c in row)


# ---------------------------------------------------------------- 動きの台本

def _js_round(value: float) -> int:
    """JavaScript の Math.round と同じ丸め方（.5 は大きい方へ）。"""
    return math.floor(value + 0.5)


def _imul(a: int, b: int) -> int:
    return (a * b) & MASK


def jitter(seed: int, salt: int) -> float:
    """性格から決まる「小さな乱数」（0〜1）。同じ性格なら毎回同じ動きになる。"""
    h = (seed ^ ((salt * 2654435761) & MASK)) & MASK
    h = _imul(h ^ (h >> 15), 2246822507)
    h = _imul(h ^ (h >> 13), 3266489909)
    return ((h ^ (h >> 16)) & MASK) / 4294967296


def _p(personality) -> dict:
    if isinstance(personality, dict):
        return personality
    return {
        "energy": personality.energy, "warmth": personality.warmth,
        "support": personality.support, "seed": personality.seed,
    }


def tempo_of(p: dict) -> float:
    # 元気なほど速く、寄り添い度が高いほどゆっくり
    return 1 + 0.5 * p["energy"] - 0.35 * p["support"]


def _timer(p: dict):
    t = tempo_of(p)
    return lambda v: _js_round(v / t)


def _step(ms: int, **state) -> dict:
    return {"ms": ms, "state": state}


def idle_timeline(personality) -> list[dict]:
    """ふだん：呼吸で頭が1ドット上下し、ときどきまばたき。"""
    p = _p(personality)
    ms = _timer(p)
    blink_at = 0.3 + 0.4 * jitter(p["seed"], 1)
    sway = p["energy"] > 0.3  # 元気な子はアホ毛がゆれる
    steps = [
        _step(ms(1600 * blink_at), eyes="open"),
        _step(110, eyes="closed"),
        _step(ms(1600 * (1 - blink_at)), eyes="open", ahoge="1" if sway else "0"),
        _step(ms(900), eyes="open", headY=1, ahoge="2" if sway else "0"),
        _step(ms(700), eyes="open"),
    ]
    if p["warmth"] > 0.3:
        steps[4]["state"]["eyes"] = "happy"  # おだやかな子は、ふと目を細める
    return steps


def yawn_timeline(personality) -> list[dict]:
    """あくび：目がとろん → 手を口に → 大あくび（なみだ・息） → 性格ごとのしめくくり。"""
    p = _p(personality)
    ms = _timer(p)
    hold = 1 + 0.8 * p["support"]  # 寄り添い度が高いほど、ゆっくり大きなあくび
    big = {"eyes": "squeeze", "mouth": "yawn", "armL": "mouth3", "headY": -1}
    steps = [
        _step(ms(500), eyes="open"),
        _step(ms(300), eyes="half"),
        _step(ms(180), eyes="sleepy", mouth="o", armL="mouth1"),
        _step(ms(180), eyes="squeeze", mouth="yawn1", armL="mouth2", headY=-1),
        _step(ms(260), **big, fx=[["tear"], ["breath.1"]]),
        _step(ms(260), **big, fx=[["tear"], ["breath.2"]]),
        _step(ms(420 * hold), **big, fx=[["tear"], ["breath.3"]]),
        _step(ms(200), eyes="sleepy", mouth="yawn1", armL="mouth2", fx=[["tear"]]),
        _step(ms(200), eyes="sleepy", mouth="o", armL="mouth1"),
    ]
    if p["support"] > 0.3:  # ねむそうに、こくり…とうなずく
        steps += [
            _step(ms(450), eyes="sleepy", headY=1),
            _step(ms(350), eyes="closed", headY=2),
            _step(ms(300), eyes="half", headY=0),
        ]
    if p["energy"] > 0.3:  # ぷるぷるっとねむけを飛ばして、ぴょこっ
        steps += [
            _step(ms(110), eyes="closed", headX=-1, ahoge="2"),
            _step(ms(110), eyes="closed", headX=1, ahoge="1"),
            _step(ms(110), eyes="closed", headX=-1, ahoge="2"),
            _step(ms(160), eyes="open", mouth="open", y=-2, ahoge="1", fx=[["sparkle"]]),
            _step(ms(220), eyes="open", mouth="smile", ahoge="0"),
        ]
    if p["warmth"] > 0.3:  # にっこりして、ハート
        steps.append(_step(ms(800), eyes="happy", mouth="smile", fx=[["heart"]]))
    steps.append(_step(ms(500), eyes="open"))
    return steps


def beckon_timeline(personality) -> list[dict]:
    """手招き（今夜の日記をまだ書いていないとき）：「おいで、おいで」。"""
    p = _p(personality)
    ms = _timer(p)
    reps = 2 + _js_round(2 * p["energy"])  # 元気な子ほどたくさん手をふる
    tilt = 1 if p["warmth"] > 0.3 else 0   # おだやかな子は首をかしげる
    face = {"eyes": "happy", "mouth": "open", "headX": tilt}
    steps = [_step(ms(300), eyes="open", armR="up1")]
    for _ in range(reps):
        steps += [
            _step(ms(260), **face, armR="beckon1"),
            _step(ms(260), **{**face, "mouth": "smile"}, armR="beckon2",
                  ahoge="1" if p["energy"] > 0.3 else "0"),
        ]
    if p["energy"] > 0.3:
        steps.append(_step(ms(180), **face, armR="beckon1", y=-1, fx=[["sparkle"]]))
    if p["support"] > 0.3:  # 「だいじょうぶ、ここにいるよ」と、ゆっくりうなずく
        steps += [
            _step(ms(400), eyes="happy", mouth="smile", headY=1),
            _step(ms(400), eyes="open", mouth="smile"),
        ]
    if p["warmth"] > 0.3:
        steps.append(_step(ms(700), eyes="happy", mouth="smile", headX=tilt, fx=[["heart"]]))
    steps.append(_step(ms(500), eyes="open"))
    return steps


def joy_timeline(personality) -> list[dict]:
    """喜ぶ（「これで完了」を押したとき）：ばんざいしてジャンプ。"""
    p = _p(personality)
    ms = _timer(p)
    jumps = 1 + _js_round(2 * p["energy"])  # 元気な子ほど何度もジャンプ
    height = 1 if p["support"] > 0.5 else 3 - (1 if p["warmth"] > 0.5 else 0)
    up1 = {"armL": "up1", "armR": "up1"}
    up2 = {"armL": "up2", "armR": "up2"}
    steps = [_step(ms(160), eyes="open", mouth="o", **up1)]
    for _ in range(jumps):
        steps += [
            _step(ms(110), eyes="happy", mouth="open", **up1, y=1),
            _step(ms(220), eyes="happy", mouth="open", **up2, y=-height, ahoge="1", fx=[["sparkle"]]),
            _step(ms(140), eyes="happy", mouth="open", **up2, y=-math.ceil(height / 2), ahoge="2"),
        ]
    steps.append(_step(ms(200), eyes="happy", mouth="smile", **up1))
    if p["warmth"] > 0.3:
        steps.append(_step(ms(800), eyes="happy", mouth="smile", fx=[["heart"]]))
    if p["support"] > 0.3:  # 「よくがんばったね」とやさしくうなずく
        steps += [
            _step(ms(400), eyes="closed", mouth="smile", headY=1),
            _step(ms(400), eyes="happy", mouth="smile"),
        ]
    steps.append(_step(ms(600), eyes="happy", mouth="smile"))
    return steps


def routine(mode: str, personality) -> list[dict]:
    """ふだんのくり返し。mode は "waiting"（まだ書いていない）か "happy"（書いた）。

    待っている間は、ときどき手招きとあくび。書いたあとは、のんびりしてときどきあくび。
    """
    idle = idle_timeline(personality)
    if mode == "waiting":
        return [*idle, *beckon_timeline(personality), *idle, *idle,
                *yawn_timeline(personality), *idle]
    calm = [{**step, "state": {**step["state"], "mouth": "smile"}} for step in idle]
    return [*calm, *calm, *calm, *yawn_timeline(personality)]


def state_at(timeline: list[dict], elapsed: float) -> dict:
    """台本の elapsed ミリ秒目の見た目。最後を過ぎたら最後の見た目のまま。"""
    for step in timeline:
        if elapsed < step["ms"]:
            return step["state"]
        elapsed -= step["ms"]
    return timeline[-1]["state"]


def total_ms(timeline: list[dict]) -> int:
    return sum(step["ms"] for step in timeline)


# ---------------------------------------------------------------- さわったときの反応

# 連打：DIZZY_WINDOW_MS ミリ秒のあいだに DIZZY_TAPS 回たたくと、目を回す
DIZZY_TAPS = 5
DIZZY_WINDOW_MS = 1500


def tap_kind(tap_times: list[float]) -> str:
    """たたいた時刻（ミリ秒）の一覧から、"poke"（つつかれた）か "dizzy"（目を回す）を決める。"""
    if not tap_times:
        return "poke"
    last = tap_times[-1]
    recent = [t for t in tap_times if last - t < DIZZY_WINDOW_MS]
    return "dizzy" if len(recent) >= DIZZY_TAPS else "poke"


def poke_timeline(personality) -> list[dict]:
    """1回つつかれた：「わっ」とびっくりして、ぴょこっと跳ねる。"""
    p = _p(personality)
    ms = _timer(p)
    steps = [
        _step(ms(90), eyes="wide", mouth="o", fx=[["pop"]]),
        _step(ms(130), eyes="wide", mouth="o", y=-2, ahoge="1", fx=[["pop"]]),
        _step(ms(120), eyes="open", mouth="o", y=-1, ahoge="2"),
    ]
    if p["energy"] > 0.3:  # 元気な子は、もう1回ぴょん
        steps.append(_step(ms(140), eyes="happy", mouth="open", y=-2, ahoge="1", fx=[["sparkle"]]))
    if p["warmth"] > 0.3:
        steps.append(_step(ms(600), eyes="happy", mouth="smile", fx=[["heart"]]))
    elif p["support"] > 0.3:  # 「どうしたの？」と首をかしげる
        steps.append(_step(ms(600), eyes="open", mouth="smile", headX=1))
    steps.append(_step(ms(400), eyes="happy", mouth="smile"))
    return steps


def dizzy_timeline(personality) -> list[dict]:
    """連打された：目がぐるぐる、頭の上を星が回る。ふらふらしてから、性格ごとに立ち直る。"""
    p = _p(personality)
    ms = _timer(p)
    spins = 3 + _js_round(2 * p["support"])  # 寄り添い型は、ちょっと長めにふらふら
    steps = [_step(ms(140), eyes="dizzy", mouth="o", y=1, fx=[["pop"]])]
    sway = (-1, 0, 1, 0)
    for i in range(spins * 3):
        steps.append(_step(ms(130), eyes="spiral", mouth="wavy", headX=sway[i % 4],
                           ahoge=str(i % 3), fx=[[f"dizzy.{i % 3 + 1}"]]))
    steps += [
        _step(ms(260), eyes="closed", mouth="wavy", headY=1),
        _step(ms(260), eyes="half", mouth="o", fx=[["sweat"]]),
    ]
    if p["energy"] > 0.3:  # ぷるぷるっと頭をふって、元気に復活
        steps += [
            _step(ms(100), eyes="closed", headX=-1, ahoge="2"),
            _step(ms(100), eyes="closed", headX=1, ahoge="1"),
            _step(ms(160), eyes="open", mouth="open", y=-2, fx=[["sparkle"]]),
        ]
    if p["warmth"] > 0.3:  # 「もう〜」と笑ってハート
        steps.append(_step(ms(700), eyes="happy", mouth="smile", fx=[["heart"]]))
    steps.append(_step(ms(500), eyes="open", mouth="smile"))
    return steps


def dangle_timeline(personality) -> list[dict]:
    """つかまれてぶら下がっている間（くり返す）：手をばたばた。"""
    p = _p(personality)
    ms = _timer(p)
    return [
        _step(ms(160), eyes="wide", mouth="o", armL="up1", armR="up2", headX=-1, ahoge="1"),
        _step(ms(160), eyes="wide", mouth="o", armL="up2", armR="up1", headX=1, ahoge="2"),
    ]


def climb_timeline(personality) -> list[dict]:
    """はしごを登っている間（くり返す）：右手・左手を交互に上へ。"""
    p = _p(personality)
    ms = _timer(p)
    face = {"eyes": "squeeze" if p["support"] <= 0.3 else "closed", "mouth": "o"}
    return [
        _step(ms(200), **face, armL="up2", armR="up1", fx=[["sweat"]]),
        _step(ms(200), **face, armL="up1", armR="up2", y=-1, fx=[["sweat"]]),
    ]


def back_timeline(personality) -> list[dict]:
    """登りきって元の場所にもどった：「ふぅ」とひと息、それから性格ごとのしめくくり。"""
    p = _p(personality)
    ms = _timer(p)
    steps = [
        _step(ms(350), eyes="closed", mouth="o", fx=[["sweat"], ["breath.1"]]),
        _step(ms(300), eyes="closed", mouth="smile", fx=[["sweat"]]),
    ]
    if p["energy"] > 0.3:  # 「ただいま！」とばんざい
        steps.append(_step(ms(300), eyes="happy", mouth="open", armL="up2", armR="up2", y=-2, fx=[["sparkle"]]))
    if p["warmth"] > 0.3:
        steps.append(_step(ms(700), eyes="happy", mouth="smile", fx=[["heart"]]))
    if p["support"] > 0.3:  # 「だいじょうぶだよ」とうなずく
        steps += [_step(ms(400), eyes="happy", mouth="smile", headY=1), _step(ms(300), eyes="open", mouth="smile")]
    steps.append(_step(ms(500), eyes="happy", mouth="smile"))
    return steps


# ドラッグして放したあとの「落ちる → はしごで登ってくる」の位置（画面の点＝px）
FALL_GRAVITY = 0.003       # px / ミリ秒²（だんだん速く落ちる）
LADDER_WAIT_MS = 450       # 画面の外に消えてから、はしごが出てくるまで
LADDER_RISE_MS = 350       # はしごが下からのびてくる時間
CLIMB_MAX_MS = 2600        # 登るのにかける時間の上限


def climb_speed(personality) -> float:
    """登る速さ（px / ミリ秒）。元気な子ほど速い。"""
    return 0.22 * tempo_of(_p(personality))


def drop_frame(personality, t: float, start: float, floor: float, home: float) -> dict:
    """放してから t ミリ秒後のダイアの位置と見た目。

    start：放したときのダイアの上端、floor：ここより下に行くと画面から消える、home：元の上端。
    返す phase は "fall"（落ちている）/"wait"（画面の外）/"climb"（登っている）/"done"（もどった）。
    ladder ははしごの上端（出ていないときは None）。
    """
    p = _p(personality)
    distance = max(floor - start, 0)
    fall_ms = math.sqrt(2 * distance / FALL_GRAVITY)
    fallen = {"eyes": "squeeze", "mouth": "open", "armL": "up2", "armR": "up2", "ahoge": "1", "fx": [["sweat"]]}
    if t < fall_ms:
        return {"phase": "fall", "y": _js_round(start + FALL_GRAVITY * t * t / 2),
                "atHome": False, "ladder": None, "state": fallen}
    t -= fall_ms
    if t < LADDER_WAIT_MS + LADDER_RISE_MS:
        rise = max(t - LADDER_WAIT_MS, 0) / LADDER_RISE_MS
        return {"phase": "wait", "y": _js_round(floor), "atHome": True,
                "ladder": _js_round(floor - (floor - home) * rise) if rise > 0 else None, "state": fallen}
    t -= LADDER_WAIT_MS + LADDER_RISE_MS
    speed = max(climb_speed(p), (floor - home) / CLIMB_MAX_MS)  # 長い画面でも長くなりすぎないように
    climb_ms = (floor - home) / speed
    if t < climb_ms:
        return {"phase": "climb", "y": _js_round(floor - speed * t), "atHome": True,
                "ladder": _js_round(home), "state": state_at(climb_timeline(p), t % total_ms(climb_timeline(p)))}
    return {"phase": "done", "y": _js_round(home), "atHome": True, "ladder": None, "state": {"eyes": "open"}}


def ladder_rows(height: int) -> list[str]:
    """はしごのドット絵（幅48・高さ height ドット）。R=木の色、r=影、K=線。"""
    rows = []
    for y in range(height):
        row = ["."] * 48
        if y % 6 == 2:
            row[12:36] = ["K"] + ["R"] * 22 + ["K"]
        elif y % 6 == 3:
            row[12:36] = ["K"] + ["r"] * 22 + ["K"]
        for x, c in ((11, "K"), (12, "R"), (13, "r"), (14, "K"), (33, "K"), (34, "R"), (35, "r"), (36, "K")):
            row[x] = c
        rows.append("".join(row))
    if rows:
        rows[0] = rows[0][:11] + "KKKK" + rows[0][15:33] + "KKKK" + rows[0][37:]
    return rows


# ---------------------------------------------------------------- のぞき込み（記入欄の上の縁から）
# ふだんのダイアは、記入欄の上の縁から顔と手だけを出して「のぞき込んで」いる。
# 体は記入欄のうしろにかくれていて、腕を使う動き（手招き・あくび・ばんざい など）のときだけ
# 体をぐっと持ち上げて、腕まで見せる。
# 絵は幅48・高さ PEEK_HEIGHT ドット。上から PEEK_EDGE ドット目が記入欄の上の縁の高さ。

PEEK_EDGE = 34      # 記入欄の上の縁（この行から下は記入欄のうしろ＝見えない）
PEEK_HEIGHT = 37    # 縁にかけた手の指先が、記入欄の枠に少しかかる分だけ下まで描く
PEEK_SINK = 9       # ふだんの沈み具合（全身の絵の25行目＝あごの下が、ちょうど縁に来る）
PEEK_RISE = 8       # 腕を使う動きのときに、体を持ち上げる量（ドット）
PEEK_STEP_MS = 80   # 体を持ち上げる・沈めるときの、途中の1コマの長さ
# 縁にかけた手（左右とも同じ形）。s=肌のかげ
PEEK_HAND = (".KKKK.", "KSSSSK", "KsSsSK", "KSSSSK", ".KKKK.")
PEEK_HAND_X = {"armL": 9, "armR": 33}  # 左手・右手の左端
PEEK_HAND_TOP = PEEK_EDGE - 2


def peek_rise(state: dict) -> int:
    """この見た目のとき、体をどれだけ持ち上げるか。腕を使っていれば PEEK_RISE。"""
    if "rise" in state:
        return state["rise"]
    arms_used = any(state.get(arm, "down") != "down" for arm in ("armL", "armR"))
    return PEEK_RISE if arms_used else 0


def peek_timeline(timeline: list[dict]) -> list[dict]:
    """台本を「のぞき込み」用にする。体を持ち上げる・沈めるところに、途中の1コマをはさむ。"""
    out: list[dict] = []
    previous = 0
    for step in timeline:
        rise = peek_rise(step["state"])
        if rise != previous:
            out.append({"ms": PEEK_STEP_MS, "state": {**step["state"], "rise": (rise + previous) // 2}})
        out.append({"ms": step["ms"], "state": {**step["state"], "rise": rise}})
        previous = rise
    return out


def peek_grid(sprite: dict, state: dict) -> list[list[str]]:
    """のぞき込んでいるダイアの文字の地図（幅48・高さ PEEK_HEIGHT）。"""
    full = compose_grid(sprite, state)
    size = sprite["size"]
    offset = PEEK_SINK - peek_rise(state)
    grid = []
    for y in range(PEEK_HEIGHT):
        source = y - offset
        if y < PEEK_EDGE and 0 <= source < size:
            grid.append(full[source][:])
        else:
            grid.append(["."] * size)
    # 腕を使っていない側の手は、記入欄の縁にちょこんとかける
    for arm, left in PEEK_HAND_X.items():
        if state.get(arm, "down") != "down":
            continue
        for ry, row in enumerate(PEEK_HAND):
            for rx, c in enumerate(row):
                if c != ".":
                    grid[PEEK_HAND_TOP + ry][left + rx] = c
    return grid


def peek_home_offset(state: dict | None = None) -> int:
    """のぞき込みの絵の上端から、全身の絵の上端までの差（ドット）。はしごで登って帰る位置に使う。"""
    return PEEK_SINK - (peek_rise(state) if state else 0)


# ---------------------------------------------------------------- せりふの文字送り
# ゲームのように、せりふを1文字ずつ出す（音は出さない）。

TYPE_MS = 45          # ふつうの文字の間隔
TYPE_COMMA_MS = 180   # 「、」のあと
TYPE_STOP_MS = 320    # 「。」「！」「？」のあと
COMMA_CHARS = "、，,"
STOP_CHARS = "。！？!?…♪"


def typing_delays(text: str) -> list[int]:
    """i 文字目を出してから i+1 文字目を出すまでの待ち時間（ミリ秒）。最後は 0。"""
    chars = list(text)
    delays = []
    for i, c in enumerate(chars):
        if i == len(chars) - 1:
            delays.append(0)
        elif c in STOP_CHARS and chars[i + 1] not in STOP_CHARS + "」』）)":
            delays.append(TYPE_STOP_MS)
        elif c in COMMA_CHARS:
            delays.append(TYPE_COMMA_MS)
        else:
            delays.append(TYPE_MS)
    return delays
