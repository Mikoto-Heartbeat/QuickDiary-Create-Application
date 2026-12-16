"""ダイア 48×48・全身（2頭身）のパーツ。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from draw import PALETTE
from draw import G as _G

PALETTE['k'] = '#8781cf'
PALETTE['Y'] = '#ffd75e'  # 目を回したときの星
PALETTE['R'] = '#b07a4a'  # はしご
PALETTE['r'] = '#7c5230'  # はしごの影
N = 48
def G(): return _G(N, N)

EDGE = {14: 17, 15: 15, 16: 14, 17: 13, 18: 12, 19: 13, 20: 14, 21: 13, 22: 12, 23: 13, 24: 14, 25: 15,
        26: 13, 27: 12, 28: 12, 29: 13, 30: 12, 31: 13, 32: 14, 33: 15, 34: 17}

def outline(g):
    snap = [r[:] for r in g.p]
    for y in range(g.h):
        for x in range(g.w):
            if snap[y][x] == '.' and any(0 <= x+dx < g.w and 0 <= y+dy < g.h and snap[y+dy][x+dx] != '.' for dx, dy in ((1,0),(-1,0),(0,1),(0,-1))):
                g.p[y][x] = 'K'
    return g

def tips(g, y_from, y_blue, xs):
    for y in range(y_from, 48):
        for x in xs:
            if g.get(x, y) in 'Hh': g.set(x, y, 'g' if y < y_blue else 'b')

def hair_back():
    g = G()
    g.poly([(9, 13), (15, 13), (15, 28), (11, 29), (8, 26)], 'H')
    g.poly([(33, 13), (39, 13), (40, 26), (37, 29), (33, 28)], 'H')
    tips(g, 22, 26, range(48))
    return g

def body():
    g = G()
    # 足（黒いニーハイ）とくつ
    g.rect(19, 37, 21, 43, 'D'); g.rect(27, 37, 29, 43, 'D')
    g.rect(19, 37, 21, 38, 'S'); g.rect(27, 37, 29, 38, 'S')
    g.pix(17, 43, ['JJJJJ', 'JJJjj']); g.pix(26, 43, ['JJJJJ', 'jjJJJ'])
    g.set(20, 43, 'K'); g.set(28, 43, 'K')
    # スカート
    g.poly([(18, 33), (30, 33), (32, 37.5), (16, 37.5)], 'D')
    g.rect(20, 35, 28, 35, 'd')
    # パーカー（大きめ、すそが広い）
    g.poly([(18, 24), (30, 24), (33, 35), (15, 35)], 'J')
    g.poly([(21, 24), (27, 24), (26, 35), (22, 35)], 'D')       # 中の黒い服
    g.rect(24, 25, 24, 34, 'd')                                     # ファスナー
    g.rect(22, 29, 26, 29, 'a'); g.set(24, 29, 'A')                # むねのベルト
    g.rect(16, 34, 20, 34, 'j'); g.rect(28, 34, 32, 34, 'j')       # すその影
    g.ell(24, 24.5, 7, 2, 'j')                                      # フードのえり
    return outline(g)

def face():
    g = G(); g.ell(24, 16.5, 9.5, 7.5, 'S'); return g

def hair_front():
    g = G()
    g.ell(24, 12.5, 15, 11, 'H')
    for x in range(14, 35):
        for y in range(EDGE[x], 48):
            if g.get(x, y) == 'H': g.set(x, y, '.')
    # 顔の両わきの髪（毛先は外はね）
    g.poly([(9, 12), (15, 12), (15, 22), (13, 26), (8, 26), (10, 22)], 'H')
    g.poly([(33, 12), (39, 12), (38, 22), (40, 26), (35, 26), (33, 22)], 'H')
    for x in range(14, 35): g.set(x, EDGE[x] - 1, 'h')
    for x, y in ((19, 6), (19, 7), (18, 8), (25, 5), (25, 6), (25, 7), (30, 7), (31, 8), (11, 14), (11, 15), (10, 16), (37, 14), (37, 15), (38, 16)):
        g.set(x, y, 'h')
    tips(g, 20, 23, list(range(16)) + list(range(33, 48)))
    g.pix(14, 4, ['..WWW', 'WWW..'])
    return g

def clip():
    g = G()
    g.pix(31, 4, ['..A..', '.AAA.', 'AAWAA', '.AaA.', '.a.a.'])
    g.pix(35, 7, ['D', 'D'])
    return g

AHOGE = {'0': ['.HH.', 'H..H', '...H', '..H.'],
         '1': ['..HH', '.H..H', '....H', '..HH.'],
         '2': ['HH..', '..H.', '..H.', '..H.']}
def ahoge(k):
    g = G(); g.pix(22, 0, AHOGE[k]); return g

# 目は 4×4（ハイライト1ドット）。小さくても表情が読めるよう、形をはっきり変える
EYES = {
 'open':    ['KKKK', 'EWeE', 'EeeE', 'ELLE'],
 'half':    ['....', 'KKKK', 'EeeE', 'ELLE'],
 'sleepy':  ['....', '....', 'KKKK', 'ELLE'],
 'closed':  ['....', '....', 'K..K', '.KK.'],
 'squeeze': ['K...', '.KK.', '...K', '.KK.'],
 'happy':   ['....', '.KK.', 'K..K', '....'],
 'wide':    ['.KK.', 'KWeK', 'KeeK', '.KK.'],   # びっくり（まんまる）
 'dizzy':   ['K..K', '.KK.', '.KK.', 'K..K'],   # 目を回す（ばってん）
 'spiral':  ['.KK.', 'K..K', 'K.KK', '.K..'],   # 目を回す（ぐるぐる）
}
def eyes(kind):
    g = G(); rows = EYES[kind]
    g.pix(17, 15, rows)
    g.pix(27, 15, [r[::-1] for r in rows] if kind == 'squeeze' else rows)
    return g

MOUTHS = {'smile': ['K.K', '.K.'], 'o': ['.K.', 'KMK', '.K.'], 'yawn1': ['KKK', 'KMK', 'KKK'],
          'yawn': ['.KK.', 'KMMK', 'KMmK', 'KmmK', '.KK.'], 'open': ['KKK', 'KmK', '.K.'],
          'wavy': ['.K.K.', 'K.K.K']}  # 目を回したときの、ふにゃっとした口
def mouth(kind):
    g = G(); rows = MOUTHS[kind]; g.pix(24 - len(rows[0]) // 2, 20, rows); return g

def blush():
    g = G(); g.pix(14, 19, ['PP']); g.pix(32, 19, ['PP']); return g

# 手の位置（画面の左の腕として描き、右の腕は左右反転して作る）
ARM_POSES = {
    'mouth1': (17.275, 31.1, 'fist'), 'mouth2': (19.55, 26.2, 'fist'), 'mouth3': (21.5, 22.0, 'fist'),
    'up1': (8.0, 20.0, 'open'), 'up2': (6.0, 12.0, 'open'),
    'beckon1': (6.0, 18.0, 'open'), 'beckon2': (7.0, 21.0, 'curl'),
}

def arm(side, kind):
    """side='L'（画面の左）/'R'。kind='down' / ARM_POSES のどれか"""
    g = G()
    if kind == 'down':
        g.poly([(17, 25), (19, 27), (17, 35), (13, 35), (14, 28)], 'J')
        g.rect(13, 34, 17, 35, 'D'); g.rect(14, 36, 16, 37, 'S')
    else:
        hx, hy, hand = ARM_POSES[kind]
        if hand != 'fist':
            # 手が肩より上：そでは肩から手首へ
            # 肩から手首まで、太さ一定のそでにする（腕の向きに直角な方向へ広げる）
            sx, sy = 17.5, 26.5
            dx, dy = hx - sx, hy + 2 - sy
            length = (dx * dx + dy * dy) ** 0.5
            nx, ny = -dy / length * 2.3, dx / length * 2.3
            g.poly([(sx + nx, sy + ny), (sx - nx, sy - ny), (hx - nx, hy + 2 - ny), (hx + nx, hy + 2 + ny)], 'J')
            g.ell(hx + 0.2, hy + 2, 2.3, 1.4, 'D')
            if hand == 'open': g.ell(hx, hy - 0.2, 2, 2.2, 'S'); g.set(round(hx) - 1, round(hy) - 2, 'S')
            elif hand == 'curl': g.ell(hx + 0.5, hy, 1.8, 1.5, 'S'); g.set(round(hx) + 1, round(hy) - 1, 's')
        else:  # 口元へ持っていくグー
            g.poly([(17, 25), (19, 28), (hx + 2, hy - 0.5), (hx - 2, hy - 1.5), (13, 30)], 'J')
            g.ell(hx, hy - 1.5, 2.5, 1.5, 'D')
            g.ell(hx + 0.5, hy + 0.5, 2, 1.8, 'S')
    if side == 'R':
        g.p = [r[::-1] for r in g.p]
        g.p = [r[1:] + ['.'] for r in g.p]  # 48 幅で中心 24 に合わせる
    return outline(g)

def tear():
    g = G(); g.pix(31, 14, ['T', 'T']); return g
def breath(n):
    g = G()
    for x, y in [(34, 21), (37, 18), (40, 15)][:n]: g.pix(x, y, ['.L.', 'L.L', '.L.'])
    return g
def heart():
    g = G(); g.pix(36, 10, ['PP.PP', 'PWPPP', '.PPP.', '..P..']); return g
def sparkle():
    g = G(); g.pix(2, 25, ['.A.', 'AWA', '.A.']); g.pix(43, 23, ['.A.', 'AWA', '.A.']); g.pix(38, 2, ['A']); return g

# 目を回したとき、頭のまわりを回る星（3コマで1周）
def dizzy(frame):
    import math
    g = G()
    for i in range(3):
        a = (i + frame / 3) * 2 * math.pi / 3
        x, y = round(24 + 17 * math.cos(a)) - 2, round(3.5 + 2 * math.sin(a)) - 2
        g.pix(x, y, ['..Y..', '.YYY.', 'YYWYY', '.YYY.', '..Y..'])
    return g
def sweat():
    g = G(); g.pix(12, 9, ['.T', 'TT', 'TW', '.T']); return g
def pop():
    """つつかれたときの「！」"""
    g = G(); g.pix(38, 3, ['MM', 'MM', 'MM', '..', 'MM']); return g
