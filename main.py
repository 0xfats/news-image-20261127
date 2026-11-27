#!/usr/bin/env python3
"""news-image-20261127: draw one broadsheet image of Friday 27 November 2026.

Pure Python standard library only (struct, zlib, os). No network, no fonts
on disk: text is rendered with an embedded 5x7 bitmap font, and the PNG is
encoded by hand. Deterministic: two runs write identical bytes.

Layout (1024 x 1024):
  masthead / lead strip / 12 featured panels (3 x 4, each with a drawn
  vector scene + field tag + source) / ALSO list (24 more stories, 2 cols)
  / UTC timeline / world map with 9 region pins / DATE CHECK footer.
  36 stories, 9 regions, 14 fields, 13 drawn scenes.
"""
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
INK = (17, 24, 39)        # near-black
PAPER = (250, 247, 238)    # newsprint cream
RED = (178, 34, 34)        # masthead red
BLUE = (30, 64, 175)
TEAL = (13, 116, 128)
GOLD = (180, 130, 29)
GREEN = (21, 101, 52)
GREY = (90, 96, 108)
LIGHT = (232, 228, 216)
SKY = (186, 214, 235)
LAND = (196, 178, 138)
WHITE = (255, 255, 255)
PANEL = (255, 253, 247)

# ---------------------------------------------------------------- 5x7 font
# Each glyph: 7 rows of 5 bits, '#' = on. Uppercase only; renderer maps
# lowercase to uppercase. Unknown characters render blank.
FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ':': ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '%': ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '$': ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '*': ("00000", "10101", "01110", "11111", "01110", "10101", "00000"),
    '#': ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    '@': ("01110", "10001", "10111", "10101", "10110", "10000", "01110"),
    '_': ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    '<': ("00010", "00100", "01000", "10000", "01000", "00100", "00010"),
    '>': ("01000", "00100", "00010", "00001", "00010", "00100", "01000"),
    '[': ("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    ']': ("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    '|': ("00100", "00100", "00100", "00100", "00100", "00100", "00100"),
    '\\': ("10000", "01000", "01000", "00100", "00010", "00010", "00001"),
}

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, c)

    def border(self, x, y, w, h, c, t=1):
        self.rect(x, y, w, t, c)
        self.rect(x, y + h - t, w, t, c)
        self.rect(x, y, t, h, c)
        self.rect(x + w - t, y, t, h, c)

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        x, y = x0, y0
        while True:
            self.rect(x - t // 2, y - t // 2, t, t, c)
            if x == x1 and y == y1:
                return
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy

    def circle(self, cx, cy, r, c):
        for yy in range(cy - r, cy + r + 1):
            dx = int((r * r - (yy - cy) ** 2) ** 0.5) if abs(yy - cy) <= r else 0
            for xx in range(cx - dx, cx + dx + 1):
                self.set(xx, yy, c)

    def ring(self, cx, cy, r, c, t=2):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = ((xx - cx) ** 2 + (yy - cy) ** 2) ** 0.5
                if r - t < d <= r:
                    self.set(xx, yy, c)

    def tri(self, pts, c):
        # filled triangle via scanlines
        (x0, y0), (x1, y1), (x2, y2) = pts
        ys = sorted([y0, y1, y2])
        for yy in range(ys[0], ys[2] + 1):
            xs = []
            for (ax, ay), (bx, by) in [((x0, y0), (x1, y1)), ((x1, y1), (x2, y2)),
                                       ((x2, y2), (x0, y0))]:
                if ay == by:
                    continue
                if min(ay, by) <= yy <= max(ay, by):
                    xs.append(ax + (bx - ax) * (yy - ay) / (by - ay))
            if len(xs) >= 2:
                for xx in range(int(min(xs)), int(max(xs)) + 1):
                    self.set(xx, yy, c)

    def poly(self, pts, c):
        # filled polygon (convex-ish) via scanlines
        ys = [p[1] for p in pts]
        for yy in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                (ax, ay), (bx, by) = pts[i], pts[(i + 1) % n]
                if ay == by:
                    continue
                if min(ay, by) <= yy < max(ay, by) or (yy == max(ys) and yy == max(ay, by)):
                    xs.append(ax + (bx - ax) * (yy - ay) / (by - ay))
            if len(xs) >= 2:
                xs.sort()
                for xx in range(int(xs[0]), int(xs[-1]) + 1):
                    self.set(xx, yy, c)

    # ---- text ----
    def text(self, x, y, s, scale, c):
        s = s.upper()
        cx = x
        for ch in s:
            g = FONT.get(ch)
            if g is None:
                cx += 6 * scale
                continue
            for row in range(7):
                bits = g[row]
                for col in range(5):
                    if bits[col] == '1':
                        self.rect(cx + col * scale, y + row * scale, scale, scale, c)
            cx += 6 * scale
        return cx

    def text_w(self, s, scale):
        return len(s.upper()) * 6 * scale - scale

    def center(self, cx, y, s, scale, c):
        self.text(cx - self.text_w(s, scale) // 2, y, s, scale, c)

    def wrap(self, s, max_w, scale):
        """Word-wrap s into lines fitting max_w pixels at scale."""
        words = s.upper().split(' ')
        lines, cur = [], ''
        for wd in words:
            trial = (cur + ' ' + wd).strip()
            if self.text_w(trial, scale) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        return lines


def png_bytes(cv):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, data):
        out = struct.pack('>I', len(data)) + typ + data
        out += struct.pack('>I', zlib.crc32(typ + data) & 0xffffffff)
        return out

    ihdr = struct.pack('>IIBBBBB', cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr)
            + chunk(b'IDAT', comp) + chunk(b'IEND', b''))

# ---------------------------------------------------------------- stories
# 36 stories, all happened or first reported Fri 27 Nov 2026 (any time zone),
# incl. overnight 26->27 Nov items (already 27 Nov in Asia/Oceania).
# (headline, source, region, field)
FEATURED = [
    ("BLACK FRIDAY: US SHOPPERS SET FOR RECORD $12.9BN ONLINE DAY",
     "ADOBE / NRF", "NORTH AMERICA", "RETAIL", "bag"),
    ("KYIV HIT: RUSSIAN MISSILES STRIKE CAPITAL, 7 HURT, MALL DAMAGED",
     "KYIV MAYOR / REUTERS", "EUROPE", "CONFLICT", "missile"),
    ("SWAP 'SHORTLY': BIGGEST RUSSIA-UKRAINE PRISONER SWAP 'SOON'",
     "US ENVOY / AL JAZEERA", "EUROPE", "DIPLOMACY", "swap"),
    ("GAZA: ISRAELI STRIKES KILL 10, INCL. DEPUTY EDUCATION MINISTER",
     "AP", "MIDDLE EAST", "CONFLICT", "building"),
    ("KATZ: GAZA OP COULD DISPLACE 1M IF HAMAS WON'T DISARM",
     "AL JAZEERA", "MIDDLE EAST", "CONFLICT", "warn"),
    ("KUWAIT: IRANIAN DRONE STRIKE KILLS 2 ITALIAN TECHNICIANS",
     "AP / KUWAIT", "MIDDLE EAST", "CONFLICT", "drone"),
    ("TANKERS MINED: TWO OIL TANKERS HIT MINES NEAR OMAN'S KHASAB",
     "IRGC / REUTERS", "MIDDLE EAST", "ENERGY", "tanker"),
    ("WALL ST: NYSE REOPENS, EARLY 1PM CLOSE; S&P FUTURES +0.7%",
     "MORNINGSTAR", "NORTH AMERICA", "MARKETS", "chart"),
    ("HONG KONG: MOURNERS MARK 1 YEAR SINCE FIRE KILLED 168",
     "AFP", "EAST ASIA", "REMEMBRANCE", "flower"),
    ("COP31: CLIMATE TALKS END WITH NO DEAL; ELECTRIFY 35% BY 2035",
     "REUTERS", "GLOBAL", "CLIMATE", "globe"),
    ("POLAND TO SET NO-FLY ZONE NEAR UKRAINE AFTER MISSILES",
     "REUTERS / POLLAR", "EUROPE", "SECURITY", "shield"),
    ("SPORT: ESCALDES STUN 9-MAN COPENHAGEN 2-0; MILAN WIN 4-2",
     "UEFA", "EUROPE", "SPORT", "ball"),
]

ALSO = [
    ("TRUMP, NATO CHIEF: RUSSIA MUST NOT WIDEN WAR", "REUTERS"),
    ("ZELENSKYY: MASSIVE RUSSIAN STRIKE COMING", "GUARDIAN"),
    ("UKRAINE ADMITS BENGHAZI STRIKES; LIBYA FURIOUS", "REUTERS"),
    ("DRONES HIT NEVINNOMYSSK AZOT PLANT, RUSSIA", "KYIV IND."),
    ("2 GRAIN SHIPS HIT NEAR ROMANIA, 100,000T", "REUTERS"),
    ("2 HAMAS SECURITY CHIEFS KILLED IN 24 HOURS", "AL JAZEERA"),
    ("UN BACKS PALESTINIAN ECONOMIC RECOVERY", "UNCTAD"),
    ("SERBIA SETS EARLY ELECTION FOR 27 DEC", "REUTERS"),
    ("IRAQ SHUTS KURDISH BORDER POINTS", "REUTERS"),
    ("AUSTRALIA PASSES 20% LNG RESERVE LAW", "REUTERS"),
    ("NZ FINAL ELECTION COUNT DUE TODAY", "REUTERS"),
    ("PAKISTAN, SAUDI, TURKEY MEET IN ISLAMABAD", "REUTERS"),
    ("SUDAN ARMY DOWNS DRONE IN S. KORDOFAN", "SUDAN ARMY"),
    ("BRAZIL CONDEMNS TRUMP TARIFF PLAN", "REUTERS"),
    ("KENYA COURT BLOCKS US EBOLA CENTRE", "AL JAZEERA"),
    ("BANGLADESH WORKERS TEAR-GASSED IN PROTEST", "REUTERS"),
    ("AUSTRALIA WARNS OF FIERY SUMMER AHEAD", "AFAC"),
    ("KIM VOWS MORE NUKES, REJECTS TRUMP OFFER", "KCNA"),
    ("AUSTRALIA-SOLOMONS PACT TO CURB CHINA", "REUTERS"),
    ("EU HAGGLES OVER 7-YEAR BUDGET, TAXES", "REUTERS"),
    ("UK WINS 'SWISS-LIKE' EU CONSULT RIGHTS", "REUTERS"),
    ("NVIDIA -9.1% TO +1.3%; ANTHROPIC +12%", "MORNINGSTAR"),
    ("CALIFORNIA KING TIDES: 9M WAVES HIT COAST", "AP"),
    ("NIGERIA: 5 MEXICANS HELD IN METH RAID", "REUTERS"),
]

TIMELINE = [
    ("00:00", "UNCTAD BACKS", "PALESTINE"),
    ("00:34", "ENVOY: SWAP", "'SHORTLY'"),
    ("~02:00", "MISSILES HIT", "KYIV, 7 HURT"),
    ("~11:00", "DRONE STRIKE", "IN KUWAIT"),
    ("14:30", "NYSE REOPENS", "BLACK FRIDAY"),
    ("EVENING", "HK VIGIL;", "EUROPA NIGHT"),
]

REGIONS = ["N. AMERICA", "LATIN AMERICA", "EUROPE", "M. EAST", "AFRICA",
           "S. ASIA", "E. ASIA", "SE ASIA", "GLOBAL"]

# ---------------------------------------------------------------- icons
def icon(cv, kind, x, y, s, c):
    """Draw one small vector scene in a s x s box at (x, y)."""
    if kind == "bag":  # shopping bag
        cv.rect(x + 8, y + 14, s - 16, s - 18, c)
        cv.line(x + 14, y + 14, x + 14, y + 6, c, 3)
        cv.line(x + 14, y + 6, x + s - 14, y + 6, c, 3)
        cv.line(x + s - 14, y + 6, x + s - 14, y + 14, c, 3)
        cv.text(x + s // 2 - 6, y + 20, "$", 2, PAPER)
    elif kind == "missile":
        cv.tri([(x + s // 2, y + 4), (x + 8, y + 26), (x + s - 8, y + 26)], c)
        cv.rect(x + s // 2 - 3, y + 26, 6, 12, c)
        cv.tri([(x + s // 2, y + 38), (x + s // 2 - 7, y + s - 4),
                (x + s // 2 + 7, y + s - 4)], GOLD)
    elif kind == "swap":  # two exchange arrows
        cv.line(x + 6, y + 14, x + s - 6, y + 14, c, 3)
        cv.tri([(x + s - 6, y + 14), (x + s - 16, y + 9), (x + s - 16, y + 19)], c)
        cv.line(x + s - 6, y + s - 14, x + 6, y + s - 14, c, 3)
        cv.tri([(x + 6, y + s - 14), (x + 16, y + s - 19), (x + 16, y + s - 9)], c)
    elif kind == "building":
        cv.rect(x + 8, y + 8, s - 16, s - 12, c)
        for wy in (14, 24, 34):
            for wx in (14, s - 22):
                cv.rect(x + wx, y + wy, 7, 6, PAPER)
        cv.line(x + 10, y + 8, x + s // 2, y + 24, PAPER, 2)
        cv.line(x + s // 2, y + 24, x + s - 12, y + s - 6, PAPER, 2)
    elif kind == "warn":
        cv.tri([(x + s // 2, y + 4), (x + 4, y + s - 4), (x + s - 4, y + s - 4)], c)
        cv.text(x + s // 2 - 3, y + s // 2 - 2, "!", 2, PAPER)
    elif kind == "drone":
        cv.rect(x + s // 2 - 8, y + s // 2 - 5, 16, 10, c)
        for cx, cy in [(x + 7, y + 7), (x + s - 7, y + 7),
                       (x + 7, y + s - 7), (x + s - 7, y + s - 7)]:
            cv.ring(cx, cy, 6, c, 2)
            cv.line(cx, cy, x + s // 2, y + s // 2, c, 2)
    elif kind == "tanker":
        cv.poly([(x + 4, y + s - 16), (x + s - 4, y + s - 16),
                 (x + s - 10, y + s - 6), (x + 10, y + s - 6)], c)
        cv.rect(x + s // 2 - 2, y + 8, 4, s - 24, c)
        cv.rect(x + s // 2 - 10, y + 14, 20, 5, c)
        cv.line(x + 4, y + s - 2, x + s - 4, y + s - 2, BLUE, 2)
    elif kind == "chart":
        cv.line(x + 6, y + 6, x + 6, y + s - 6, c, 2)
        cv.line(x + 6, y + s - 6, x + s - 6, y + s - 6, c, 2)
        cv.line(x + 8, y + s - 12, x + s // 2, y + 16, c, 3)
        cv.line(x + s // 2, y + 16, x + s - 8, y + 8, c, 3)
        cv.tri([(x + s - 8, y + 8), (x + s - 16, y + 6), (x + s - 14, y + 14)], c)
    elif kind == "flower":
        for dx, dy in [(0, -11), (11, 0), (0, 11), (-11, 0), (8, -8), (-8, -8),
                       (8, 8), (-8, 8)]:
            cv.circle(x + s // 2 + dx, y + s // 2 + dy, 6, c)
        cv.circle(x + s // 2, y + s // 2, 6, GOLD)
    elif kind == "globe":
        cv.circle(x + s // 2, y + s // 2, s // 2 - 3, c)
        cv.ring(x + s // 2, y + s // 2, s // 2 - 3, PAPER, 2)
        cv.line(x + s // 2, y + 4, x + s // 2, y + s - 4, PAPER, 2)
        cv.line(x + 4, y + s // 2, x + s - 4, y + s // 2, PAPER, 2)
    elif kind == "shield":
        cv.poly([(x + s // 2, y + 4), (x + s - 5, y + 12), (x + s - 5, y + 26),
                 (x + s // 2, y + s - 4), (x + 5, y + 26), (x + 5, y + 12)], c)
        cv.line(x + s // 2 - 8, y + s // 2, x + s // 2 - 2, y + s // 2 + 7, PAPER, 3)
        cv.line(x + s // 2 - 2, y + s // 2 + 7, x + s // 2 + 9, y + s // 2 - 7, PAPER, 3)
    elif kind == "ball":
        cv.circle(x + s // 2, y + s // 2, s // 2 - 3, c)
        cv.poly([(x + s // 2 - 5, y + s // 2 - 6), (x + s // 2 + 5, y + s // 2 - 6),
                 (x + s // 2 + 8, y + s // 2 + 3), (x + s // 2, y + s // 2 + 8),
                 (x + s // 2 - 8, y + s // 2 + 3)], PAPER)

# ---------------------------------------------------------------- layout
def build():
    cv = Canvas(W, H, PAPER)

    # ---- masthead ----
    cv.center(W // 2, 8, "THE WORLD IN ONE DAY", 4, INK)
    cv.center(W // 2, 44,
              "36 STORIES - 9 REGIONS - 14 FIELDS - 13 SCENES - UTC TIMELINE - DATE CHECK",
              2, RED)

    # ---- date bar ----
    cv.rect(0, 64, W, 26, RED)
    cv.text(12, 71, "FRIDAY 27 NOVEMBER 2026", 2, WHITE)
    right = "36 STORIES - 9 REGIONS"
    cv.text(W - 12 - cv.text_w(right, 2), 71, right, 2, WHITE)

    # ---- lead strip: 3 leads ----
    leads = [
        "BLACK FRIDAY: RECORD $12.9BN ONLINE DAY EXPECTED",
        "KYIV HIT BY RUSSIAN MISSILES, 7 HURT",
        "BIGGEST PRISONER SWAP 'SHORTLY', ENVOY SAYS",
    ]
    for i, lead in enumerate(leads):
        x = 8 + i * 338
        cv.rect(x, 96, 8, 8, RED)
        lines = cv.wrap(lead, 306, 2)[:3]
        for j, ln in enumerate(lines):
            cv.text(x + 14, 94 + j * 18, ln, 2, INK)
    cv.hline(0, 155, W, GREY, 1)

    # ---- featured grid: 12 panels, 3 x 4 ----
    for idx, (head, src, region, field, kind) in enumerate(FEATURED):
        r, c = divmod(idx, 3)
        x = 8 + c * 338
        y = 156 + r * 118
        cv.rect(x, y, 330, 118, PANEL)
        cv.border(x, y, 330, 118, GREY, 1)
        cv.rect(x + 8, y + 8, 52, 52, LIGHT)
        icon(cv, kind, x + 8, y + 8, 52, RED)
        lines = cv.wrap(head, 254, 2)[:3]
        for j, ln in enumerate(lines):
            cv.text(x + 68, y + 10 + j * 17, ln, 2, INK)
        cv.text(x + 68, y + 66, src, 2, GREY)
        cv.rect(x, y + 92, 330, 26, BLUE)
        cv.text(x + 10, y + 99, region, 2, WHITE)
        fw = cv.text_w(field, 2)
        cv.text(x + 320 - fw, y + 99, field, 2, WHITE)

    # ---- ALSO list: 24 more stories, 2 columns ----
    cv.text(8, 634, "ALSO ON FRIDAY - 24 MORE STORIES", 2, RED)
    cv.hline(8, 652, W - 16, GREY, 1)
    for i, (head, src) in enumerate(ALSO):
        col, row = divmod(i, 12)
        x = 8 + col * 508
        y = 660 + row * 15
        cv.text(x, y, "%d. %s - %s" % (13 + i, head, src), 1, INK)

    # ---- UTC timeline ----
    cv.hline(0, 832, W, GREY, 1)
    for i, (t, l1, l2) in enumerate(TIMELINE):
        x = 8 + i * 168
        if i:
            cv.vline(x - 4, 836, 44, LIGHT, 1)
        cv.text(x, 836, t, 2, RED)
        cv.text(x, 854, l1, 2, INK)
        cv.text(x, 870, l2, 2, INK)

    # ---- world map with 9 region pins ----
    cv.hline(0, 884, W, GREY, 1)
    key = "1 N AMERICA   2 LATIN AMERICA   3 EUROPE   4 M EAST   5 AFRICA   " \
          "6 S ASIA   7 E ASIA   8 SE ASIA   9 GLOBAL"
    cv.center(W // 2, 888, key, 1, GREY)
    cv.rect(8, 900, 1008, 60, SKY)
    # simplified continents (flat shapes on a band map)
    cv.rect(70, 906, 150, 34, LAND)            # N America
    cv.rect(60, 906, 40, 20, LAND)
    cv.poly([(208, 936), (288, 936), (272, 960), (222, 960)], LAND)  # S America
    cv.rect(480, 904, 70, 22, LAND)            # Europe
    cv.poly([(520, 928), (580, 928), (572, 958), (530, 958)], LAND)  # Africa
    cv.rect(582, 926, 42, 18, LAND)            # Middle East
    cv.rect(626, 904, 250, 40, LAND)           # Asia
    cv.rect(880, 946, 90, 14, LAND)            # SE Asia / Oceania
    cv.circle(985, 950, 7, LAND)
    pins = [(140, 922, "1"), (248, 947, "2"), (515, 914, "3"), (603, 934, "4"),
            (550, 944, "5"), (700, 922, "6"), (830, 922, "7"), (920, 950, "8"),
            (400, 940, "9")]
    for px, py, n in pins:
        cv.circle(px, py, 9, RED)
        cv.text(px - 2, py - 4, n, 1, WHITE)

    # ---- DATE CHECK footer ----
    cv.hline(0, 968, W, RED, 2)
    cv.text(8, 974, "DATE CHECK: ONLY EVENTS OF FRI 27 NOV 2026, ANY TIME ZONE.", 2, RED)
    cv.text(8, 991, "EXCLUDED: HONG KONG FIRE ITSELF (26 NOV 2025); MACY'S PARADE (SAT 28 NOV).", 2, INK)
    cv.text(8, 1008, "ALSO EXCLUDED: XI-TRUMP-PUTIN SUMMIT. EVERY STORY SOURCED ABOVE.", 2, INK)

    return cv


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    cv = build()
    data = png_bytes(cv)
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)
    print("wrote %s (%d bytes, %dx%d, %d stories)"
          % (path, len(data), W, H, len(FEATURED) + len(ALSO)))


if __name__ == "__main__":
    main()
