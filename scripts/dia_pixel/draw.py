"""ダイアのドット絵パーツを作る（作成用スクリプト）。"""
import json, math, sys
from PIL import Image

N = 64
PALETTE = {
 'K': '#2b2346', 'H': '#f1effb', 'h': '#c9c6ec', 'g': '#a9a8e2', 'b': '#8e9cf0', 'v': '#6a6fd6',
 'S': '#fdebe2', 's': '#f2c8bd', 'P': '#f6a8b6', 'E': '#33287a', 'e': '#6c58d8', 'L': '#b8a8ff',
 'W': '#ffffff', 'M': '#7d2440', 'm': '#ec7486', 'J': '#f6f6fc', 'j': '#cfcfe6', 'D': '#2e2c3e',
 'd': '#4d4a66', 'A': '#8c7cf4', 'a': '#5a49c8', 'T': '#bfe6ff',
}

class G:
    def __init__(s, w=N, h=N): s.w, s.h = w, h; s.p = [['.'] * w for _ in range(h)]
    def set(s, x, y, c):
        if 0 <= x < s.w and 0 <= y < s.h: s.p[y][x] = c
    def get(s, x, y): return s.p[y][x] if 0 <= x < s.w and 0 <= y < s.h else '.'
    def ell(s, cx, cy, rx, ry, c, only=None):
        for y in range(s.h):
            for x in range(s.w):
                if ((x + .5 - cx) / rx) ** 2 + ((y + .5 - cy) / ry) ** 2 <= 1:
                    if only is None or s.p[y][x] in only: s.p[y][x] = c
    def rect(s, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): s.set(x, y, c)
    def poly(s, pts, c, only=None):
        for y in range(s.h):
            for x in range(s.w):
                px, py = x + .5, y + .5; inside = False; j = len(pts) - 1
                for i in range(len(pts)):
                    xi, yi = pts[i]; xj, yj = pts[j]
                    if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi: inside = not inside
                    j = i
                if inside and (only is None or s.p[y][x] in only): s.p[y][x] = c
    def pix(s, ox, oy, rows, transparent='.'):
        for dy, row in enumerate(rows):
            for dx, c in enumerate(row):
                if c != transparent and c != ' ': s.set(ox + dx, oy + dy, c)
    def rows(s): return [''.join(r) for r in s.p]
