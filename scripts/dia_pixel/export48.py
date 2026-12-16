"""ダイアのドット絵パーツを JSON にする。使い方: python3 scripts/dia_pixel/export48.py > assets/dia/sprite.json"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from parts48 import *


def crop(g):
    pts = [(x, y) for y in range(N) for x in range(N) if g.p[y][x] != '.']
    x0 = min(p[0] for p in pts); x1 = max(p[0] for p in pts); y0 = min(p[1] for p in pts); y1 = max(p[1] for p in pts)
    return {'x': x0, 'y': y0, 'rows': [''.join(g.p[y][x0:x1 + 1]) for y in range(y0, y1 + 1)]}
parts = {'hairBack': crop(hair_back()), 'body': crop(body()), 'face': crop(face()), 'blush': crop(blush()),
         'hairFront': crop(hair_front()), 'clip': crop(clip()), 'tear': crop(tear()), 'heart': crop(heart()), 'sparkle': crop(sparkle())}
for k in EYES: parts['eyes.' + k] = crop(eyes(k))
for k in MOUTHS: parts['mouth.' + k] = crop(mouth(k))
for k in AHOGE: parts['ahoge.' + k] = crop(ahoge(k))
for side in 'LR':
    for k in ('down', *ARM_POSES): parts[f'arm{side}.{k}'] = crop(arm(side, k))
for i in (1, 2, 3): parts[f'breath.{i}'] = crop(breath(i))
for i in (1, 2, 3): parts[f'dizzy.{i}'] = crop(dizzy(i - 1))
parts['sweat'] = crop(sweat()); parts['pop'] = crop(pop())
for k, v in parts.items():
    if not k.startswith('ahoge.'): v['y'] += 2
print(json.dumps({'size': N, 'palette': PALETTE, 'hair': 'Hhgbk', 'skin': 'SsP', 'parts': parts}, ensure_ascii=False, separators=(',', ':')))
