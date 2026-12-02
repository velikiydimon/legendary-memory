# -*- coding: utf-8 -*-
"""CS 2D - маленький top-down шутер в духе Counter-Strike.

Только боты, раунды, бомба, закупка, рагдолл и кровь.
Запуск: python main.py
Самопроверка: python main.py --selftest
"""
import heapq
import math
import os
import random
import sys
from array import array

import pygame
from pygame.math import Vector2

TILE = 64
MAP_W, MAP_H = 44, 28
SCREEN_W, SCREEN_H = 1280, 720
FPS = 60
ROUND_TIME = 115
BOMB_TIME = 40
FREEZE_TIME = 3
BUY_TIME = 15
WIN_SCORE = 8

CT_COLOR = (86, 148, 214)
T_COLOR = (214, 158, 82)
CT_DARK = (46, 88, 134)
T_DARK = (132, 88, 42)
SKIN = (206, 172, 138)
BLOOD = (150, 12, 12)
BLOOD_DARK = (96, 6, 6)
WHITE = (235, 235, 235)
GRAY = (150, 150, 155)


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def angdiff(a, b):
    return (a - b + math.pi) % math.tau - math.pi


def length(v):
    return math.hypot(v.x, v.y)


def seg_circle(p1, p2, c, r):
    """Пересекает ли отрезок p1-p2 окружность c,r."""
    d = p2 - p1
    fx = p1.x - c.x
    fy = p1.y - c.y
    a = d.x * d.x + d.y * d.y
    if a == 0:
        return (p1.x - c.x) ** 2 + (p1.y - c.y) ** 2 <= r * r
    b = 2 * (fx * d.x + fy * d.y)
    cc = fx * fx + fy * fy - r * r
    disc = b * b - 4 * a * cc
    if disc < 0:
        return False
    disc = math.sqrt(disc)
    t1 = (-b - disc) / (2 * a)
    t2 = (-b + disc) / (2 * a)
    return (0 <= t1 <= 1) or (0 <= t2 <= 1) or (t1 < 0 and t2 > 1)


def ray_circle(origin, direction, center, radius):
    """Расстояние вдоль луча до окружности или None."""
    oc = center - origin
    tca = oc.dot(direction)
    if tca < 0:
        return None
    d2 = oc.length_squared() - tca * tca
    r2 = radius * radius
    if d2 > r2:
        return None
    thc = math.sqrt(r2 - d2)
    t = tca - thc
    if t < 0:
        t = tca + thc
    return t if t >= 0 else None


WEAPONS = {
    "knife": dict(name="Нож", slot=0, price=0, dmg=55, rate=0.42, mag=0, reserve=0,
                  reload=0, spread=0.0, move=0.0, heat=0.0, range=66, auto=False,
                  reward=1500, sound="knife", speed=250, force=240, pellets=1),
    "glock": dict(name="Glock-18", slot=1, price=200, dmg=23, rate=0.17, mag=20, reserve=80,
                  reload=1.7, spread=0.020, move=0.020, heat=0.0022, range=950, auto=False,
                  reward=300, sound="pistol", speed=238, force=170, pellets=1),
    "usp": dict(name="USP", slot=1, price=200, dmg=29, rate=0.18, mag=12, reserve=48,
                reload=1.7, spread=0.016, move=0.018, heat=0.0024, range=1000, auto=False,
                reward=300, sound="pistol", speed=238, force=190, pellets=1),
    "deagle": dict(name="Desert Eagle", slot=1, price=700, dmg=54, rate=0.30, mag=7, reserve=35,
                   reload=2.1, spread=0.014, move=0.030, heat=0.006, range=1200, auto=False,
                   reward=300, sound="deagle", speed=232, force=330, pellets=1),
    "mp5": dict(name="MP5", slot=2, price=1500, dmg=26, rate=0.072, mag=30, reserve=120,
                reload=2.0, spread=0.024, move=0.018, heat=0.0020, range=900, auto=True,
                reward=600, sound="smg", speed=232, force=160, pellets=1),
    "nova": dict(name="Nova", slot=2, price=1200, dmg=19, rate=0.85, mag=8, reserve=32,
                 reload=2.3, spread=0.105, move=0.020, heat=0.0, range=620, auto=False,
                 reward=900, sound="shotgun", speed=224, force=120, pellets=8),
    "ak47": dict(name="AK-47", slot=2, price=2700, dmg=36, rate=0.100, mag=30, reserve=90,
                 reload=2.4, spread=0.018, move=0.034, heat=0.0034, range=1250, auto=True,
                 reward=300, sound="rifle", speed=218, force=260, pellets=1),
    "m4a1": dict(name="M4A1", slot=2, price=3100, dmg=33, rate=0.088, mag=30, reserve=90,
                 reload=2.2, spread=0.015, move=0.028, heat=0.0028, range=1250, auto=True,
                 reward=300, sound="rifle", speed=222, force=240, pellets=1),
    "awp": dict(name="AWP", slot=2, price=4750, dmg=115, rate=1.45, mag=5, reserve=20,
                reload=3.4, spread=0.004, move=0.16, heat=0.02, range=2200, auto=False,
                reward=100, sound="awp", speed=198, force=620, pellets=1),
}

GRENADES = {
    "he": dict(name="Осколочная", price=300, fuse=1.7),
    "flash": dict(name="Световая", price=200, fuse=1.5),
    "smoke": dict(name="Дымовая", price=300, fuse=1.7),
}


def buy_items(team):
    rifle = "ak47" if team == "T" else "m4a1"
    return [
        ("armor", "Бронежилет", 650),
        ("deagle", "Desert Eagle", 700),
        ("nova", "Дробовик Nova", 1200),
        ("mp5", "MP5", 1500),
        (rifle, WEAPONS[rifle]["name"], WEAPONS[rifle]["price"]),
        ("awp", "AWP", 4750),
        ("he", "Осколочная граната", 300),
        ("flash", "Световая граната", 200),
        ("smoke", "Дымовая граната", 300),
    ]


def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


class Fonts:
    def __init__(self):
        names = ["arial", "dejavusans", "liberationsans", "segoeui"]
        regular = resource_path(os.path.join("assets", "DejaVuSans.ttf"))
        bold = resource_path(os.path.join("assets", "DejaVuSans-Bold.ttf"))

        def make(size, is_bold=False):
            path = bold if is_bold and os.path.exists(bold) else regular
            if os.path.exists(path):
                return pygame.font.Font(path, size)
            return pygame.font.SysFont(names, size, bold=is_bold)

        self.small = make(16)
        self.mid = make(21)
        self.big = make(34, True)
        self.huge = make(64, True)
        self.site = make(44, True)


def draw_text(surf, font, s, color, pos, center=False, shadow=True):
    if shadow:
        img = font.render(s, True, (0, 0, 0))
        r = img.get_rect()
        if center:
            r.center = (int(pos[0]) + 2, int(pos[1]) + 2)
        else:
            r.topleft = (int(pos[0]) + 2, int(pos[1]) + 2)
        surf.blit(img, r)
    img = font.render(s, True, color)
    r = img.get_rect()
    if center:
        r.center = (int(pos[0]), int(pos[1]))
    else:
        r.topleft = (int(pos[0]), int(pos[1]))
    surf.blit(img, r)
    return r


class GameMap:
    def __init__(self, fonts):
        self.w, self.h = MAP_W, MAP_H
        self.grid = [[0] * self.w for _ in range(self.h)]
        self._build()
        self.pixel_w = self.w * TILE
        self.pixel_h = self.h * TILE
        self.sites = {"A": pygame.Rect(1, 1, 13, 7), "B": pygame.Rect(31, 20, 12, 7)}
        self.site_points = {k: self._points_in(v) for k, v in self.sites.items()}
        self.t_spawns = self._points_in(pygame.Rect(2, 21, 8, 5))
        self.ct_spawns = self._points_in(pygame.Rect(34, 1, 8, 6))
        self.mid_points = self._points_in(pygame.Rect(17, 9, 11, 10))
        self.surface = self._render(fonts)
        self.minimap = pygame.transform.smoothscale(self.surface, (264, 168))

    def _build(self):
        g = self.grid
        for x in range(self.w):
            g[0][x] = 1
            g[self.h - 1][x] = 1
        for y in range(self.h):
            g[y][0] = 1
            g[y][self.w - 1] = 1

        def hwall(y, x1, x2, gaps=()):
            for x in range(x1, x2 + 1):
                if x not in gaps:
                    g[y][x] = 1

        def vwall(x, y1, y2, gaps=()):
            for y in range(y1, y2 + 1):
                if y not in gaps:
                    g[y][x] = 1

        def rect(x, y, w, h):
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    g[yy][xx] = 1

        # Точка A (слева сверху), два широких входа
        hwall(8, 0, 14, gaps={5, 6, 10})
        vwall(14, 0, 8)
        # Точка B (справа снизу)
        hwall(19, 30, 43, gaps={33, 37, 38})
        vwall(30, 19, 27)
        # Центр карты
        vwall(21, 9, 18, gaps={12, 13, 16})
        hwall(13, 17, 27, gaps={21, 22, 25})
        # Укрытия и ящики
        rect(5, 11, 2, 2)
        rect(5, 16, 2, 1)
        rect(10, 12, 2, 1)
        rect(36, 3, 2, 2)
        rect(39, 12, 2, 2)
        rect(18, 3, 2, 2)
        rect(26, 22, 2, 2)
        rect(12, 23, 2, 1)
        rect(33, 9, 2, 1)
        rect(8, 9, 1, 2)
        rect(35, 16, 1, 2)

    def _points_in(self, rect):
        pts = []
        for y in range(rect.y, rect.y + rect.h):
            for x in range(rect.x, rect.x + rect.w):
                if 0 <= x < self.w and 0 <= y < self.h and not self.grid[y][x]:
                    pts.append(Vector2(x * TILE + TILE / 2, y * TILE + TILE / 2))
        return pts

    def _render(self, fonts):
        surf = pygame.Surface((self.pixel_w, self.pixel_h))
        rnd = random.Random(7)
        surf.fill((38, 40, 44))
        for y in range(self.h):
            for x in range(self.w):
                r = pygame.Rect(x * TILE, y * TILE, TILE, TILE)
                if self.grid[y][x]:
                    pygame.draw.rect(surf, (74, 77, 84), r)
                    pygame.draw.line(surf, (96, 99, 107), r.topleft, r.topright, 3)
                    pygame.draw.line(surf, (96, 99, 107), r.topleft, r.bottomleft, 3)
                    pygame.draw.line(surf, (52, 54, 60), r.bottomleft, r.bottomright, 3)
                    pygame.draw.line(surf, (52, 54, 60), r.topright, r.bottomright, 3)
                    if y + 1 < self.h and not self.grid[y + 1][x]:
                        pygame.draw.rect(surf, (40, 40, 44), (r.x, r.bottom, TILE, 7))
                else:
                    base = 47 + rnd.randint(-3, 3)
                    pygame.draw.rect(surf, (base, base + 2, base + 5), r)
                    pygame.draw.rect(surf, (42, 44, 48), r, 1)
        for key, rect in self.sites.items():
            area = pygame.Rect(rect.x * TILE, rect.y * TILE, rect.w * TILE, rect.h * TILE)
            tint = pygame.Surface(area.size)
            tint.fill((86, 74, 44) if key == "A" else (74, 66, 46))
            tint.set_alpha(90)
            surf.blit(tint, area.topleft)
            pygame.draw.rect(surf, (190, 158, 72), area, 4)
            draw_text(surf, fonts.site, key, (230, 200, 110), area.center, center=True)
        return surf

    def wall(self, tx, ty):
        if tx < 0 or ty < 0 or tx >= self.w or ty >= self.h:
            return True
        return self.grid[ty][tx] == 1

    def collides(self, x, y, r):
        minx = int((x - r) // TILE)
        maxx = int((x + r) // TILE)
        miny = int((y - r) // TILE)
        maxy = int((y + r) // TILE)
        for ty in range(miny, maxy + 1):
            for tx in range(minx, maxx + 1):
                if self.wall(tx, ty):
                    nx = clamp(x, tx * TILE, (tx + 1) * TILE)
                    ny = clamp(y, ty * TILE, (ty + 1) * TILE)
                    if (x - nx) ** 2 + (y - ny) ** 2 < r * r:
                        return True
        return False

    def move(self, pos, r, delta):
        nx = pos.x + delta.x
        if not self.collides(nx, pos.y, r):
            pos.x = nx
        ny = pos.y + delta.y
        if not self.collides(pos.x, ny, r):
            pos.y = ny
        return pos

    def push_out(self, pos, r):
        for _ in range(3):
            minx = int((pos.x - r) // TILE)
            maxx = int((pos.x + r) // TILE)
            miny = int((pos.y - r) // TILE)
            maxy = int((pos.y + r) // TILE)
            moved = False
            for ty in range(miny, maxy + 1):
                for tx in range(minx, maxx + 1):
                    if self.wall(tx, ty):
                        nx = clamp(pos.x, tx * TILE, (tx + 1) * TILE)
                        ny = clamp(pos.y, ty * TILE, (ty + 1) * TILE)
                        dx, dy = pos.x - nx, pos.y - ny
                        d2 = dx * dx + dy * dy
                        if d2 < r * r:
                            if d2 < 0.001:
                                dx, dy, d2 = 0, -1, 1
                            d = math.sqrt(d2)
                            push = (r - d) + 0.01
                            pos.x += dx / d * push
                            pos.y += dy / d * push
                            moved = True
            if not moved:
                break
        return pos

    def raycast(self, x, y, dx, dy, max_dist=3000):
        ln = math.hypot(dx, dy)
        if ln == 0:
            return 0.0, Vector2(x, y)
        dx, dy = dx / ln, dy / ln
        tx, ty = int(x // TILE), int(y // TILE)
        if self.wall(tx, ty):
            return 0.0, Vector2(x, y)
        step_x = 1 if dx > 0 else -1
        step_y = 1 if dy > 0 else -1
        tdx = abs(TILE / dx) if dx != 0 else float("inf")
        tdy = abs(TILE / dy) if dy != 0 else float("inf")
        if dx > 0:
            tmx = ((tx + 1) * TILE - x) / dx
        elif dx < 0:
            tmx = (x - tx * TILE) / (-dx)
        else:
            tmx = float("inf")
        if dy > 0:
            tmy = ((ty + 1) * TILE - y) / dy
        elif dy < 0:
            tmy = (y - ty * TILE) / (-dy)
        else:
            tmy = float("inf")
        dist = 0.0
        for _ in range(512):
            if tmx < tmy:
                dist = tmx
                tmx += tdx
                tx += step_x
            else:
                dist = tmy
                tmy += tdy
                ty += step_y
            if dist > max_dist:
                return max_dist, Vector2(x + dx * max_dist, y + dy * max_dist)
            if self.wall(tx, ty):
                return dist, Vector2(x + dx * dist, y + dy * dist)
        return max_dist, Vector2(x + dx * max_dist, y + dy * max_dist)

    def line_clear(self, a, b, r=15):
        d = (b - a).length()
        steps = max(1, int(d / 18))
        for i in range(steps + 1):
            p = a.lerp(b, i / steps)
            if self.collides(p.x, p.y, r):
                return False
        return True


class Pathfinder:
    DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]

    def __init__(self, gmap):
        self.map = gmap

    def _walk(self, x, y):
        return not self.map.wall(x, y)

    def _nearest(self, tx, ty):
        if self._walk(tx, ty):
            return tx, ty
        for r in range(1, 5):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if self._walk(tx + dx, ty + dy):
                        return tx + dx, ty + dy
        return None

    def find(self, start, goal):
        s = self._nearest(int(start.x // TILE), int(start.y // TILE))
        g = self._nearest(int(goal.x // TILE), int(goal.y // TILE))
        if s is None or g is None:
            return []
        if s == g:
            return [Vector2(goal.x, goal.y)]
        open_heap = [(0, s)]
        came = {s: None}
        cost = {s: 0}
        while open_heap:
            _, cur = heapq.heappop(open_heap)
            if cur == g:
                break
            for dx, dy in self.DIRS:
                nx, ny = cur[0] + dx, cur[1] + dy
                if not self._walk(nx, ny):
                    continue
                if dx and dy and (not self._walk(cur[0] + dx, cur[1]) or not self._walk(cur[0], cur[1] + dy)):
                    continue
                nc = cost[cur] + (1.414 if dx and dy else 1.0)
                if (nx, ny) not in cost or nc < cost[(nx, ny)]:
                    cost[(nx, ny)] = nc
                    h = math.hypot(g[0] - nx, g[1] - ny)
                    heapq.heappush(open_heap, (nc + h, (nx, ny)))
                    came[(nx, ny)] = cur
        if g not in came:
            return []
        cells = []
        cur = g
        while cur is not None:
            cells.append(cur)
            cur = came[cur]
        cells.reverse()
        pts = [Vector2(start.x, start.y)]
        pts += [Vector2(x * TILE + TILE / 2, y * TILE + TILE / 2) for x, y in cells[1:]]
        if len(pts) > 1:
            pts[-1] = Vector2(goal.x, goal.y)
        # string pulling
        out = [pts[0]]
        i = 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            while j > i + 1 and not self.map.line_clear(pts[i], pts[j], 16):
                j -= 1
            out.append(pts[j])
            i = j
        return out


class Audio:
    SR = 22050

    def __init__(self):
        self.enabled = False
        self.sounds = {}
        self.listener = Vector2()
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(self.SR, -16, 1, 256)
            pygame.mixer.set_num_channels(32)
            self.enabled = True
        except Exception as exc:
            print("Звук отключён:", exc)
            return
        names = ["pistol", "deagle", "smg", "rifle", "shotgun", "awp", "knife", "dry",
                 "hit", "kill", "beep", "plant", "defuse", "explode", "flash", "smoke",
                 "bounce", "step", "ui", "death"]
        for name in names:
            try:
                self.sounds[name] = self._make(name)
            except Exception as exc:
                print("synth", name, exc)

    def _sound(self, samples):
        data = array("h", (int(clamp(v, -1, 1) * 32767) for v in samples))
        return pygame.mixer.Sound(buffer=data.tobytes())

    def _make(self, name):
        sr = self.SR
        rnd = random.Random(hash(name) & 0xFFFF)
        pars = {
            "pistol": (0.20, 22, 210, 0.85, 0.50),
            "deagle": (0.30, 15, 150, 1.05, 0.40),
            "smg": (0.16, 26, 190, 0.80, 0.55),
            "rifle": (0.32, 14, 100, 1.10, 0.30),
            "shotgun": (0.46, 10, 82, 1.30, 0.22),
            "awp": (0.62, 7, 64, 1.25, 0.18),
            "knife": (0.09, 38, 0, 0.34, 0.85),
            "step": (0.05, 44, 0, 0.16, 0.20),
            "bounce": (0.06, 55, 0, 0.50, 0.45),
            "smoke": (0.60, 6, 0, 0.28, 0.08),
            "explode": (1.10, 4, 55, 1.45, 0.13),
            "death": (0.28, 12, 120, 0.35, 0.30),
        }
        if name in ("pistol", "deagle", "smg", "rifle", "shotgun", "awp", "knife",
                    "step", "bounce", "smoke", "explode", "death"):
            dur, decay, tone, noise_amt, lp = pars[name]
            n = int(sr * dur)
            out = []
            low = 0.0
            for i in range(n):
                t = i / sr
                env = math.exp(-t * decay)
                attack = min(1.0, t / 0.002)
                noise = rnd.uniform(-1, 1)
                low += lp * (noise - low)
                body = math.sin(math.tau * tone * t) if tone else 0.0
                crack = math.sin(math.tau * 1300 * t) * math.exp(-t * 45) if tone > 90 else 0.0
                v = (low * noise_amt + body * 0.6 + crack * 0.22) * env * attack
                out.append(v * 0.8)
            return self._sound(out)
        if name == "dry":
            return self._sound(math.sin(math.tau * 1700 * i / sr) * math.exp(-i / sr * 90) * 0.4
                               for i in range(int(sr * 0.04)))
        if name == "hit":
            return self._sound(math.sin(math.tau * 1250 * i / sr) * math.exp(-i / sr * 65) * 0.5
                               for i in range(int(sr * 0.06)))
        if name == "kill":
            return self._sound((math.sin(math.tau * 880 * i / sr) + math.sin(math.tau * 1320 * i / sr)) *
                               math.exp(-i / sr * 30) * 0.25 for i in range(int(sr * 0.10)))
        if name == "beep":
            return self._sound(math.sin(math.tau * 920 * i / sr) * 0.5 for i in range(int(sr * 0.09)))
        if name == "plant":
            out = []
            for i in range(int(sr * 0.32)):
                t = i / sr
                on = (int(t * 10) % 2) == 0
                out.append(math.sin(math.tau * 660 * t) * (0.45 if on else 0.0))
            return self._sound(out)
        if name == "defuse":
            out = []
            for i in range(int(sr * 0.30)):
                t = i / sr
                f = 520 if t < 0.15 else 780
                out.append(math.sin(math.tau * f * t) * 0.45)
            return self._sound(out)
        if name == "flash":
            out = []
            for i in range(int(sr * 0.45)):
                t = i / sr
                out.append((math.sin(math.tau * 2600 * t) * 0.6 + rnd.uniform(-1, 1) * 0.25) * math.exp(-t * 10))
            return self._sound(out)
        if name == "ui":
            return self._sound(math.sin(math.tau * 700 * i / sr) * math.exp(-i / sr * 55) * 0.35
                               for i in range(int(sr * 0.05)))
        return self._sound([0.0] * 100)

    def play(self, name, pos=None, volume=1.0):
        if not self.enabled:
            return
        snd = self.sounds.get(name)
        if snd is None:
            return
        if pos is not None:
            d = (pos - self.listener).length()
            if d > 1700:
                return
            volume *= clamp(1 - d / 1700, 0.0, 1.0) ** 0.7
        if volume <= 0.01:
            return
        snd.set_volume(clamp(volume, 0, 1))
        snd.play()


class WeaponState:
    def __init__(self, wid):
        self.wid = wid
        w = WEAPONS[wid]
        self.mag = w["mag"]
        self.reserve = w["reserve"]
        self.cooldown = 0.0
        self.reload_t = 0.0
        self.heat = 0.0

    def update(self, dt):
        w = WEAPONS[self.wid]
        if self.cooldown > 0:
            self.cooldown -= dt
        if self.heat > 0:
            self.heat = max(0.0, self.heat - dt * 5.0)
        if self.reload_t > 0:
            self.reload_t -= dt
            if self.reload_t <= 0:
                need = w["mag"] - self.mag
                take = min(need, self.reserve)
                self.mag += take
                self.reserve -= take


class Player:
    def __init__(self, name, team, pos, is_bot=True):
        self.name = name
        self.team = team
        self.pos = Vector2(pos)
        self.vel = Vector2()
        self.angle = 0.0 if team == "T" else math.pi
        self.radius = 15
        self.is_bot = is_bot
        self.brain = None
        self.health = 100
        self.armor = 0
        self.alive = True
        self.money = 800
        self.kills = 0
        self.deaths = 0
        self.flash = 0.0
        self.hurt = 0.0
        self.move_dir = Vector2()
        self.trigger_held = False
        self.trigger_clicked = False
        self.action = None
        self.action_t = 0.0
        self.action_held = False
        self.step = 0.0
        self.throw_cd = 0.0
        self.weapons = {}
        self.slots = {0: "knife", 1: None, 2: None}
        self.grenades = {"he": 0, "flash": 0, "smoke": 0}
        self.current = "knife"
        self.give("knife")
        self.give("glock" if team == "T" else "usp")
        self.current = self.slots[1]

    def give(self, wid):
        w = WEAPONS[wid]
        self.weapons[wid] = WeaponState(wid)
        self.slots[w["slot"]] = wid
        return self.weapons[wid]

    @property
    def weapon(self):
        return self.weapons[self.current]

    @property
    def wdef(self):
        return WEAPONS[self.current]

    def reset_round(self, pos, keep):
        self.pos = Vector2(pos)
        self.vel = Vector2()
        self.health = 100
        self.alive = True
        self.flash = 0.0
        self.hurt = 0.0
        self.move_dir = Vector2()
        self.trigger_held = False
        self.trigger_clicked = False
        self.action = None
        self.action_t = 0.0
        self.action_held = False
        if not keep:
            self.armor = 0
            self.weapons = {}
            self.slots = {0: "knife", 1: None, 2: None}
            self.grenades = {"he": 0, "flash": 0, "smoke": 0}
            self.give("knife")
            self.give("glock" if self.team == "T" else "usp")
            self.current = self.slots[1]
        else:
            for wid, st in self.weapons.items():
                st.cooldown = 0
                st.reload_t = 0
                if st.mag == 0 and st.reserve > 0:
                    st.reload_t = WEAPONS[wid]["reload"]
        if self.current not in self.weapons and self.current not in self.grenades:
            self.current = self.slots[1] or "knife"
        if self.brain:
            self.brain.reset()

    def start_reload(self):
        if self.current in GRENADES or self.current == "knife":
            return
        st = self.weapon
        w = self.wdef
        if st.reload_t <= 0 and st.mag < w["mag"] and st.reserve > 0:
            st.reload_t = w["reload"]

    def switch(self, wid):
        if wid in self.grenades:
            if self.grenades[wid] > 0:
                self.current = wid
            return
        if wid in self.weapons:
            self.current = wid


class Ragdoll:
    def __init__(self, player, impulse):
        d = Vector2(math.cos(player.angle), math.sin(player.angle))
        side = Vector2(-d.y, d.x)
        b = Vector2(player.pos)
        pts = {
            "head": b + d * 18,
            "chest": b,
            "hips": b - d * 17,
            "handL": b + side * 17 - d * 2,
            "handR": b - side * 17 - d * 2,
            "footL": b + side * 9 - d * 34,
            "footR": b - side * 9 - d * 34,
        }
        self.pos = {k: Vector2(v) for k, v in pts.items()}
        self.prev = {}
        for k, v in self.pos.items():
            jitter = Vector2(random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4))
            self.prev[k] = v - (impulse * random.uniform(0.7, 1.15) + jitter * 90) * 0.016
        self.sticks = [
            ("head", "chest", 18), ("chest", "hips", 17),
            ("chest", "handL", 19), ("chest", "handR", 19),
            ("hips", "footL", 20), ("hips", "footR", 20),
            ("head", "hips", 35),
        ]
        self.color = CT_COLOR if player.team == "CT" else T_COLOR
        self.dark = CT_DARK if player.team == "CT" else T_DARK
        self.life = 0.0
        self.blood_t = 0.0

    def update(self, game, dt):
        self.life += dt
        damp = math.exp(-5.0 * dt)
        for k in self.pos:
            p = self.pos[k]
            pr = self.prev[k]
            vx = (p.x - pr.x) * damp
            vy = (p.y - pr.y) * damp
            self.prev[k] = Vector2(p)
            p.x += vx
            p.y += vy
        for _ in range(4):
            for a, b, ln in self.sticks:
                pa, pb = self.pos[a], self.pos[b]
                delta = pb - pa
                d = delta.length()
                if d < 0.001:
                    continue
                diff = (d - ln) / d * 0.5
                off = delta * diff
                pa += off
                pb -= off
            for k in self.pos:
                game.map.push_out(self.pos[k], 7)
        hips = self.pos["hips"]
        speed = (hips - self.prev["hips"]).length() / max(dt, 0.001)
        self.blood_t -= dt
        if speed > 45 and self.blood_t <= 0:
            self.blood_t = 0.09
            game.blood(hips, random.randint(4, 9))

    def draw(self, surf, cam):
        p = {k: v - cam for k, v in self.pos.items()}
        if not (-60 < p["chest"].x < SCREEN_W + 60 and -60 < p["chest"].y < SCREEN_H + 60):
            return
        pygame.draw.line(surf, self.dark, p["chest"], p["hips"], 14)
        pygame.draw.line(surf, self.color, p["chest"], p["hips"], 9)
        for a, b in (("chest", "handL"), ("chest", "handR")):
            pygame.draw.line(surf, self.color, p[a], p[b], 7)
            pygame.draw.circle(surf, SKIN, (int(p[b].x), int(p[b].y)), 4)
        for a, b in (("hips", "footL"), ("hips", "footR")):
            pygame.draw.line(surf, self.dark, p[a], p[b], 8)
            pygame.draw.circle(surf, (38, 36, 34), (int(p[b].x), int(p[b].y)), 5)
        pygame.draw.line(surf, self.color, p["head"], p["chest"], 8)
        pygame.draw.circle(surf, SKIN, (int(p["head"].x), int(p["head"].y)), 9)
        pygame.draw.circle(surf, (60, 48, 40), (int(p["head"].x), int(p["head"].y)), 9, 2)


class Grenade:
    def __init__(self, kind, pos, vel, owner):
        self.kind = kind
        self.pos = Vector2(pos)
        self.vel = Vector2(vel)
        self.owner = owner
        self.fuse = GRENADES[kind]["fuse"]
        self.spin = random.uniform(0, math.tau)

    def update(self, game, dt):
        self.fuse -= dt
        self.spin += dt * 9
        self.vel *= math.exp(-1.6 * dt)
        dx = self.vel.x * dt
        if game.map.collides(self.pos.x + dx, self.pos.y, 6):
            self.vel.x *= -0.62
            dx = 0
            game.audio.play("bounce", self.pos, 0.5)
        self.pos.x += dx
        dy = self.vel.y * dt
        if game.map.collides(self.pos.x, self.pos.y + dy, 6):
            self.vel.y *= -0.62
            dy = 0
            game.audio.play("bounce", self.pos, 0.5)
        self.pos.y += dy
        if self.vel.length() < 8:
            self.vel *= 0.8
        if self.fuse <= 0:
            self.detonate(game)
            return False
        return True

    def detonate(self, game):
        if self.kind == "he":
            game.audio.play("explode", self.pos, 1.0)
            game.shake = max(game.shake, 15)
            game.shockwaves.append([Vector2(self.pos), 12, 300, 0.35, (255, 190, 90)])
            for _ in range(46):
                a = random.uniform(0, math.tau)
                sp = random.uniform(50, 430)
                game.particles.append([Vector2(self.pos), Vector2(math.cos(a) * sp, math.sin(a) * sp),
                                       random.uniform(0.25, 0.8), random.uniform(2, 5),
                                       random.choice([(255, 190, 80), (255, 120, 40), (90, 90, 90)]), 3.0])
            for p in game.players:
                if not p.alive:
                    continue
                d = (p.pos - self.pos).length()
                if d < 340:
                    wd, _ = game.map.raycast(self.pos.x, self.pos.y, p.pos.x - self.pos.x,
                                             p.pos.y - self.pos.y, d + 5)
                    if wd < d - 12:
                        continue
                    dmg = 185 * (1 - d / 340) + 8
                    game.damage(p, dmg, (p.pos - self.pos).normalize() if d else Vector2(1, 0),
                                self.owner, "he")
            game.noise(self.pos, 1500, self.owner.team if self.owner else "CT")
        elif self.kind == "flash":
            game.audio.play("flash", self.pos, 1.0)
            for p in game.players:
                if not p.alive:
                    continue
                delta = p.pos - self.pos
                d = delta.length()
                if d > 950:
                    continue
                wd, _ = game.map.raycast(self.pos.x, self.pos.y, delta.x, delta.y, d + 5)
                if wd < d - 12:
                    continue
                ang = math.atan2(delta.y, delta.x)
                facing = abs(angdiff(ang + math.pi, p.angle))
                factor = 1.0 if facing < math.radians(80) else 0.45
                intensity = clamp(1 - d / 1000, 0.15, 1.0) * factor
                p.flash = max(p.flash, 1.6 + intensity * 2.4)
        else:
            game.audio.play("smoke", self.pos, 0.8)
            game.smokes.append({"pos": Vector2(self.pos), "r": 30.0, "t": 15.0,
                                "seed": random.uniform(0, 10)})

    def draw(self, surf, cam):
        p = self.pos - cam
        color = {"he": (74, 92, 58), "flash": (200, 200, 205), "smoke": (90, 110, 96)}[self.kind]
        pygame.draw.circle(surf, color, (int(p.x), int(p.y)), 7)
        pygame.draw.circle(surf, (30, 30, 30), (int(p.x), int(p.y)), 7, 2)
        if self.fuse < 0.45 and int(self.fuse * 18) % 2 == 0:
            pygame.draw.circle(surf, (255, 80, 60), (int(p.x), int(p.y)), 3)


class Bomb:
    def __init__(self):
        self.state = "carried"
        self.carrier = None
        self.pos = Vector2()
        self.site = None
        self.timer = BOMB_TIME
        self.beep_t = 0.0
        self.defuser = None

    def reset(self):
        self.__init__()

    def drop(self, pos):
        self.state = "ground"
        self.pos = Vector2(pos)
        self.carrier = None

    def update(self, game, dt):
        if self.state == "carried":
            if self.carrier is None or not self.carrier.alive:
                if self.carrier is not None:
                    self.drop(self.carrier.pos)
                else:
                    ts = [p for p in game.players if p.team == "T"]
                    if ts:
                        self.carrier = random.choice(ts)
            if self.carrier:
                self.pos = Vector2(self.carrier.pos)
        elif self.state == "ground":
            for p in game.players:
                if p.alive and p.team == "T" and (p.pos - self.pos).length() < 30:
                    self.carrier = p
                    self.state = "carried"
                    if p is game.human:
                        game.notice("Вы подобрали бомбу", 2)
                    break
        elif self.state == "planted":
            self.timer -= dt
            self.beep_t -= dt
            if self.beep_t <= 0:
                frac = clamp(self.timer / BOMB_TIME, 0, 1)
                self.beep_t = 0.12 + frac * 0.85
                game.audio.play("beep", self.pos, 0.9)
            if self.timer <= 0:
                game.explode_bomb()

    def draw(self, surf, cam, game):
        if self.state == "ground":
            p = self.pos - cam
            bob = math.sin(game.time * 4) * 3
            pygame.draw.rect(surf, (52, 56, 44), (int(p.x) - 11, int(p.y) - 8 + bob, 22, 16))
            pygame.draw.rect(surf, (20, 20, 20), (int(p.x) - 11, int(p.y) - 8 + bob, 22, 16), 2)
            if int(game.time * 6) % 2 == 0:
                pygame.draw.circle(surf, (255, 60, 40), (int(p.x) + 6, int(p.y) - 4 + bob), 2)
        elif self.state == "planted":
            p = self.pos - cam
            pygame.draw.rect(surf, (44, 48, 40), (int(p.x) - 13, int(p.y) - 9, 26, 18))
            pygame.draw.rect(surf, (15, 15, 15), (int(p.x) - 13, int(p.y) - 9, 26, 18), 2)
            blink = int(game.time * (2 + (1 - self.timer / BOMB_TIME) * 10)) % 2 == 0
            pygame.draw.circle(surf, (255, 50, 30) if blink else (90, 20, 10),
                               (int(p.x) + 7, int(p.y) - 4), 3)


class BotBrain:
    def __init__(self, player):
        self.p = player
        self.skill = random.uniform(0.85, 1.2)
        self.path = []
        self.goal = None
        self.repath = 0.0
        self.think_t = random.uniform(0, 0.1)
        self.target = None
        self.visible = False
        self.spot_t = 0.0
        self.aim_offset = Vector2()
        self.aim_t = 0.0
        self.last_seen_pos = None
        self.last_seen_t = 99.0
        self.heard_pos = None
        self.heard_t = 99.0
        self.strafe = random.choice([-1, 1])
        self.strafe_t = 0.0
        self.burst = 0.0
        self.pause = 0.0
        self.guard = None
        self.site = random.choice(["A", "B"])
        self.throw_t = random.uniform(3, 8)
        self.threw_smoke = False
        self.stuck_t = 0.0
        self.investigate = None
        self.action_held = False
        self.plant_spot = None

    def reset(self):
        self.path = []
        self.goal = None
        self.target = None
        self.visible = False
        self.spot_t = 0.0
        self.last_seen_t = 99.0
        self.heard_t = 99.0
        self.last_seen_pos = None
        self.heard_pos = None
        self.guard = None
        self.site = random.choice(["A", "B"])
        self.threw_smoke = False
        self.investigate = None
        self.stuck_t = 0.0
        self.action_held = False
        self.plant_spot = None

    def set_goal(self, game, pos):
        pos = Vector2(pos)
        if self.goal is None or (pos - self.goal).length() > 70 or self.repath <= 0:
            self.path = game.path.find(self.p.pos, pos)
            self.goal = pos
            self.repath = random.uniform(0.8, 1.4)

    def follow(self, game, dt):
        p = self.p
        self.repath -= dt
        if self.path:
            while len(self.path) > 1 and (self.path[0] - p.pos).length() < 34:
                self.path.pop(0)
            node = self.path[0]
            d = node - p.pos
            if d.length() > 6:
                p.move_dir = d.normalize()
            else:
                p.move_dir = Vector2()
                if len(self.path) == 1:
                    self.path = []
        else:
            p.move_dir = Vector2()
            self.repath = 0
        if p.move_dir.length_squared() > 0 and p.vel.length() < 14:
            self.stuck_t += dt
            if self.stuck_t > 0.55:
                self.repath = 0
                self.path = []
                self.stuck_t = 0
                self.strafe *= -1
        else:
            self.stuck_t = max(0, self.stuck_t - dt)

    def think(self, game):
        p = self.p
        enemies = [q for q in game.players if q.alive and q.team != p.team]
        vis = [q for q in enemies if game.can_see(p, q)]
        if vis:
            if self.target in vis and self.visible:
                chosen = self.target
            else:
                vis.sort(key=lambda q: (q.pos - p.pos).length_squared())
                chosen = vis[0]
                if chosen is not self.target:
                    self.spot_t = 0.0
            self.target = chosen
            self.visible = True
            self.last_seen_pos = Vector2(chosen.pos)
            self.last_seen_t = 0.0
        else:
            self.visible = False
            self.target = None
            self.spot_t = 0.0
        self.action_held = False
        if self.visible:
            return
        bomb = game.bomb
        if p.team == "T":
            if bomb.state == "ground":
                self.set_goal(game, bomb.pos)
                return
            if bomb.state == "carried" and bomb.carrier is p:
                site = game.map.sites[self.site]
                if site.collidepoint(int(p.pos.x // TILE), int(p.pos.y // TILE)):
                    if self.last_seen_t > 1.5 or len(vis) == 0:
                        self.action_held = True
                        self.path = []
                        return
                if self.plant_spot is None:
                    self.plant_spot = Vector2(random.choice(game.map.site_points[self.site]))
                self.set_goal(game, self.plant_spot)
                return
            if bomb.state == "planted":
                if self.guard is None or (self.guard - p.pos).length() < 50:
                    self.guard = Vector2(random.choice(game.map.site_points[bomb.site or "A"]))
                self.set_goal(game, self.guard)
                return
            # эскорт / занятие позиции
            if bomb.carrier is not None and bomb.carrier.alive:
                if self.guard is None:
                    pts = game.map.site_points[self.site]
                    self.guard = Vector2(random.choice(pts))
                self.set_goal(game, self.guard)
            else:
                self.set_goal(game, game.map.site_points[self.site][0])
        else:
            if bomb.state == "planted":
                cts = [q for q in game.players if q.alive and q.team == "CT"]
                cts.sort(key=lambda q: (q.pos - bomb.pos).length_squared())
                if p in cts[:2]:
                    if (p.pos - bomb.pos).length() < 52:
                        self.action_held = True
                        self.path = []
                        return
                    self.set_goal(game, bomb.pos)
                    return
                if self.guard is None or (self.guard - p.pos).length() < 60:
                    a = random.uniform(0, math.tau)
                    self.guard = bomb.pos + Vector2(math.cos(a), math.sin(a)) * random.uniform(120, 260)
                self.set_goal(game, self.guard)
                return
            if self.investigate is not None and self.heard_t < 6:
                self.set_goal(game, self.investigate)
                if (self.investigate - p.pos).length() < 90:
                    self.investigate = None
                return
            if self.guard is None:
                roll = random.random()
                if roll < 0.4:
                    self.guard = Vector2(random.choice(game.map.site_points["A"]))
                elif roll < 0.8:
                    self.guard = Vector2(random.choice(game.map.site_points["B"]))
                else:
                    self.guard = Vector2(random.choice(game.map.mid_points))
            self.set_goal(game, self.guard)

    def update(self, game, dt):
        p = self.p
        self.think_t -= dt
        self.last_seen_t += dt
        self.heard_t += dt
        self.strafe_t -= dt
        self.throw_t -= dt
        self.repath -= dt
        p.move_dir = Vector2()
        p.action_held = False
        if self.think_t <= 0:
            self.think_t = 0.1
            self.think(game)
        p.action_held = self.action_held
        if p.flash > 0.4:
            p.angle += math.sin(game.time * 7 + self.skill * 9) * dt * 2.4
            return
        if self.visible and self.target is not None and self.target.alive:
            self.combat(game, dt)
        else:
            if self.path or self.goal is not None:
                self.follow(game, dt)
            if p.move_dir.length_squared() > 0:
                desired = math.atan2(p.move_dir.y, p.move_dir.x)
                p.angle += clamp(angdiff(desired, p.angle), -7 * dt, 7 * dt)
            elif self.last_seen_t < 2 and self.last_seen_pos is not None:
                d = self.last_seen_pos - p.pos
                desired = math.atan2(d.y, d.x)
                p.angle += clamp(angdiff(desired, p.angle), -5 * dt, 5 * dt)
            self.try_grenade(game, None)

    def combat(self, game, dt):
        p = self.p
        target = self.target
        to = target.pos - p.pos
        d = to.length()
        if d < 1:
            return
        dirn = to / d
        self.spot_t += dt
        self.aim_t -= dt
        if self.aim_t <= 0:
            self.aim_t = random.uniform(0.12, 0.30)
            err = (8 + d * 0.055) * self.skill
            if p.current == "awp":
                err *= 0.7
            self.aim_offset = Vector2(random.uniform(-err, err), random.uniform(-err, err))
        aim_point = target.pos + target.vel * 0.07 + self.aim_offset
        desired = math.atan2(aim_point.y - p.pos.y, aim_point.x - p.pos.x)
        turn = 9.0 / self.skill
        p.angle += clamp(angdiff(desired, p.angle), -turn * dt, turn * dt)
        ideal = {"awp": 850, "nova": 190, "mp5": 330, "deagle": 430}.get(p.current, 480)
        move = Vector2()
        if d > ideal * 1.2:
            move += dirn
        elif d < ideal * 0.6:
            move -= dirn
        if self.strafe_t <= 0:
            self.strafe_t = random.uniform(0.5, 1.5)
            if random.random() < 0.6:
                self.strafe *= -1
        perp = Vector2(-dirn.y, dirn.x) * self.strafe
        ahead = p.pos + (move + perp).normalize() * 46 if (move + perp).length_squared() else p.pos
        if game.map.collides(ahead.x, ahead.y, 18):
            perp = -perp
            self.strafe *= -1
        p.move_dir = move + perp * 0.75
        if p.move_dir.length_squared() > 1:
            p.move_dir = p.move_dir.normalize()
        w = p.wdef
        reaction = 0.30 * self.skill
        aimed = abs(angdiff(desired, p.angle)) < math.radians(5 + d * 0.004)
        if self.spot_t > reaction and aimed and d < w["range"]:
            if p.current == "awp" and p.vel.length() > 40:
                pass
            elif self.pause > 0:
                self.pause -= dt
            else:
                p.trigger_held = True
                if not w["auto"] and p.weapon.cooldown <= 0:
                    p.trigger_clicked = True
                self.burst -= dt
                if self.burst <= 0:
                    self.burst = random.uniform(0.25, 0.65)
                    self.pause = random.uniform(0.16, 0.42)
                    if random.random() < 0.5:
                        self.strafe *= -1
        self.try_grenade(game, target)

    def try_grenade(self, game, target):
        p = self.p
        if self.throw_t > 0 or p.action is not None:
            return
        if p.grenades["he"] and target is not None:
            d = (target.pos - p.pos).length()
            if 260 < d < 760 and self.last_seen_t < 0.4 and random.random() < 0.55:
                game.throw_grenade(p, "he", target.pos + target.vel * 0.25)
                self.throw_t = random.uniform(6, 11)
                return
        if p.team == "T" and p.grenades["smoke"] and not self.threw_smoke:
            site_pts = game.map.site_points[self.site]
            center = Vector2()
            for q in site_pts:
                center += q
            center /= len(site_pts)
            d = (center - p.pos).length()
            if 280 < d < 850:
                game.throw_grenade(p, "smoke", center)
                self.threw_smoke = True
                self.throw_t = random.uniform(3, 6)
                return
        if p.grenades["flash"] and target is not None and random.random() < 0.3:
            d = (target.pos - p.pos).length()
            if 300 < d < 800:
                game.throw_grenade(p, "flash", target.pos)
                self.throw_t = random.uniform(7, 12)


class Game:
    def __init__(self, player_team="CT", all_bots=False, fonts=None, audio=None, autotest=False):
        self.fonts = fonts
        self.audio = audio
        self.map = GameMap(fonts)
        self.path = Pathfinder(self.map)
        self.autotest = autotest
        self.time = 0.0
        self.players = []
        ct_names = ["Соколов", "Мороз", "Волк", "Кречет", "Гранит"]
        t_names = ["Шакал", "Кабан", "Коршун", "Дым", "Фантом"]
        self.human = None
        for team, names in (("CT", ct_names), ("T", t_names)):
            for i in range(5):
                is_human = (team == player_team and i == 0 and not all_bots)
                name = "Вы" if is_human else names[i]
                p = Player(name, team, (0, 0), is_bot=not is_human)
                if p.is_bot:
                    p.brain = BotBrain(p)
                else:
                    self.human = p
                self.players.append(p)
        if self.human is None:
            self.human = self.players[0]
            if not all_bots:
                self.human.is_bot = False
                self.human.brain = None
                self.human.name = "Вы"
        self.scores = {"CT": 0, "T": 0}
        self.round_no = 0
        self.state = "freeze"
        self.freeze_t = FREEZE_TIME
        self.buy_time = BUY_TIME
        self.round_time = ROUND_TIME
        self.over_t = 0.0
        self.over_message = ""
        self.over_sub = ""
        self.matchover = False
        self.paused = False
        self.scoreboard = False
        self.buy_open = False
        self.buy_rects = []
        self.notice_text = ""
        self.notice_t = 0.0
        self.bomb = Bomb()
        self.ragdolls = []
        self.particles = []
        self.grenades = []
        self.smokes = []
        self.tracers = []
        self.shockwaves = []
        self.killfeed = []
        self.enemy_pings = []
        self.blood_surface = pygame.Surface((self.map.pixel_w, self.map.pixel_h), pygame.SRCALPHA)
        self.cam = Vector2()
        self.shake = 0.0
        self.hitmark = 0.0
        self.killmark = 0.0
        self.spectate_idx = 0
        self.mouse_down = False
        self.scope_on = False
        self.scope_zoom = 1.85
        self.world_buf = None
        self.new_match()

    # ---------- матч и раунды ----------
    def new_match(self):
        self.scores = {"CT": 0, "T": 0}
        self.round_no = 0
        self.matchover = False
        self.paused = False
        self.mouse_down = False
        self.spectate_idx = 0
        for p in self.players:
            p.money = 800
            p.kills = 0
            p.deaths = 0
            p.alive = False
        self.next_round(first=True)

    def next_round(self, first=False):
        self.round_no += 1
        self.state = "freeze"
        self.freeze_t = FREEZE_TIME
        self.buy_time = BUY_TIME
        self.round_time = ROUND_TIME
        self.over_t = 0
        self.bomb.reset()
        self.ragdolls = []
        self.particles = []
        self.grenades = []
        self.smokes = []
        self.tracers = []
        self.shockwaves = []
        self.killfeed = []
        self.enemy_pings = []
        self.blood_surface.fill((0, 0, 0, 0))
        self.buy_open = False
        self.scope_on = False
        ct_sp = random.sample(self.map.ct_spawns, min(5, len(self.map.ct_spawns)))
        t_sp = random.sample(self.map.t_spawns, min(5, len(self.map.t_spawns)))
        ci = ti = 0
        for p in self.players:
            keep = (not first) and p.alive
            if p.team == "CT":
                pos = ct_sp[ci % len(ct_sp)]
                ci += 1
            else:
                pos = t_sp[ti % len(t_sp)]
                ti += 1
            p.reset_round(pos, keep)
        ts = [p for p in self.players if p.team == "T"]
        carrier = random.choice(ts)
        if self.human.team == "T" and random.random() < 0.55:
            carrier = self.human
        self.bomb.carrier = carrier
        self.bomb.state = "carried"
        for p in self.players:
            if p.is_bot:
                self.bot_buy(p)
        self.notice("Раунд %d — закупка (B)" % self.round_no, 3)

    def end_round(self, winner, reason):
        if self.state != "live":
            return
        self.state = "over"
        self.over_t = 4.5
        self.scores[winner] += 1
        for p in self.players:
            p.money = min(16000, p.money + (3250 if p.team == winner else 1400))
        self.over_message = "Спецназ победил" if winner == "CT" else "Террористы победили"
        self.over_sub = reason
        if self.scores[winner] >= WIN_SCORE:
            self.matchover = True
            self.over_message = "Матч окончен: " + ("CT" if winner == "CT" else "T")
        self.audio.play("ui")

    # ---------- покупки ----------
    def notice(self, text, t=2.0):
        self.notice_text = text
        self.notice_t = t

    def buy_item(self, p, item_id, quiet=False):
        items = {i: (n, pr) for i, n, pr in buy_items(p.team)}
        if item_id not in items:
            return False
        name, price = items[item_id]
        if p.money < price:
            if p is self.human and not quiet:
                self.notice("Не хватает денег: %s" % name)
            return False
        if item_id == "armor":
            if p.armor >= 100:
                return False
            p.armor = 100
        elif item_id in GRENADES:
            if p.grenades[item_id] >= 1:
                return False
            p.grenades[item_id] += 1
        else:
            if item_id in p.weapons:
                return False
            p.give(item_id)
            p.current = item_id
        p.money -= price
        if p is self.human:
            if not quiet:
                self.notice("Куплено: %s" % name)
            self.audio.play("ui")
        return True

    def bot_buy(self, p):
        if p.armor < 50 and p.money >= 650 and random.random() < 0.85:
            self.buy_item(p, "armor", quiet=True)
        rifle = "ak47" if p.team == "T" else "m4a1"
        r = random.random()
        choice = None
        if p.money >= 4750 and r < 0.22:
            choice = "awp"
        elif p.money >= WEAPONS[rifle]["price"]:
            choice = rifle
        elif p.money >= 1500:
            choice = "mp5"
        elif p.money >= 1200:
            choice = "nova"
        elif p.money >= 700 and r < 0.35:
            choice = "deagle"
        if choice and p.slots[WEAPONS[choice]["slot"]] != choice:
            self.buy_item(p, choice, quiet=True)
        if p.money > 3400:
            for g in ("he", "flash", "smoke"):
                if random.random() < 0.6:
                    self.buy_item(p, g, quiet=True)

    # ---------- бой ----------
    def noise(self, pos, radius, team):
        for p in self.players:
            if p.is_bot and p.alive and p.team != team:
                if (p.pos - pos).length() < radius:
                    p.brain.heard_pos = Vector2(pos)
                    p.brain.heard_t = 0.0
                    if not p.brain.visible:
                        p.brain.investigate = Vector2(pos)

    def can_see(self, a, b):
        if a.flash > 0.4:
            return False
        delta = b.pos - a.pos
        d = delta.length()
        if d > 1250 or d < 0.01:
            return False
        ang = math.atan2(delta.y, delta.x)
        if d > 90 and abs(angdiff(ang, a.angle)) > math.radians(78):
            return False
        wd, _ = self.map.raycast(a.pos.x, a.pos.y, delta.x, delta.y, d + 5)
        if wd < d - 12:
            return False
        if self.smoke_blocks(a.pos, b.pos):
            return False
        return True

    def smoke_blocks(self, a, b):
        for s in self.smokes:
            if s["r"] > 70 and seg_circle(a, b, s["pos"], s["r"] * 0.85):
                return True
        return False

    def try_fire(self, p):
        if self.state != "live" or p.action is not None:
            return
        if p.current in GRENADES or p.current == "knife":
            return
        st = p.weapon
        w = p.wdef
        if st.reload_t > 0 or st.cooldown > 0:
            return
        if st.mag <= 0:
            self.audio.play("dry", p.pos, 0.6)
            st.cooldown = 0.25
            p.start_reload()
            return
        st.mag -= 1
        st.cooldown = w["rate"]
        st.heat = min(14, st.heat + 1)
        moving = p.vel.length() > 30
        spread = w["spread"] + st.heat * w["heat"]
        if moving:
            spread += w["move"]
        spread = min(spread, 0.22)
        if p.is_bot:
            spread *= 0.9
        if p is self.human and self.is_scoped():
            spread *= 0.3
        base_ang = p.angle
        for _ in range(w["pellets"]):
            a = base_ang + random.uniform(-spread, spread)
            self.fire_pellet(p, a)
        d = Vector2(math.cos(base_ang), math.sin(base_ang))
        muzzle = p.pos + d * 24
        self.particles.append([Vector2(muzzle), d * 60 + Vector2(random.uniform(-30, 30), random.uniform(-30, 30)),
                               0.05, 7, (255, 220, 140), 4.0, False])
        self.audio.play(w["sound"], p.pos, 1.0)
        radius = 1600 if p.current == "awp" else 1150
        self.noise(p.pos, radius, p.team)
        if p.team != self.human.team:
            self.enemy_pings.append([Vector2(p.pos), p.team, 1.0])
        if p is self.human:
            self.shake = max(self.shake, 1.7 if p.current != "awp" else 5)

    def fire_pellet(self, p, angle):
        w = p.wdef
        d = Vector2(math.cos(angle), math.sin(angle))
        origin = p.pos + d * 22
        wall_d, hit = self.map.raycast(origin.x, origin.y, d.x, d.y, w["range"])
        best_t = wall_d
        victim = None
        for q in self.players:
            if not q.alive or q is p or q.team == p.team:
                continue
            t = ray_circle(origin, d, q.pos, q.radius + 2)
            if t is not None and t < best_t:
                best_t = t
                victim = q
        end = origin + d * best_t
        if victim is not None:
            dmg = w["dmg"] * max(0.45, 1.0 - best_t / (w["range"] * 2.4))
            self.damage(victim, dmg, d, p, p.current)
            self.blood_spray(end, d, 7)
        else:
            for _ in range(3):
                v = -d * random.uniform(20, 90) + Vector2(random.uniform(-60, 60), random.uniform(-60, 60))
                self.particles.append([Vector2(end), v, random.uniform(0.1, 0.3), random.uniform(1, 3),
                                       (170, 165, 150), 4.0, False])
        self.tracers.append([Vector2(origin), Vector2(end), 0.075, 0.075])

    def melee(self, p):
        st = p.weapon
        if st.cooldown > 0:
            return
        st.cooldown = WEAPONS["knife"]["rate"]
        self.audio.play("knife", p.pos, 0.7)
        d = Vector2(math.cos(p.angle), math.sin(p.angle))
        best = None
        best_d = WEAPONS["knife"]["range"]
        for q in self.players:
            if not q.alive or q.team == p.team:
                continue
            delta = q.pos - p.pos
            dist = delta.length()
            if dist < best_d and abs(angdiff(math.atan2(delta.y, delta.x), p.angle)) < math.radians(65):
                best, best_d = q, dist
        if best is not None:
            to_attacker = (p.pos - best.pos)
            behind = to_attacker.length() > 0 and math.cos(best.angle) * to_attacker.x + math.sin(best.angle) * to_attacker.y < 0
            self.damage(best, 180 if behind else 55, d, p, "knife")
            self.blood_spray(best.pos, d, 10)

    def damage(self, victim, dmg, direction, attacker, wid):
        if not victim.alive or self.state != "live":
            return
        if victim.armor > 0 and wid not in ("he", "bomb"):
            victim.armor = max(0, victim.armor - dmg * 0.5)
            dmg *= 0.62
        victim.health -= dmg
        victim.hurt = 0.35
        if attacker is not None and attacker is not victim:
            if attacker is self.human:
                self.hitmark = 0.16
                self.audio.play("hit", volume=0.8)
            if attacker.is_bot and attacker.brain:
                attacker.brain.last_seen_pos = Vector2(victim.pos)
                attacker.brain.last_seen_t = 0.0
        if victim.health <= 0:
            self.kill(victim, attacker, wid, direction)
        else:
            self.blood_spray(victim.pos, direction, 5)

    def kill(self, victim, attacker, wid, direction):
        victim.alive = False
        victim.health = 0
        victim.deaths += 1
        force = WEAPONS[wid]["force"] if wid in WEAPONS else 420
        impulse = Vector2(direction) * force + victim.vel * 0.4
        if wid == "bomb":
            impulse = Vector2(direction) * 900
        self.ragdolls.append(Ragdoll(victim, impulse))
        if len(self.ragdolls) > 18:
            self.ragdolls.pop(0)
        self.blood_spray(victim.pos, direction, 20)
        self.blood(victim.pos, 20)
        if attacker is not None and attacker is not victim and attacker.team != victim.team:
            attacker.kills += 1
            reward = WEAPONS[wid]["reward"] if wid in WEAPONS else 300
            attacker.money = min(16000, attacker.money + reward)
            if attacker is self.human:
                self.killmark = 0.3
                self.audio.play("kill", volume=0.9)
        self.killfeed.append([attacker.name if attacker else "", attacker.team if attacker else victim.team,
                              victim.name, victim.team, wid, 6.0])
        if victim is self.human:
            self.notice("Вы погибли. Пробел — наблюдение", 4)
            self.buy_open = False
        if self.bomb.state == "carried" and self.bomb.carrier is victim:
            self.bomb.drop(victim.pos)
        self.audio.play("death", victim.pos, 0.8)

    def blood(self, pos, radius):
        for _ in range(4):
            off = Vector2(random.uniform(-radius, radius), random.uniform(-radius, radius))
            r = random.uniform(radius * 0.25, radius * 0.75)
            col = random.choice([BLOOD, BLOOD_DARK, (125, 8, 8)])
            pygame.draw.circle(self.blood_surface, (*col, random.randint(90, 170)),
                               (int(pos.x + off.x), int(pos.y + off.y)), int(r))

    def blood_spray(self, pos, direction, count):
        base = math.atan2(direction.y, direction.x)
        for _ in range(count):
            a = base + random.uniform(-0.8, 0.8)
            sp = random.uniform(50, 300)
            self.particles.append([Vector2(pos), Vector2(math.cos(a) * sp, math.sin(a) * sp),
                                   random.uniform(0.25, 0.75), random.uniform(1.5, 4.5),
                                   random.choice([BLOOD, BLOOD_DARK, (170, 15, 15)]), 3.5, True])

    def throw_grenade(self, p, kind, target):
        if p.grenades.get(kind, 0) <= 0:
            return
        p.grenades[kind] -= 1
        delta = Vector2(target) - p.pos
        if delta.length() < 1:
            delta = Vector2(math.cos(p.angle), math.sin(p.angle))
        dist = delta.length()
        d = delta.normalize()
        speed = clamp(dist * 1.55, 300, 650)
        self.grenades.append(Grenade(kind, p.pos + d * 24, d * speed + p.vel * 0.25, p))
        p.throw_cd = 0.55
        if p.current == kind and p.grenades[kind] <= 0:
            p.current = p.slots[2] or p.slots[1] or "knife"

    def explode_bomb(self):
        if self.bomb.state != "planted":
            return
        self.bomb.state = "exploded"
        pos = Vector2(self.bomb.pos)
        self.audio.play("explode", pos, 1.0)
        self.shake = 32
        self.shockwaves.append([pos, 20, 760, 0.8, (255, 170, 70)])
        self.shockwaves.append([pos, 10, 480, 0.5, (255, 230, 170)])
        for _ in range(150):
            a = random.uniform(0, math.tau)
            sp = random.uniform(80, 900)
            self.particles.append([Vector2(pos), Vector2(math.cos(a) * sp, math.sin(a) * sp),
                                   random.uniform(0.4, 1.5), random.uniform(2, 7),
                                   random.choice([(255, 190, 80), (255, 110, 35), (70, 70, 70), BLOOD]),
                                   2.2, False])
        for p in self.players:
            if not p.alive:
                continue
            delta = p.pos - pos
            d = delta.length()
            if d < 850:
                direction = delta.normalize() if d else Vector2(1, 0)
                dmg = 520 * (1 - d / 900) + 30
                self.damage(p, dmg, direction, None, "bomb")
                if not p.alive:
                    for r in self.ragdolls[-2:]:
                        pass
        self.end_round("T", "Бомба взорвалась")

    # ---------- обновление ----------
    def update(self, dt):
        self.time += dt
        if self.human.current != "awp" or not self.human.alive:
            self.scope_on = False
        if self.notice_t > 0:
            self.notice_t -= dt
        if self.hitmark > 0:
            self.hitmark -= dt
        if self.killmark > 0:
            self.killmark -= dt
        self.shake = max(0, self.shake - dt * 24)
        if self.paused:
            return
        if self.state == "over":
            self.update_effects(dt)
            self.over_t -= dt
            if self.over_t <= 0:
                if self.matchover:
                    self.state = "matchover"
                else:
                    self.next_round()
            self.update_camera(dt)
            return
        if self.state == "matchover":
            self.update_effects(dt)
            self.update_camera(dt)
            return
        if self.state == "freeze":
            self.freeze_t -= dt
            self.buy_time = max(0, self.buy_time - dt)
            if self.freeze_t <= 0:
                self.state = "live"
                self.notice("Вперёд!", 1.2)
        elif self.state == "live":
            self.buy_time = max(0, self.buy_time - dt)
            if self.bomb.state != "planted":
                self.round_time -= dt
                if self.round_time <= 0:
                    self.round_time = 0
                    self.end_round("CT", "Время вышло")
        for p in self.players:
            self.update_player(p, dt)
        self.separate_players()
        self.bomb.update(self, dt)
        self.grenades = [g for g in self.grenades if g.update(self, dt)]
        for s in self.smokes:
            s["t"] -= dt
            s["r"] = min(178, s["r"] + dt * 85)
        self.smokes = [s for s in self.smokes if s["t"] > 0]
        self.update_effects(dt)
        self.check_round_end()
        self.update_camera(dt)
        if self.buy_time <= 0:
            self.buy_open = False

    def update_effects(self, dt):
        for r in self.ragdolls:
            r.update(self, dt)
        for pt in self.particles:
            pt[2] -= dt
            pt[0] += pt[1] * dt
            pt[1] *= math.exp(-pt[5] * dt)
            if len(pt) > 6 and pt[6] and random.random() < dt * 9:
                self.blood(pt[0], pt[3] * 1.6)
        self.particles = [p for p in self.particles if p[2] > 0]
        if len(self.particles) > 700:
            self.particles = self.particles[-700:]
        for tr in self.tracers:
            tr[2] -= dt
        self.tracers = [t for t in self.tracers if t[2] > 0]
        for sw in self.shockwaves:
            sw[3] -= dt
            sw[1] += (sw[2] - sw[1]) * min(1, dt * 7)
        self.shockwaves = [s for s in self.shockwaves if s[3] > 0]
        for k in self.killfeed:
            k[-1] -= dt
        self.killfeed = [k for k in self.killfeed if k[-1] > 0]
        for ping in self.enemy_pings:
            ping[2] -= dt
        self.enemy_pings = [p for p in self.enemy_pings if p[2] > 0]

    def update_player(self, p, dt):
        p.throw_cd = max(0, getattr(p, "throw_cd", 0) - dt)
        for st in p.weapons.values():
            st.update(dt)
        if p.flash > 0:
            p.flash = max(0, p.flash - dt)
        if p.hurt > 0:
            p.hurt -= dt
        if not p.alive:
            p.trigger_clicked = False
            return
        if p.is_bot:
            p.brain.update(self, dt)
        else:
            self.human_control(p)
        if p.action is not None:
            p.move_dir = Vector2()
        is_grenade = p.current in GRENADES
        w = None if is_grenade else p.wdef
        speed = 235 if w is None else w["speed"]
        if not p.is_bot and (pygame.key.get_mods() & pygame.KMOD_SHIFT):
            speed *= 0.45
        target_vel = p.move_dir * speed if p.move_dir.length_squared() > 0 else Vector2()
        if target_vel.length() > speed:
            target_vel = target_vel.normalize() * speed
        p.vel = p.vel.lerp(target_vel, min(1, dt * 11))
        self.map.move(p.pos, p.radius, p.vel * dt)
        if p.vel.length() > 25:
            p.step += p.vel.length() * dt / 38
            if p.step >= 1:
                p.step -= 1
                self.audio.play("step", p.pos, 0.28 if speed < 150 else 0.42)
        want = p.trigger_clicked or (p.trigger_held and (w["auto"] if w is not None else False))
        if p.current in GRENADES:
            if (p.trigger_clicked or p.trigger_held) and p.throw_cd <= 0:
                if p.is_bot:
                    target = p.pos + Vector2(math.cos(p.angle), math.sin(p.angle)) * 420
                else:
                    target = self.mouse_world()
                self.throw_grenade(p, p.current, target)
        elif p.current == "knife":
            if want:
                self.melee(p)
        else:
            if want:
                self.try_fire(p)
            if p.weapon.mag == 0 and p.weapon.reserve > 0 and p.weapon.reload_t <= 0:
                p.start_reload()
        p.trigger_clicked = False
        self.update_action(p, dt)
        if p.is_bot and p.current in GRENADES and p.grenades[p.current] <= 0:
            p.current = p.slots[2] or p.slots[1] or "knife"

    def human_control(self, p):
        keys = pygame.key.get_pressed()
        move = Vector2(0, 0)
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            move.y -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            move.y += 1
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            move.x -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            move.x += 1
        if move.length_squared() > 0:
            move = move.normalize()
        p.move_dir = move
        m = self.mouse_world()
        p.angle = math.atan2(m.y - p.pos.y, m.x - p.pos.x)
        if self.buy_open or self.state not in ("live", "freeze"):
            p.trigger_held = False
            p.trigger_clicked = False
        else:
            p.trigger_held = self.mouse_down
        p.action_held = bool(keys[pygame.K_e])

    def update_action(self, p, dt):
        want = None
        if p.action_held and self.state == "live":
            if p.team == "T" and self.bomb.state == "carried" and self.bomb.carrier is p:
                tx, ty = int(p.pos.x // TILE), int(p.pos.y // TILE)
                if self.map.sites["A"].collidepoint(tx, ty) or self.map.sites["B"].collidepoint(tx, ty):
                    want = "plant"
            elif p.team == "CT" and self.bomb.state == "planted" and (p.pos - self.bomb.pos).length() < 60:
                want = "defuse"
        if want is None:
            p.action = None
            p.action_t = 0
            return
        if p.action != want:
            p.action = want
            p.action_t = 0
        p.action_t += dt
        if want == "plant" and p.action_t >= 3.2:
            self.complete_plant(p)
        elif want == "defuse" and p.action_t >= 5.0:
            self.complete_defuse(p)

    def complete_plant(self, p):
        tx, ty = int(p.pos.x // TILE), int(p.pos.y // TILE)
        site = "A" if self.map.sites["A"].collidepoint(tx, ty) else "B"
        self.bomb.state = "planted"
        self.bomb.site = site
        self.bomb.pos = Vector2(p.pos)
        self.bomb.timer = BOMB_TIME
        self.bomb.beep_t = 0
        p.action = None
        p.action_t = 0
        self.audio.play("plant", p.pos, 1.0)
        self.notice("Бомба заложена на точке %s!" % site, 3)
        self.killfeed.append([p.name, p.team, "заложил бомбу", "", "", "", 6.0])

    def complete_defuse(self, p):
        self.audio.play("defuse", self.bomb.pos, 1.0)
        self.bomb.state = "defused"
        p.action = None
        p.action_t = 0
        self.end_round("CT", "Бомба обезврежена")

    def separate_players(self):
        alive = [p for p in self.players if p.alive]
        for i in range(len(alive)):
            for j in range(i + 1, len(alive)):
                a, b = alive[i], alive[j]
                delta = b.pos - a.pos
                d = delta.length()
                if 0 < d < 28:
                    push = delta / d * (28 - d) * 0.5
                    if not self.map.collides(a.pos.x - push.x, a.pos.y - push.y, a.radius):
                        a.pos -= push
                    if not self.map.collides(b.pos.x + push.x, b.pos.y + push.y, b.radius):
                        b.pos += push

    def check_round_end(self):
        if self.state != "live":
            return
        ct = sum(1 for p in self.players if p.alive and p.team == "CT")
        tt = sum(1 for p in self.players if p.alive and p.team == "T")
        if self.bomb.state == "planted":
            if ct == 0:
                self.end_round("T", "Все бойцы спецназа погибли")
        else:
            if tt == 0:
                self.end_round("CT", "Все террористы обезврежены")
            elif ct == 0:
                self.end_round("T", "Все бойцы спецназа погибли")

    def is_scoped(self):
        return bool(self.scope_on and self.human.alive and self.human.current == "awp"
                    and self.state in ("live", "freeze") and not self.buy_open and not self.paused)

    def mouse_world(self):
        m = Vector2(pygame.mouse.get_pos())
        if self.is_scoped():
            center = Vector2(SCREEN_W / 2, SCREEN_H / 2)
            return self.cam + center + (m - center) / self.scope_zoom
        return m + self.cam

    def update_camera(self, dt):
        target = self.human
        if not self.human.alive:
            mates = [p for p in self.players if p.alive and p.team == self.human.team]
            if mates:
                self.spectate_idx %= len(mates)
                target = mates[self.spectate_idx]
        desired = target.pos - Vector2(SCREEN_W / 2, SCREEN_H / 2)
        desired.x = clamp(desired.x, 0, self.map.pixel_w - SCREEN_W)
        desired.y = clamp(desired.y, 0, self.map.pixel_h - SCREEN_H)
        self.cam += (desired - self.cam) * min(1, dt * 7)

    # ---------- отрисовка ----------
    def draw(self, surf):
        scoped = self.is_scoped()
        if scoped:
            if self.world_buf is None:
                self.world_buf = pygame.Surface((SCREEN_W, SCREEN_H))
            target = self.world_buf
        else:
            target = surf
        cam = Vector2(self.cam)
        if self.shake > 0:
            cam += Vector2(random.uniform(-self.shake, self.shake), random.uniform(-self.shake, self.shake))
        self.view_cam = cam
        view = pygame.Rect(int(cam.x), int(cam.y), SCREEN_W, SCREEN_H)
        view = view.clip(pygame.Rect(0, 0, self.map.pixel_w, self.map.pixel_h))
        target.fill((20, 22, 26))
        target.blit(self.map.surface, (0, 0), view)
        target.blit(self.blood_surface, (0, 0), view)
        self.bomb.draw(target, cam, self)
        for g in self.grenades:
            g.draw(target, cam)
        for r in self.ragdolls:
            r.draw(target, cam)
        for p in self.players:
            if p.alive:
                self.draw_player(target, p, cam)
        fx = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        for s in self.smokes:
            self.draw_smoke(fx, s, cam)
        for tr in self.tracers:
            a = tr[0] - cam
            b = tr[1] - cam
            alpha = int(255 * clamp(tr[2] / tr[3], 0, 1))
            pygame.draw.line(fx, (255, 232, 170, alpha), a, b, 2)
        for sw in self.shockwaves:
            pygame.draw.circle(fx, (*sw[4], int(180 * clamp(sw[3] / 0.8, 0, 1))),
                               (int(sw[0].x - cam.x), int(sw[0].y - cam.y)), int(sw[1]), 5)
        for pt in self.particles:
            p = pt[0] - cam
            if -20 < p.x < SCREEN_W + 20 and -20 < p.y < SCREEN_H + 20:
                pygame.draw.circle(target, pt[4], (int(p.x), int(p.y)), max(1, int(pt[3])))
        target.blit(fx, (0, 0))
        if scoped:
            zw = max(2, int(SCREEN_W / self.scope_zoom))
            zh = max(2, int(SCREEN_H / self.scope_zoom))
            rect = pygame.Rect(SCREEN_W // 2 - zw // 2, SCREEN_H // 2 - zh // 2, zw, zh)
            scaled = pygame.transform.smoothscale(target.subsurface(rect), (SCREEN_W, SCREEN_H))
            surf.blit(scaled, (0, 0))
            self.draw_scope(surf)
        if self.human.flash > 0:
            alpha = int(clamp(self.human.flash * 150, 0, 255))
            overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, alpha))
            surf.blit(overlay, (0, 0))
        if self.human.hurt > 0 and self.human.alive:
            overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            overlay.fill((190, 0, 0, int(self.human.hurt * 170)))
            surf.blit(overlay, (0, 0))
        self.draw_hud(surf)

    def draw_scope(self, surf):
        cx, cy = SCREEN_W // 2, SCREEN_H // 2
        radius = int(min(SCREEN_W, SCREEN_H) * 0.44)
        mask = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        mask.fill((0, 0, 0, 255))
        pygame.draw.circle(mask, (0, 0, 0, 0), (cx, cy), radius)
        surf.blit(mask, (0, 0))
        pygame.draw.circle(surf, (8, 8, 10), (cx, cy), radius + 8, 10)
        pygame.draw.circle(surf, (45, 45, 48), (cx, cy), radius + 2, 2)
        pygame.draw.line(surf, (18, 18, 20), (cx - radius, cy), (cx + radius, cy), 2)
        pygame.draw.line(surf, (18, 18, 20), (cx, cy - radius), (cx, cy + radius), 2)
        for i in range(1, 6):
            off = i * radius // 6
            for dx, dy in ((off, 0), (-off, 0), (0, off), (0, -off)):
                pygame.draw.circle(surf, (18, 18, 20), (cx + dx, cy + dy), 2)
        pygame.draw.circle(surf, (120, 30, 25), (cx, cy), 3)
        zoom_text = "x%.1f" % self.scope_zoom
        draw_text(surf, self.fonts.small, zoom_text, (210, 210, 210),
                  (cx + radius - 40, cy + radius - 24), center=True)

    def draw_player(self, surf, p, cam):
        sp = p.pos - cam
        if not (-50 < sp.x < SCREEN_W + 50 and -50 < sp.y < SCREEN_H + 50):
            return
        color = CT_COLOR if p.team == "CT" else T_COLOR
        dark = CT_DARK if p.team == "CT" else T_DARK
        d = Vector2(math.cos(p.angle), math.sin(p.angle))
        side = Vector2(-d.y, d.x)
        step = math.sin(p.step * math.tau) * 4 if p.vel.length() > 25 else 0
        pygame.draw.ellipse(surf, (25, 25, 28), (int(sp.x) - 16, int(sp.y) - 10, 32, 22))
        for sg in (-1, 1):
            boot = sp + side * (8 * sg) - d * (step * sg * 0.6)
            pygame.draw.circle(surf, (35, 34, 32), (int(boot.x), int(boot.y)), 5)
        if p.current == "knife":
            pygame.draw.line(surf, (200, 205, 210), sp + d * 8, sp + d * 26, 4)
        elif p.current in GRENADES:
            pygame.draw.circle(surf, (80, 90, 70), (int((sp + d * 20).x), int((sp + d * 20).y)), 6)
        else:
            pygame.draw.line(surf, (35, 36, 40), sp + d * 8, sp + d * 28, 7)
            pygame.draw.line(surf, (80, 82, 88), sp + d * 10, sp + d * 26, 3)
        pygame.draw.circle(surf, dark, (int(sp.x), int(sp.y)), 15)
        pygame.draw.circle(surf, color, (int(sp.x), int(sp.y)), 12)
        vest = sp - d * 2
        pygame.draw.circle(surf, dark, (int(vest.x), int(vest.y)), 8)
        head = sp + d * 5
        pygame.draw.circle(surf, SKIN, (int(head.x), int(head.y)), 7)
        pygame.draw.circle(surf, dark, (int(head.x), int(head.y)), 7, 2)
        if self.bomb.state == "carried" and self.bomb.carrier is p:
            pygame.draw.rect(surf, (40, 44, 34), (int(sp.x) - 8, int(sp.y) - 24, 16, 11))
            pygame.draw.rect(surf, (15, 15, 15), (int(sp.x) - 8, int(sp.y) - 24, 16, 11), 1)
        if p.team == self.human.team and p is not self.human:
            draw_text(surf, self.fonts.small, p.name, color, (sp.x, sp.y - 32), center=True, shadow=True)
        if p.action == "plant":
            self.progress_bar(surf, sp, p.action_t / 3.2, "Закладка бомбы", T_COLOR)
        elif p.action == "defuse":
            self.progress_bar(surf, sp, p.action_t / 5.0, "Обезвреживание", CT_COLOR)

    def progress_bar(self, surf, sp, frac, label, color):
        w = 110
        x = int(sp.x) - w // 2
        y = int(sp.y) - 50
        pygame.draw.rect(surf, (0, 0, 0), (x - 2, y - 2, w + 4, 12))
        pygame.draw.rect(surf, (50, 50, 50), (x, y, w, 8))
        pygame.draw.rect(surf, color, (x, y, int(w * clamp(frac, 0, 1)), 8))
        draw_text(surf, self.fonts.small, label, WHITE, (sp.x, y - 12), center=True)

    def draw_smoke(self, fx, s, cam):
        p = s["pos"] - cam
        if not (-250 < p.x < SCREEN_W + 250 and -250 < p.y < SCREEN_H + 250):
            return
        r = s["r"]
        for i in range(9):
            a = i * 2.399 + s["seed"]
            rr = r * (0.42 + 0.16 * math.sin(i * 3.1 + s["seed"]))
            off = Vector2(math.cos(a), math.sin(a)) * r * 0.48
            pygame.draw.circle(fx, (155, 160, 158, 165), (int(p.x + off.x), int(p.y + off.y)), int(rr))
        pygame.draw.circle(fx, (125, 130, 128, 120), (int(p.x), int(p.y)), int(r * 0.7))

    def draw_hud(self, surf):
        f = self.fonts
        p = self.human
        # миникарта
        mw, mh = 264, 168
        mx, my = 12, 12
        pygame.draw.rect(surf, (0, 0, 0), (mx - 3, my - 3, mw + 6, mh + 6))
        surf.blit(self.map.minimap, (mx, my))
        sx, sy = mw / self.map.pixel_w, mh / self.map.pixel_h
        for q in self.players:
            if not q.alive:
                continue
            if q.team == p.team or q is p:
                col = CT_COLOR if q.team == "CT" else T_COLOR
                if q is p:
                    col = WHITE
                pygame.draw.circle(surf, col, (int(mx + q.pos.x * sx), int(my + q.pos.y * sy)), 3)
        for ping in self.enemy_pings:
            pygame.draw.circle(surf, (240, 70, 60), (int(mx + ping[0].x * sx), int(my + ping[0].y * sy)), 3)
        if self.bomb.state == "planted":
            pygame.draw.circle(surf, (255, 60, 40), (int(mx + self.bomb.pos.x * sx), int(my + self.bomb.pos.y * sy)), 4)
        elif self.bomb.state == "ground":
            pygame.draw.circle(surf, (255, 200, 60), (int(mx + self.bomb.pos.x * sx), int(my + self.bomb.pos.y * sy)), 3)
        pygame.draw.rect(surf, (120, 120, 125), (mx - 3, my - 3, mw + 6, mh + 6), 1)
        # счёт и время
        cx = SCREEN_W // 2
        pygame.draw.rect(surf, (0, 0, 0), (cx - 160, 8, 320, 52))
        pygame.draw.rect(surf, (60, 60, 65), (cx - 160, 8, 320, 52), 1)
        draw_text(surf, f.big, str(self.scores["CT"]), CT_COLOR, (cx - 110, 34), center=True)
        draw_text(surf, f.big, str(self.scores["T"]), T_COLOR, (cx + 110, 34), center=True)
        if self.bomb.state == "planted":
            t = max(0, self.bomb.timer)
            col = (255, 80, 55) if t < 10 else (255, 200, 90)
        else:
            t = max(0, self.round_time)
            col = WHITE if t > 20 else (255, 120, 90)
        draw_text(surf, f.big, "%d:%02d" % (int(t) // 60, int(t) % 60), col, (cx, 34), center=True)
        # лента убийств
        y = 70
        for k in self.killfeed[-6:]:
            if len(k) == 7:
                s = "%s %s" % (k[0], k[2])
                col = CT_COLOR if k[1] == "CT" else T_COLOR
            else:
                s = "%s  [%s]  %s" % (k[0], k[4], k[2])
                col = CT_COLOR if k[1] == "CT" else T_COLOR
            r = f.small.size(s)[0]
            draw_text(surf, f.small, s, col, (SCREEN_W - 14 - r, y))
            y += 21
        # нижняя панель
        pygame.draw.rect(surf, (0, 0, 0), (0, SCREEN_H - 64, SCREEN_W, 64))
        pygame.draw.line(surf, (70, 70, 76), (0, SCREEN_H - 64), (SCREEN_W, SCREEN_H - 64), 1)
        hp = max(0, int(p.health))
        hp_col = (120, 220, 120) if hp > 50 else (240, 190, 80) if hp > 20 else (240, 70, 60)
        draw_text(surf, f.big, str(hp), hp_col, (26, SCREEN_H - 34), center=True)
        draw_text(surf, f.small, "HP", GRAY, (26, SCREEN_H - 12), center=True)
        pygame.draw.rect(surf, (45, 45, 50), (64, SCREEN_H - 44, 130, 12))
        pygame.draw.rect(surf, hp_col, (64, SCREEN_H - 44, int(130 * hp / 100), 12))
        draw_text(surf, f.small, "Броня %d" % int(p.armor), (150, 190, 230), (64, SCREEN_H - 22))
        money_col = (150, 220, 140) if p.money >= 1000 else (230, 130, 110)
        draw_text(surf, f.mid, "$%d" % p.money, money_col, (220, SCREEN_H - 34))
        if p.current in GRENADES:
            wname = GRENADES[p.current]["name"]
            ammo = "x%d" % p.grenades[p.current]
        elif p.current == "knife":
            wname = "Нож"
            ammo = ""
        else:
            wname = p.wdef["name"]
            ammo = "%d / %d" % (p.weapon.mag, p.weapon.reserve)
            if p.weapon.reload_t > 0:
                ammo = "Перезарядка..."
        draw_text(surf, f.big, ammo, WHITE, (SCREEN_W - 30, SCREEN_H - 38), center=True)
        draw_text(surf, f.small, wname, GRAY, (SCREEN_W - 30, SCREEN_H - 13), center=True)
        gren = "  ".join("%s:%d" % (GRENADES[g]["name"].split(" ")[0], p.grenades[g]) for g in GRENADES if p.grenades[g])
        if gren:
            draw_text(surf, f.small, gren, (190, 190, 150), (SCREEN_W - 300, SCREEN_H - 13))
        if self.bomb.state == "carried" and self.bomb.carrier is p:
            draw_text(surf, f.small, "У вас бомба! E на точке A/B — заложить", T_COLOR, (SCREEN_W // 2, SCREEN_H - 90), center=True)
        if self.notice_t > 0:
            draw_text(surf, f.mid, self.notice_text, WHITE, (SCREEN_W // 2, 105), center=True)
        if not p.alive and self.state in ("live", "freeze"):
            mates = [q for q in self.players if q.alive and q.team == p.team]
            if mates:
                self.spectate_idx %= len(mates)
                draw_text(surf, f.mid, "Наблюдение: %s (пробел — сменить)" % mates[self.spectate_idx].name,
                          GRAY, (SCREEN_W // 2, SCREEN_H - 120), center=True)
        if p.alive and not self.buy_open and self.state == "live":
            self.draw_crosshair(surf)
        if self.buy_open:
            self.draw_buy(surf)
        if self.scoreboard:
            self.draw_scoreboard(surf)
        if self.state == "over":
            self.draw_center_message(surf, self.over_message, self.over_sub)
        elif self.state == "matchover":
            self.draw_center_message(surf, self.over_message,
                                     "Счёт %d : %d. Enter — новый матч, Esc — меню" %
                                     (self.scores["CT"], self.scores["T"]))
        elif self.state == "freeze":
            draw_text(surf, f.big, "Закупка" if self.buy_time > 0 else "Приготовьтесь",
                      (240, 220, 150), (SCREEN_W // 2, 165), center=True)
        if self.paused:
            overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 170))
            surf.blit(overlay, (0, 0))
            draw_text(surf, f.huge, "Пауза", WHITE, (SCREEN_W // 2, SCREEN_H // 2 - 40), center=True)
            draw_text(surf, f.mid, "Esc — продолжить, Q — выйти в меню", GRAY,
                      (SCREEN_W // 2, SCREEN_H // 2 + 30), center=True)

    def draw_crosshair(self, surf):
        m = Vector2(pygame.mouse.get_pos())
        p = self.human
        scoped = self.is_scoped()
        gap = (4 if scoped else 6) + p.vel.length() * 0.025
        if p.current not in GRENADES and p.current != "knife":
            gap += p.weapon.heat * 1.6
        col = (250, 90, 75) if self.hitmark > 0 or self.killmark > 0 else (210, 220, 210)
        if scoped:
            col = (250, 90, 75)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            pygame.draw.line(surf, col, (m.x + dx * gap, m.y + dy * gap),
                             (m.x + dx * (gap + 7), m.y + dy * (gap + 7)), 2)
        pygame.draw.circle(surf, col, (int(m.x), int(m.y)), 1)
        if self.hitmark > 0 or self.killmark > 0:
            r = 9 if self.killmark > 0 else 7
            for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                pygame.draw.line(surf, (255, 70, 55), (m.x + dx * 3, m.y + dy * 3),
                                 (m.x + dx * r, m.y + dy * r), 2)

    def draw_center_message(self, surf, title, sub):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        surf.blit(overlay, (0, 0))
        draw_text(surf, self.fonts.big, title, WHITE, (SCREEN_W // 2, SCREEN_H // 2 - 40), center=True)
        draw_text(surf, self.fonts.mid, sub, GRAY, (SCREEN_W // 2, SCREEN_H // 2 + 5), center=True)

    def draw_buy(self, surf):
        items = buy_items(self.human.team)
        w, h = 500, 430
        x, y = SCREEN_W // 2 - w // 2, SCREEN_H // 2 - h // 2
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 90))
        surf.blit(overlay, (0, 0))
        pygame.draw.rect(surf, (24, 26, 32), (x, y, w, h))
        pygame.draw.rect(surf, (110, 110, 120), (x, y, w, h), 2)
        draw_text(surf, self.fonts.big, "Закупка", WHITE, (x + w // 2, y + 28), center=True)
        draw_text(surf, self.fonts.mid, "$%d" % self.human.money, (150, 220, 140),
                  (x + w - 70, y + 28), center=True)
        self.buy_rects = []
        ry = y + 62
        for i, (item_id, name, price) in enumerate(items):
            rect = pygame.Rect(x + 16, ry, w - 32, 34)
            owned = ((item_id == "armor" and self.human.armor >= 100) or
                     (item_id in GRENADES and self.human.grenades[item_id] > 0) or
                     (item_id in self.human.weapons))
            hover = rect.collidepoint(pygame.mouse.get_pos())
            bg = (58, 64, 74) if hover else (38, 41, 48)
            if owned:
                bg = (36, 58, 42)
            pygame.draw.rect(surf, bg, rect)
            pygame.draw.rect(surf, (80, 82, 90), rect, 1)
            draw_text(surf, self.fonts.mid, "%d. %s" % (i + 1, name),
                      (150, 160, 160) if owned else WHITE, (rect.x + 10, rect.y + 17), center=False)
            draw_text(surf, self.fonts.mid, "$%d" % price, (170, 210, 150), (rect.right - 60, rect.y + 17), center=True)
            self.buy_rects.append((rect, item_id))
            ry += 38
        draw_text(surf, self.fonts.small, "B / Esc — закрыть. Покупка доступна в начале раунда.",
                  GRAY, (x + w // 2, y + h - 16), center=True)

    def draw_scoreboard(self, surf):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        surf.blit(overlay, (0, 0))
        w, h = 720, 470
        x, y = SCREEN_W // 2 - w // 2, SCREEN_H // 2 - h // 2
        pygame.draw.rect(surf, (22, 25, 30), (x, y, w, h))
        pygame.draw.rect(surf, (100, 100, 110), (x, y, w, h), 2)
        draw_text(surf, self.fonts.big, "Счёт: CT %d — %d T" % (self.scores["CT"], self.scores["T"]),
                  WHITE, (x + w // 2, y + 30), center=True)
        ry = y + 70
        for team, names_col in (("CT", CT_COLOR), ("T", T_COLOR)):
            draw_text(surf, self.fonts.mid, "Спецназ" if team == "CT" else "Террористы",
                      names_col, (x + 30, ry))
            draw_text(surf, self.fonts.small, "Убийства", GRAY, (x + 430, ry + 4))
            draw_text(surf, self.fonts.small, "Смерти", GRAY, (x + 530, ry + 4))
            draw_text(surf, self.fonts.small, "Деньги", GRAY, (x + 620, ry + 4))
            ry += 28
            for p in self.players:
                if p.team != team:
                    continue
                if p is self.human:
                    pygame.draw.rect(surf, (50, 55, 65), (x + 20, ry - 3, w - 40, 26))
                col = WHITE if p.alive else GRAY
                draw_text(surf, self.fonts.mid, p.name + (" (бот)" if p.is_bot else ""), col, (x + 34, ry + 8))
                draw_text(surf, self.fonts.mid, str(p.kills), col, (x + 455, ry + 8), center=True)
                draw_text(surf, self.fonts.mid, str(p.deaths), col, (x + 552, ry + 8), center=True)
                draw_text(surf, self.fonts.mid, str(p.money), col, (x + 645, ry + 8), center=True)
                ry += 28
            ry += 14

    # ---------- ввод ----------
    def handle_event(self, event):
        if event.type == pygame.KEYUP and event.key == pygame.K_TAB:
            self.scoreboard = False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_TAB:
                self.scoreboard = True
                return None
            if self.state == "matchover":
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.new_match()
                elif event.key == pygame.K_ESCAPE:
                    return "menu"
                return None
            if event.key == pygame.K_ESCAPE:
                if self.buy_open:
                    self.buy_open = False
                else:
                    self.paused = not self.paused
                return None
            if self.paused:
                if event.key == pygame.K_q:
                    return "menu"
                return None
            if event.key == pygame.K_b and self.human.alive and self.buy_time > 0:
                self.buy_open = not self.buy_open
                self.audio.play("ui")
                return None
            if self.buy_open:
                idx = None
                if pygame.K_1 <= event.key <= pygame.K_9:
                    idx = event.key - pygame.K_1
                items = buy_items(self.human.team)
                if idx is not None and idx < len(items):
                    self.buy_item(self.human, items[idx][0])
                return None
            if not self.human.alive:
                if event.key == pygame.K_SPACE:
                    self.spectate_idx += 1
                return None
            if event.key == pygame.K_r:
                self.human.start_reload()
            elif event.key == pygame.K_1:
                self.human.switch(self.human.slots[2] or self.human.slots[1] or "knife")
            elif event.key == pygame.K_2:
                self.human.switch(self.human.slots[1] or "knife")
            elif event.key == pygame.K_3:
                self.human.switch("knife")
            elif event.key in (pygame.K_4, pygame.K_5, pygame.K_6):
                g = {pygame.K_4: "he", pygame.K_5: "flash", pygame.K_6: "smoke"}[event.key]
                self.human.switch(g)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.buy_open:
                for rect, item_id in self.buy_rects:
                    if rect.collidepoint(event.pos):
                        self.buy_item(self.human, item_id)
                        break
            elif not self.paused and self.human.alive:
                self.mouse_down = True
                self.human.trigger_clicked = True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.mouse_down = False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            if not self.paused and self.human.alive and self.human.current == "awp" and not self.buy_open:
                self.scope_on = not self.scope_on
                self.audio.play("ui")
        if event.type == pygame.MOUSEWHEEL and self.human.alive and not self.buy_open and not self.paused:
            if self.is_scoped():
                self.scope_zoom = clamp(self.scope_zoom + (0.15 if event.y > 0 else -0.15), 1.4, 3.0)
                return None
            owned = [w for w in (self.human.slots[2], self.human.slots[1], "knife") if w]
            owned += [g for g in GRENADES if self.human.grenades[g] > 0]
            if owned:
                try:
                    i = owned.index(self.human.current)
                except ValueError:
                    i = 0
                self.human.switch(owned[(i + (-1 if event.y > 0 else 1)) % len(owned)])
        return None


class Menu:
    def __init__(self, fonts, audio):
        self.fonts = fonts
        self.audio = audio
        cx = SCREEN_W // 2
        self.buttons = [
            ("CT", pygame.Rect(cx - 360, 330, 320, 58), "Играть за спецназ (CT)"),
            ("T", pygame.Rect(cx - 360, 402, 320, 58), "Играть за террористов (T)"),
            ("quit", pygame.Rect(cx - 360, 474, 320, 58), "Выход"),
        ]
        self.hover = None

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hover = None
            for key, rect, _ in self.buttons:
                if rect.collidepoint(event.pos):
                    self.hover = key
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, rect, _ in self.buttons:
                if rect.collidepoint(event.pos):
                    self.audio.play("ui")
                    return key
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_1:
                return "CT"
            if event.key == pygame.K_2:
                return "T"
            if event.key == pygame.K_ESCAPE:
                return "quit"
        return None

    def draw(self, surf):
        surf.fill((17, 19, 24))
        for i in range(0, SCREEN_W, 64):
            pygame.draw.line(surf, (23, 26, 32), (i, 0), (i, SCREEN_H))
        for i in range(0, SCREEN_H, 64):
            pygame.draw.line(surf, (23, 26, 32), (0, i), (SCREEN_W, i))
        pygame.draw.circle(surf, (28, 34, 44), (180, 560), 260)
        pygame.draw.circle(surf, (44, 34, 26), (1100, 160), 240)
        cx = SCREEN_W // 2
        draw_text(surf, self.fonts.huge, "CS 2D", WHITE, (cx, 130), center=True)
        draw_text(surf, self.fonts.big, "Legendary Memory", (200, 170, 90), (cx, 192), center=True)
        draw_text(surf, self.fonts.mid, "5 на 5 против ботов • бомба • рагдолл • кровь", GRAY, (cx, 240), center=True)
        for key, rect, label in self.buttons:
            hover = self.hover == key
            col = (64, 84, 108) if key == "CT" else (110, 76, 44) if key == "T" else (70, 44, 44)
            if hover:
                col = tuple(min(255, c + 28) for c in col)
            pygame.draw.rect(surf, col, rect, border_radius=8)
            pygame.draw.rect(surf, (170, 170, 180), rect, 2, border_radius=8)
            draw_text(surf, self.fonts.mid, label, WHITE, rect.center, center=True)
        x = cx + 30
        draw_text(surf, self.fonts.big, "Управление", WHITE, (x, 326))
        lines = [
            "WASD — движение, мышь — прицел",
            "ЛКМ — огонь, R — перезарядка",
            "Shift — тихий шаг, E — бомба",
            "1/2/3 — оружие, 4/5/6 — гранаты",
            "B — закупка, Tab — счёт, Esc — пауза",
            "Колесо мыши — смена оружия / зум AWP",
            "ПКМ — оптический прицел AWP",
            "F11 — полноэкранный режим",
            "Пробел после смерти — наблюдение",
        ]
        y = 368
        for line in lines:
            draw_text(surf, self.fonts.small, line, GRAY, (x, y))
            y += 26
        draw_text(surf, self.fonts.small, "Цель: CT — не дать заложить бомбу или обезвредить её.",
                  (160, 170, 180), (x, y + 14))
        draw_text(surf, self.fonts.small, "T — заложить бомбу на A или B и дождаться взрыва.",
                  (160, 170, 180), (x, y + 40))
        draw_text(surf, self.fonts.small, "Pygame • сборка .exe через GitHub Actions",
                  (90, 95, 105), (cx, SCREEN_H - 24), center=True)


def selftest():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.mixer.pre_init(Audio.SR, -16, 1, 256)
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    fonts = Fonts()
    audio = Audio()
    game = Game("CT", all_bots=True, fonts=fonts, audio=audio, autotest=True)
    # связность карты
    targets = [game.map.site_points["A"][0], game.map.site_points["B"][0],
               random.choice(game.map.ct_spawns), random.choice(game.map.t_spawns)]
    for sp in game.map.t_spawns[::7] + game.map.ct_spawns[::7]:
        for t in targets:
            assert game.path.find(sp, t), (sp, t)
    # raycast должен упираться в стену
    d, hit = game.map.raycast(100, 100, 1, 0, 5000)
    assert d < 5000
    # покупки
    p = game.players[0]
    p.armor = 0
    p.money = 10000
    assert game.buy_item(p, "armor", quiet=True)
    assert game.buy_item(p, "ak47" if p.team == "T" else "m4a1", quiet=True)
    assert game.buy_item(p, "he", quiet=True)
    game.state = "live"
    # стрельба, кровь, рагдолл, гранаты
    victim = next(q for q in game.players if q.team != p.team)
    victim.pos = p.pos + Vector2(220, 0)
    p.angle = 0
    p.current = p.slots[2]
    game.try_fire(p)
    game.blood_spray(victim.pos, Vector2(1, 0), 10)
    game.damage(victim, 500, Vector2(1, 0), p, p.current)
    assert not victim.alive and game.ragdolls
    game.throw_grenade(p, "he", p.pos + Vector2(300, 0))
    game.throw_grenade(p, "smoke", p.pos + Vector2(400, 100))
    p.grenades["flash"] = 1
    game.throw_grenade(p, "flash", p.pos + Vector2(200, 200))
    # оптика AWP
    p.give("awp")
    p.current = "awp"
    game.scope_on = True
    assert game.is_scoped()
    game.mouse_world()
    game.draw(screen)
    game.scope_zoom = 2.4
    game.draw(screen)
    game.scope_on = False
    # бомба
    t = next(q for q in game.players if q.team == "T")
    game.bomb.carrier = t
    game.bomb.state = "carried"
    t.pos = Vector2(game.map.site_points["A"][0])
    game.complete_plant(t)
    assert game.bomb.state == "planted"
    game.bomb.timer = 0.2
    for i in range(1500):
        game.update(1 / 60)
        game.draw(screen)
        if game.state == "matchover" and i % 60 == 0:
            game.new_match()
    print("SELFTEST OK")
    pygame.quit()


def main():
    if "--selftest" in sys.argv:
        selftest()
        return
    pygame.mixer.pre_init(Audio.SR, -16, 1, 256)
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("CS 2D — Legendary Memory")
    clock = pygame.time.Clock()
    fonts = Fonts()
    audio = Audio()
    menu = Menu(fonts, audio)
    game = None
    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.033)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                return
            if game is None:
                action = menu.handle_event(event)
                if action == "quit":
                    pygame.quit()
                    return
                if action in ("CT", "T"):
                    game = Game(action, fonts=fonts, audio=audio)
            else:
                action = game.handle_event(event)
                if action == "menu":
                    game = None
                elif action == "quit":
                    pygame.quit()
                    return
        if game is None:
            menu.draw(screen)
        else:
            if not game.paused:
                game.update(dt)
            game.draw(screen)
        pygame.display.flip()


if __name__ == "__main__":
    main()
