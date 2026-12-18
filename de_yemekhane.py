import array
import base64
import datetime
import json
import math
import os
import random
import socket
import pygame

W, H = 1280, 720
CX, CY = W // 2, H // 2

# Settings you can tweak
ROUND_TIME = 20
TARGET_COUNT = 3
TARGET_RADIUS = 36      # egg white / meteor rock
BULLSEYE_RADIUS = 14    # yolk / meteor core
AREA_X, AREA_Y = 1200, 440   # how far targets spread from the middle
BG_W, BG_H = W + 2 * AREA_X, H + 2 * AREA_Y

# Strafe movement (A / D or Left / Right)
STRAFE_MAX = 250
STRAFE_SPEED = 520
STRAFE_ACCEL = 3600
STRAFE_FRICTION = 4800
PARALLAX = 0.25

HOST = socket.gethostname()
NAME_MAX = 16
SCORES_FILE = "scores.json"
SCORES_KEPT = 10

HERE = os.path.dirname(os.path.abspath(__file__))

WEAPONS = [
    dict(
        name="Beagle",
        sheet="bananashooter.png",
        mag=12,
        delay=0.225,
        reload=2.20,
        auto=False,
        kick=8,
        spread=4
    ),
    dict(
        name="CN-48",
        sheet="cornrifle.png",
        mag=30,
        delay=0.0955,
        reload=2.45,
        auto=True,
        kick=24,
        spread=16
    ),
]

FRAME_SIZE = 620
MUZZLE = (148, 180)
WEAPON_X = 680
frames = {}  # sheet_name -> {"right": [4 surfaces], "left": [4 surfaces]}

GOLD = (245, 200, 0)
CROSS_COLORS = [("Green", (60, 255, 90)), ("Blue", (60, 140, 255)), ("Red", (255, 60, 60)),
                ("Purple", (180, 90, 255)), ("Cyan", (0, 230, 230))]
CROSS_SIZES = [("Small", 4, 6), ("Medium", 6, 9), ("Large", 9, 14)]   # name, gap, arm length

LEFT_X, RIGHT_X = CX - 280, CX + 280      # text columns inside the menu panel
NAME_BOX = pygame.Rect(RIGHT_X - 240, 174, 240, 34)
HAND_RECT_L = pygame.Rect(RIGHT_X - 184, 540, 88, 28)
HAND_RECT_R = pygame.Rect(RIGHT_X - 88, 540, 88, 28)
SLIDER = pygame.Rect(RIGHT_X - 300, 588, 300, 10)
SENS_MIN, SENS_MAX = 0.2, 3.0
CONTROLS = [("Left mouse", "Shoot"), ("A / D", "Move left / right"),
            ("R", "Reload"), ("Q", "Last Weapon"), ("Hold Tab", "Scoreboard"),
            ("Esc", "Menu / resume"), ("F5", "Quick restart"), ("F11", "Fullscreen")]
THUMB_W, THUMB_H = 310, 174

SAMPLE_RATE = 22050
SOUNDS = {}
SOUND_MUTED = False
MENU_BG = None


def _synth_sfx(kind, dur, vol=0.25):
    if not pygame.mixer.get_init():
        return None

    n = max(1, int(SAMPLE_RATE * dur))
    buf = array.array("h")

    phase = 0.0
    mod_phase = 0.0
    amp = int(32767 * max(0.0, min(1.0, vol)))

    for i in range(n):
        t = i / max(1, n - 1)

        # Sharp attack and smooth decay
        attack = min(1.0, t * 100.0)
        env = attack * ((1.0 - t) ** 1.6)

        val = 0.0

        if kind == "laser":
            # Classic arcade SPACE BLASTER: PEW!
            freq = 1900.0 * ((130.0 / 1900.0) ** (t ** 0.65))
            phase += 2.0 * math.pi * freq / SAMPLE_RATE

            fundamental = math.sin(phase)
            harmonic = math.sin(phase * 2.0)
            sub = math.sin(phase * 0.5)

            # Brief noisy electrical attack
            noise = (
                math.sin(i * 127.1)
                * math.sin(i * 311.7)
            )

            transient = math.exp(-t * 55.0)

            val = (
                0.55 * fundamental
                + 0.20 * harmonic
                + 0.15 * sub
                + 0.10 * noise * transient
            )

            env *= 1.0 - 0.15 * t

        elif kind == "electron":
            # Heavy plasma cannon: PZHEWWW!
            mod_phase += 2.0 * math.pi * 38.0 / SAMPLE_RATE

            freq = (
                950.0 * ((85.0 / 950.0) ** t)
                + 180.0 * math.sin(mod_phase)
            )

            phase += 2.0 * math.pi * max(60.0, freq) / SAMPLE_RATE

            noise = math.sin(i * 91.7) * math.sin(i * 173.3)

            val = (
                0.48 * math.sin(phase)
                + 0.24 * math.sin(phase * 1.8)
                + 0.13 * math.sin(phase * 2.7)
                + 0.15 * noise * (1.0 - t)
            )

        elif kind == "hit":
            # Metallic energy impact: KZAP!
            freq = 320.0 * (0.25 ** t)
            phase += 2.0 * math.pi * freq / SAMPLE_RATE

            noise = math.sin(i * 137.3) * math.sin(i * 217.9)

            val = (
                0.45 * math.sin(phase)
                + 0.30 * math.sin(phase * 2.4)
                + 0.25 * noise
            )

            env = math.exp(-t * 7.0)

        elif kind == "yolk":
            # Alien energy burst: rising, unstable zap
            freq = 500.0 + 1700.0 * t
            mod_phase += 2.0 * math.pi * 22.0 / SAMPLE_RATE

            freq += 180.0 * math.sin(mod_phase)
            phase += 2.0 * math.pi * freq / SAMPLE_RATE

            val = (
                0.55 * math.sin(phase)
                + 0.25 * math.sin(phase * 2.0)
                + 0.20 * math.sin(phase * 3.1)
            )

        elif kind == "empty":
            # Futuristic mechanical dry-fire click
            freq = 180.0 - 65.0 * t
            phase += 2.0 * math.pi * freq / SAMPLE_RATE

            noise = math.sin(i * 153.7) * math.sin(i * 93.1)

            val = (
                0.65 * math.sin(phase)
                + 0.35 * noise
            )

            env = math.exp(-t * 8.0)

        elif kind == "restart":
            # Rising sci-fi power-up sequence
            freq = 180.0 + 1050.0 * (t ** 1.5)
            mod_phase += 2.0 * math.pi * 8.0 / SAMPLE_RATE

            freq += 90.0 * math.sin(mod_phase)
            phase += 2.0 * math.pi * freq / SAMPLE_RATE

            val = (
                0.55 * math.sin(phase)
                + 0.25 * math.sin(phase * 2.0)
                + 0.20 * math.sin(phase * 3.0)
            )

            env = attack * ((1.0 - t) ** 0.8)

        else:
            phase += 2.0 * math.pi * 440.0 / SAMPLE_RATE
            val = math.sin(phase)

        # Gentle saturation for a more aggressive arcade sound
        val = math.tanh(val * 1.5) / math.tanh(1.5)

        sample = int(val * amp * env)
        buf.append(max(-32767, min(32767, sample)))

    return pygame.mixer.Sound(buffer=buf.tobytes())


def init_sounds():
    try:
        # pygame.init() already started the mixer with default settings
        # (44100 Hz stereo), so restart it in the format the sounds are made in.
        pygame.mixer.quit()
        pygame.mixer.init(
            frequency=SAMPLE_RATE,
            size=-16,
            channels=1,
            buffer=512
        )
    except pygame.error:
        return {}

    return {
        "shot": _synth_sfx("laser", 0.19, 0.34),
        "beam": _synth_sfx("electron", 0.28, 0.30),
        "hit": _synth_sfx("hit", 0.11, 0.32),
        "yolk": _synth_sfx("yolk", 0.17, 0.30),
        "empty": _synth_sfx("empty", 0.07, 0.18),
        "restart": _synth_sfx("restart", 0.35, 0.24),
    }


def play_sound(name):
    if SOUND_MUTED:
        return

    snd = SOUNDS.get(name)
    if snd:
        snd.play()


class Game:
    def __init__(self):
        self.sens = 1.0
        self.weapon = 0
        self.map = 0
        self.name = HOST              # these settings are not reset, they survive restarts
        self.cross_color = 0
        self.cross_size = 1
        self.left_hand = False
        self.reset()
        self.last_weapon = 0

    def reset(self):
        self.view_x = self.view_y = 0.0
        self.strafe = 0.0
        self.vel = 0.0
        self.w = WEAPONS[self.weapon]
        self.ammo = self.w['mag']
        self.stored = [w['mag'] for w in WEAPONS]
        self.yolks = 0
        self.burst = 0
        self.reload_left = 0.0
        self.cooldown = 0.0
        self.recoil = 0.0
        self.flash = 0.0
        self.time_left = ROUND_TIME
        self.shots = self.hits = self.score = 0
        self.saved = False
        self.hit_times = []
        self.targets = []
        for _ in range(TARGET_COUNT):
            self.spawn()

    def switch(self, index):
        if index == self.weapon or self.time_left <= 0:
            return

        self.last_weapon = self.weapon
        self.stored[self.weapon] = self.ammo
        self.weapon, self.w = index, WEAPONS[index]
        self.ammo = self.stored[index]
        self.reload_left = self.recoil = self.flash = 0.0
        self.burst = 0
        self.cooldown = 0.25

    def spawn(self):
        for _ in range(100):
            x = random.uniform(-AREA_X, AREA_X)
            y = random.uniform(-AREA_Y, AREA_Y)
            if all(math.hypot(x - t[0], y - t[1]) > TARGET_RADIUS * 3 for t in self.targets):
                break
        self.targets.append([x, y, 0.0, random.choice([2, 3])])  # x, y, age, health

    def look(self, dx, dy):
        self.view_x = max(-AREA_X, min(AREA_X, self.view_x + dx * self.sens))
        self.view_y = max(-AREA_Y, min(AREA_Y, self.view_y + dy * self.sens))

    def move(self, direction, dt):
        target = direction * STRAFE_SPEED
        if direction == 0:
            rate = STRAFE_FRICTION
        elif direction * self.vel < 0:
            rate = STRAFE_ACCEL * 1.6
        else:
            rate = STRAFE_ACCEL
        step = rate * dt
        if self.vel < target:
            self.vel = min(target, self.vel + step)
        elif self.vel > target:
            self.vel = max(target, self.vel - step)
        self.strafe += self.vel * dt
        if abs(self.strafe) >= STRAFE_MAX:
            self.strafe = math.copysign(STRAFE_MAX, self.strafe)
            self.vel = 0.0

    def reload(self):
        if self.reload_left <= 0 and self.ammo < self.w['mag']:
            self.reload_left = self.w['reload']

    def shoot(self):
        if self.time_left <= 0 or self.cooldown > 0 or self.reload_left > 0:
            return

        if self.ammo == 0:
            play_sound("empty")
            self.reload()
            return

        self.ammo -= 1
        self.shots += 1
        self.burst = self.burst + 1 if self.cooldown > -0.15 else 0
        self.cooldown = self.w['delay']
        self.recoil = 1.0
        self.flash = 0.09
        play_sound("beam" if self.w['name'] == "CN-48" else "shot")

        spread = self.w['spread'] * min(self.burst, 6)
        aim_x = self.view_x + self.strafe + random.uniform(-spread, spread)
        aim_y = self.view_y + random.uniform(-spread, spread)

        for t in self.targets:
            dist = math.hypot(t[0] - aim_x, t[1] - aim_y)

            if dist <= TARGET_RADIUS:
                self.hits += 1

                if dist <= BULLSEYE_RADIUS:
                    t[3] = 0
                    self.yolks += 1
                    play_sound("yolk")
                else:
                    t[3] -= 1
                    play_sound("hit")

                if t[3] <= 0:
                    self.score += 1
                    self.hit_times.append(t[2])
                    self.targets.remove(t)
                    self.spawn()

                break

        if self.w['kick']:
            self.look(
                random.uniform(-4, 4) / self.sens,
                -self.w['kick'] / self.sens
            )

    def update(self, dt, direction=0):
        if self.time_left <= 0:
            self.move(0, dt)
            return
        self.move(direction, dt)
        self.time_left -= dt
        self.cooldown -= dt
        self.flash -= dt
        self.recoil = max(0.0, self.recoil - dt * 7)
        for t in self.targets:
            t[2] += dt
        if self.reload_left > 0:
            self.reload_left -= dt
            if self.reload_left <= 0:
                self.ammo = self.w['mag']


# ---------------------------------------------------------------- maps
def paint_canteen():
    """Use canteen.jpg if it is in the game folder, otherwise draw a canteen."""
    path = os.path.join(HERE, "canteen.jpg")
    if os.path.exists(path):
        return pygame.transform.smoothscale(pygame.image.load(path).convert(), (BG_W, BG_H))
    bg = pygame.Surface((BG_W, BG_H)).convert()
    bg.fill((222, 196, 150))                                        # wall
    for x in range(100, BG_W, 420):                                 # windows
        pygame.draw.rect(bg, (170, 215, 240), (x, 150, 260, 250))
        pygame.draw.rect(bg, (250, 250, 245), (x, 150, 260, 250), 14)
        pygame.draw.line(bg, (250, 250, 245), (x + 130, 150), (x + 130, 400), 10)
    for x in range(350, BG_W, 700):                                 # menu boards
        pygame.draw.rect(bg, (45, 70, 55), (x, 440, 300, 140))
        for y in range(470, 560, 30):
            pygame.draw.line(bg, (230, 230, 220), (x + 30, y), (x + 250, y), 7)
    pygame.draw.rect(bg, (150, 90, 60), (0, 650, BG_W, 140))        # counter
    pygame.draw.rect(bg, (200, 205, 210), (0, 630, BG_W, 30))
    for x in range(60, BG_W, 190):                                  # food trays
        color = random.choice([(200, 70, 50), (90, 150, 70), (235, 180, 60)])
        pygame.draw.ellipse(bg, color, (x, 600, 130, 45))
    pygame.draw.rect(bg, (120, 120, 115), (0, 790, BG_W, BG_H - 790))  # floor
    for x in range(0, BG_W, 450):                                   # tables
        pygame.draw.rect(bg, (185, 130, 80), (x + 40, 880, 320, 45))
        pygame.draw.rect(bg, (90, 60, 40), (x + 180, 925, 40, 180))
    return bg


def paint_space():
    """Deep space: dark gradient, colored haze, stars, a ringed planet and a moon."""
    rng = random.Random(7)               # fixed seed so the sky is always the same
    bg = pygame.Surface((BG_W, BG_H)).convert()
    for y in range(BG_H):
        t = y / BG_H
        pygame.draw.line(bg, (int(6 + 16 * t), int(6 + 8 * t), int(22 + 36 * t)),
                         (0, y), (BG_W, y))
    haze = pygame.Surface((BG_W, BG_H), pygame.SRCALPHA)
    for color in ((120, 60, 200), (40, 100, 220), (220, 70, 150)):
        for _ in range(6):
            pygame.draw.circle(haze, (*color, 14),
                               (rng.randint(0, BG_W), rng.randint(0, BG_H)), rng.randint(150, 320))
    bg.blit(haze, (0, 0))
    for _ in range(900):                                            # stars
        shade = rng.randint(120, 255)
        size = 1 if rng.random() < 0.85 else 2
        pygame.draw.circle(bg, (shade, shade, shade), (rng.randint(0, BG_W), rng.randint(0, BG_H)), size)
    px, py = int(BG_W * 0.68), 330                                  # planet
    pygame.draw.circle(bg, (190, 110, 70), (px, py), 170)
    pygame.draw.circle(bg, (215, 140, 90), (px - 30, py - 30), 120)
    pygame.draw.circle(bg, (240, 170, 120), (px - 60, py - 60), 60)
    pygame.draw.ellipse(bg, (220, 200, 170), (px - 260, py - 40, 520, 80), 6)   # ring
    pygame.draw.circle(bg, (150, 150, 160), (int(BG_W * 0.28), 780), 70)        # moon
    pygame.draw.circle(bg, (120, 120, 130), (int(BG_W * 0.28) + 20, 765), 18)
    return bg


def paint_menu_bg():
    """Generic menu backdrop: dark gradient with a faint grid. Not tied to any map."""
    bg = pygame.Surface((W, H)).convert()
    for y in range(H):
        t = y / H
        pygame.draw.line(bg, (int(16 + 14 * t), int(20 + 16 * t), int(32 + 30 * t)),
                         (0, y), (W, y))
    grid = pygame.Surface((W, H), pygame.SRCALPHA)
    for x in range(0, W, 64):
        pygame.draw.line(grid, (255, 255, 255, 12), (x, 0), (x, H))
    for y in range(0, H, 64):
        pygame.draw.line(grid, (255, 255, 255, 12), (0, y), (W, y))
    bg.blit(grid, (0, 0))
    return bg


def blur_surface(surf, amount, dim):
    small = pygame.transform.smoothscale(surf, (BG_W // amount, BG_H // amount))
    out = pygame.transform.smoothscale(small, (BG_W, BG_H))
    if dim < 255:
        out.fill((dim, dim, dim), special_flags=pygame.BLEND_MULT)   # dim so targets stand out
    return out


def draw_egg(screen, x, y, age=0.0):
    r = TARGET_RADIUS
    for color, extra in (((190, 175, 150), 3), ((255, 253, 245), 0)):
        pygame.draw.circle(screen, color, (x, y), r - 3 + extra)
        for dx, dy in ((-18, -12), (17, -14), (19, 13), (-13, 18)):
            pygame.draw.circle(screen, color, (x + dx, y + dy), r // 2 + extra)
    pygame.draw.circle(screen, (255, 176, 0), (x, y), BULLSEYE_RADIUS)
    pygame.draw.circle(screen, (255, 232, 140), (x - 5, y - 5), 4)


ROCK = [34, 29, 35, 31, 36, 28, 34, 30, 35, 29]       # rock radius at each corner
CRATERS = [(-12, 8, 7), (10, -14, 5), (14, 12, 6)]    # dx, dy, size


def draw_meteor(screen, x, y, age=0.0):
    spin = age * 0.8                                   # slowly tumbles
    pts = []
    for i, r in enumerate(ROCK):
        a = spin + i * 2 * math.pi / len(ROCK)
        pts.append((x + math.cos(a) * r, y + math.sin(a) * r))
    pygame.draw.polygon(screen, (125, 110, 100), pts)
    pygame.draw.polygon(screen, (70, 60, 55), pts, 3)
    cs, sn = math.cos(spin), math.sin(spin)
    for dx, dy, size in CRATERS:
        pygame.draw.circle(screen, (92, 82, 76),
                           (int(x + dx * cs - dy * sn), int(y + dx * sn + dy * cs)), size)
    pygame.draw.circle(screen, (255, 110, 20), (x, y), BULLSEYE_RADIUS)        # hot core
    pygame.draw.circle(screen, (255, 215, 130), (x - 5, y - 5), 4)


MAPS = [
    dict(name="de_yemekhane", sub=" ", paint=paint_canteen,
         target=draw_egg, blur=10, dim=190),
    dict(name="de_uzay", sub=" ", paint=paint_space,
         target=draw_meteor, blur=4, dim=255),
]


def prepare_map(m):
    """Build the blurred background and the small preview picture for a map."""
    sharp = m['paint']()
    view = sharp.subsurface((AREA_X + 320, AREA_Y + 180, 640, 360)).copy()
    for x, y in ((190, 150), (440, 240), (330, 80)):
        m['target'](view, x, y, 0.0)
    m['thumb'] = pygame.transform.smoothscale(view, (THUMB_W, THUMB_H))
    m['bg'] = blur_surface(sharp, m['blur'], m['dim'])


def draw_world(screen, g, m):
    bx = -AREA_X - g.view_x - g.strafe * PARALLAX
    bx = max(-2 * AREA_X, min(0, bx))
    screen.blit(m['bg'], (bx, -AREA_Y - g.view_y))
    for x, y, age, health in g.targets:
        m['target'](screen, int(CX - g.view_x - g.strafe + x), int(CY - g.view_y + y), age)


# ---------------------------------------------------------------- weapon
def load_frames(name):
    try:
        sheet = pygame.image.load(os.path.join(HERE, name)).convert_alpha()
    except (pygame.error, OSError):
        # placeholder gun so the game still runs without the art
        sheet = pygame.Surface((512 * 4, 512), pygame.SRCALPHA)
        for i in range(4):
            pygame.draw.rect(sheet, (90, 90, 100, 255),
                             (i * 512 + 120, 250, 330, 120), border_radius=16)

    if sheet.get_at((0, 0)).a == 255:
        sheet = sheet.convert()
        sheet.set_colorkey(sheet.get_at((0, 0)))

    frame_w = sheet.get_width() // 4
    frame_h = sheet.get_height()

    # Preserve aspect ratio by scaling width to FRAME_SIZE and adjusting height proportionally
    scale = FRAME_SIZE / frame_w
    new_w = FRAME_SIZE
    new_h = int(frame_h * scale)

    right_list, left_list = [], []
    for i in range(4):
        part = sheet.subsurface((i * frame_w, 0, frame_w, frame_h))
        right_img = pygame.transform.smoothscale(part, (new_w, new_h))
        left_img = pygame.transform.flip(right_img, True, False)
        right_list.append(right_img)
        left_list.append(left_img)

    frames[name] = {"right": right_list, "left": left_list}


def draw_weapon(screen, g):
    frame, dip = 0, 0.0
    if g.reload_left > 0:
        progress = 1 - g.reload_left / g.w['reload']
        frame = 2 if progress < 0.5 else 3
        dip = math.sin(math.pi * progress) * 60
    elif g.flash > 0:
        frame = 1

    side = "left" if g.left_hand else "right"
    img = frames[g.w['sheet']][side][frame]
    w_img, h_img = img.get_width(), img.get_height()

    sway = -g.vel * 0.03
    if g.left_hand:
        x = (W - WEAPON_X - w_img) - g.recoil * 18 - sway
    else:
        x = WEAPON_X + g.recoil * 18 + sway

    y = H - h_img + 28 + g.recoil * 28 + dip + abs(g.vel) * 0.01
    screen.blit(img, (x, y))

    if frame == 1:
        mx = MUZZLE[0] * w_img / 512
        if g.left_hand:
            mx = w_img - mx
        my = MUZZLE[1] * h_img / 512
        pygame.draw.line(screen, (255, 230, 60), (x + mx, y + my), (CX, CY), 3)


# ---------------------------------------------------------------- text helpers
def write(screen, text, pos, font, color=(240, 240, 240)):
    img = font.render(text, True, color)
    screen.blit(img, img.get_rect(center=pos))


def write_right(screen, text, pos, font, color=(240, 240, 240)):
    img = font.render(text, True, color)
    screen.blit(img, img.get_rect(midright=pos))


def write_left(screen, text, pos, font, color=(240, 240, 240)):
    img = font.render(text, True, color)
    screen.blit(img, img.get_rect(midleft=pos))


def draw_clock(screen, x, y, r=11):
    white = (255, 255, 255)
    pygame.draw.circle(screen, white, (x, y), r, 2)
    pygame.draw.line(screen, white, (x, y), (x, y - r + 4), 2)
    pygame.draw.line(screen, white, (x, y), (x + r - 5, y), 2)


def draw_star(screen, x, y, r=12):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((x + math.cos(a) * rad, y + math.sin(a) * rad))
    pygame.draw.polygon(screen, GOLD, pts)


def draw_info_box(screen, g, font):
    """One transparent box at the bottom center: time on left, score next to star with room on right."""
    t_img = font.render(f"{max(0, g.time_left):.0f}", True, (255, 255, 255))
    s_img = font.render(str(g.score), True, (255, 255, 255))
    t_w = max(t_img.get_width(), font.size("00")[0])      # fixed slots so the box doesn't jitter
    s_w = max(s_img.get_width(), font.size("000")[0])    # reserves 3-digit width on the right
    icon_w, gap_in, gap_out, pad = 24, 6, 16, 12
    total = icon_w + gap_in + t_w + gap_out + icon_w + gap_in + s_w
    box = pygame.Rect(0, 0, total + 2 * pad, 46)
    box.center = (CX, H - 34)
    panel = pygame.Surface(box.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (0, 0, 0, 90), panel.get_rect(), border_radius=10)
    screen.blit(panel, box)

    # Left group: clock + time
    x, cy = box.x + pad, box.centery
    draw_clock(screen, x + 12, cy)
    screen.blit(t_img, t_img.get_rect(midleft=(x + icon_w + gap_in, cy)))

    # Right group: star + score right next to it, leaving spare room on the right for 3 digits
    rx = x + icon_w + gap_in + t_w + gap_out
    draw_star(screen, rx + 12, cy)
    screen.blit(s_img, s_img.get_rect(midleft=(rx + icon_w + gap_in, cy)))


RADAR_R = 90            # radar radius in pixels
RADAR_MARGIN = 24       # distance from the screen corner
RADAR_SCALE = 0.1       # pixels per world unit (radar range = RADAR_R / RADAR_SCALE)
RADAR_ALPHA = 120       # radar transparency: 0 = invisible, 255 = solid


def draw_radar(screen, g):
    """Top-left green radar centered on where you are aiming.
    Targets beyond the radar range stick to the edge as smaller squares."""
    r = RADAR_R
    panel = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    pygame.draw.circle(panel, (20, 120, 25, RADAR_ALPHA), (r, r), r)           # green disc

    line = (8, 60, 10, RADAR_ALPHA + 60)                                       # crosshair lines
    pygame.draw.line(panel, line, (0, r), (r * 2, r), 2)
    pygame.draw.line(panel, line, (r, 0), (r, r * 2), 2)

    aim_x = g.view_x + g.strafe
    limit = r - 7
    for t in g.targets:
        dx = (t[0] - aim_x) * RADAR_SCALE
        dy = (t[1] - g.view_y) * RADAR_SCALE
        dist = math.hypot(dx, dy)
        far = dist > limit
        if far:
            dx, dy = dx * limit / dist, dy * limit / dist
        s = 6 if far else 9                                                    # square size
        pygame.draw.rect(panel, (255, 0, 0, 170 if far else 255),
                         (int(r + dx) - s // 2, int(r + dy) - s // 2, s, s))

    pygame.draw.circle(panel, (8, 60, 10, RADAR_ALPHA + 60), (r, r), r, 2)     # border
    screen.blit(panel, (RADAR_MARGIN, RADAR_MARGIN))


def draw_hud(screen, g, font, big, bold):
    _, base, length = CROSS_SIZES[g.cross_size]
    color = CROSS_COLORS[g.cross_color][1]
    gap = base + int(g.recoil * 8)
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        pygame.draw.line(screen, color,
                         (CX + sx * gap, CY + sy * gap),
                         (CX + sx * (gap + length), CY + sy * (gap + length)), 2)
    draw_info_box(screen, g, font)
    # if g.time_left > 0:
    #     draw_radar(screen, g)
    ammo = "Reloading..." if g.reload_left > 0 else f"{g.ammo}/{g.w['mag']}"
    write_right(screen, g.w['name'], (W - 24, H - 72), bold, GOLD)
    write_right(screen, ammo, (W - 24, H - 36), bold)

    name_img = bold.render(g.name, True, (240, 240, 240))
    name_rect = name_img.get_rect(midleft=(24, H - 36))
    screen.blit(name_img, name_rect)
    pygame.draw.rect(
        screen,
        GOLD,
        (name_rect.left, name_rect.bottom + 2, name_rect.width, 3),
        border_radius=2,
    )

    # if g.time_left <= 0:
    #     message = f"ROUND OVER - Score {g.score} - Enter to play again"
    #     text_img = big.render(message, True, (240, 240, 240))

    #     padding = 40
    #     panel_w = text_img.get_width() + padding * 2
    #     panel_h = 70

    #     panel = pygame.Rect(0, 0, panel_w, panel_h)
    #     panel.center = (CX, CY - 80)

    #     pygame.draw.rect(screen, (30, 30, 35), panel, border_radius=10)
    #     screen.blit(text_img, text_img.get_rect(center=panel.center))


# ---------------------------------------------------------------- scores
def load_scores():
    try:
        with open(os.path.join(HERE, SCORES_FILE), encoding="utf-8") as f:
            raw = base64.b64decode(f.read().strip().encode("ascii")).decode("utf-8")
            out = []
            for x in json.loads(raw):
                if isinstance(x, dict):
                    out.append({
                        "name": str(x.get("name", "?")),
                        "date": str(x.get("date", "-")),
                        "score": int(x["score"]),
                    })
                else:
                    out.append({"name": "?", "date": "-", "score": int(x)})
            return sorted(out, key=lambda s: s["score"], reverse=True)[:SCORES_KEPT]
    except (OSError, ValueError, TypeError, KeyError):
        return []


def save_score(score, name):
    if score <= 0:
        return
    try:
        scores = load_scores() + [{
            "name": name,
            "date": datetime.date.today().strftime("%d %B %Y"),
            "score": score,
        }]
        scores = sorted(scores, key=lambda s: s["score"], reverse=True)[:SCORES_KEPT]
        encoded = base64.b64encode(json.dumps(scores).encode("utf-8")).decode("ascii")
        with open(os.path.join(HERE, SCORES_FILE), "w", encoding="utf-8") as f:
            f.write(encoded)
    except OSError as error:
        print("Could not save score:", error)


def draw_score_table(screen, y, font, limit, row_h):
    """Header + rows: rank and name (left), date (middle), score (right)."""
    half = 280
    write_left(screen, "Name", (CX - half, y), font, GOLD)
    write(screen, "Date", (CX + 60, y), font, GOLD)
    write_right(screen, "Score", (CX + half, y), font, GOLD)
    scores = load_scores()[:limit]
    for i, s in enumerate(scores):
        ry = y + 36 + i * row_h
        write_left(screen, f"{i + 1}.  {s['name']}", (CX - half, ry), font)
        write(screen, s['date'], (CX + 60, ry), font)
        write_right(screen, str(s['score']), (CX + half, ry), font)
    if not scores:
        write(screen, "No scores yet", (CX, y + 60), font)


def draw_scoreboard(screen, g, font, big):
    shade = pygame.Surface((760, 600), pygame.SRCALPHA)
    shade.fill((20, 24, 32, 225))
    screen.blit(shade, (CX - 380, 80))
    write(screen, "SCOREBOARD", (CX, 115), big, GOLD)
    acc = 100 * g.hits / g.shots if g.shots else 0
    avg = 1000 * sum(g.hit_times) / len(g.hit_times) if g.hit_times else 0
    rows = [("Score", g.score), ("Shots", g.shots), ("Hits", g.hits),
            ("Misses", g.shots - g.hits), ("Yolk hits", g.yolks),
            ("Accuracy", f"{acc:.0f}%"), ("Avg target life", f"{avg:.0f} ms")]
    for i, (label, value) in enumerate(rows):
        write(screen, label, (CX - 110, 155 + i * 34), font)
        write(screen, str(value), (CX + 110, 155 + i * 34), font)
    write(screen, "TOP 5 SCORES", (CX, 420), big, GOLD)
    draw_score_table(screen, 460, font, 5, 30)


# ---------------------------------------------------------------- menus
def button_rect(i):
    return pygame.Rect(CX - 130, 220 + i * 65, 260, 52)


def menu_items(paused):
    start = ["Resume game", "New game"] if paused else ["Start game"]
    return start + ["Top scores", "Controls", "Exit"]


def card_rect(i):
    return pygame.Rect(CX - 370 + i * 390, 220, 350, 290)


def swatch_pos(i):
    return (RIGHT_X - 16 - (len(CROSS_COLORS) - 1 - i) * 42, 238)


def size_rect(i):
    return pygame.Rect(RIGHT_X - 260 + i * 92, 268, 84, 30)


def draw_map_picker(screen, font, big, map_sel):
    pygame.draw.rect(screen, (38, 44, 56), (CX - 400, 130, 800, 460), border_radius=20)
    write(screen, "CHOOSE MAP", (CX, 175), big, GOLD)
    for i, m in enumerate(MAPS):
        card = card_rect(i)
        pygame.draw.rect(screen, (60, 68, 86), card, border_radius=14)
        pygame.draw.rect(screen, GOLD if i == map_sel else (80, 90, 110), card, 4, border_radius=14)
        screen.blit(m['thumb'], (card.x + 20, card.y + 20))
        write(screen, m['name'], (card.centerx, card.y + 232), big, GOLD if i == map_sel else (240, 240, 240))
        write(screen, m['sub'], (card.centerx, card.y + 266), font, (190, 195, 205))
    write(screen, "Click a map to start  -  Esc or right-click to go back", (CX, 555), font)


def draw_menu(screen, state, items, selected, font, big, g, typing, map_sel):
    screen.blit(MENU_BG, (0, 0))
    if state == "maps":
        draw_map_picker(screen, font, big, map_sel)
        return
    pygame.draw.rect(screen, (38, 44, 56), (CX - 320, 100, 640, 580), border_radius=20)
    if state == "menu":
        write(screen, "OG TRAINING SCHOOL", (CX, 160), big, GOLD)
        for i, label in enumerate(items):
            pygame.draw.rect(screen, GOLD if i == selected else (80, 90, 110),
                             button_rect(i), border_radius=12)
            write(screen, label, button_rect(i).center, big,
                  (20, 20, 20) if i == selected else (240, 240, 240))
        return
    if state == "scores":
        write(screen, "TOP SCORES", (CX, 145), big, GOLD)
        draw_score_table(screen, 195, font, SCORES_KEPT, 34)
    else:
        write(screen, "CONTROLS", (CX, 142), big, GOLD)
        # nickname
        write_left(screen, "Nickname", (LEFT_X, NAME_BOX.centery), font, GOLD)
        pygame.draw.rect(screen, (20, 24, 32), NAME_BOX, border_radius=8)
        pygame.draw.rect(screen, GOLD if typing else (80, 90, 110), NAME_BOX, 2, border_radius=8)
        cursor = "|" if typing and (pygame.time.get_ticks() // 500) % 2 == 0 else ""
        write_left(screen, g.name + cursor, (NAME_BOX.x + 10, NAME_BOX.centery), font)
        # crosshair color
        write_left(screen, "Crosshair color", (LEFT_X, 238), font, GOLD)
        for i, (_, color) in enumerate(CROSS_COLORS):
            pos = swatch_pos(i)
            pygame.draw.circle(screen, color, pos, 14)
            if i == g.cross_color:
                pygame.draw.circle(screen, (255, 255, 255), pos, 19, 3)
        # crosshair size
        write_left(screen, "Crosshair size", (LEFT_X, 283), font, GOLD)
        for i, (label, _, _) in enumerate(CROSS_SIZES):
            r = size_rect(i)
            chosen = i == g.cross_size
            pygame.draw.rect(screen, GOLD if chosen else (80, 90, 110), r, border_radius=8)
            write(screen, label, r.center, font, (20, 20, 20) if chosen else (240, 240, 240))
        # keys: left, action: right
        for i, (keys, action) in enumerate(CONTROLS):
            write_left(screen, keys, (LEFT_X, 322 + i * 27), font, GOLD)
            write_right(screen, action, (RIGHT_X, 322 + i * 27), font)
        # handedness (Left on left, Right on right)
        write_left(screen, "Viewmodel hand", (LEFT_X, HAND_RECT_L.centery), font, GOLD)
        for label, rect, active in (
            ("Left", HAND_RECT_L, g.left_hand),
            ("Right", HAND_RECT_R, not g.left_hand),
        ):
            pygame.draw.rect(screen, GOLD if active else (80, 90, 110), rect, border_radius=8)
            write(screen, label, rect.center, font, (20, 20, 20) if active else (240, 240, 240))
        # sensitivity: label left, slider right
        write_left(screen, f"Sensitivity  {g.sens:.1f}", (LEFT_X, SLIDER.centery), font, GOLD)
        pygame.draw.rect(screen, (80, 90, 110), SLIDER, border_radius=5)
        knob = SLIDER.x + (g.sens - SENS_MIN) / (SENS_MAX - SENS_MIN) * SLIDER.w
        pygame.draw.circle(screen, GOLD, (int(knob), SLIDER.centery), 14)
    write(screen, "Press Esc or right-click to go back", (CX, 645), font)


def set_playing(playing):
    pygame.mouse.set_visible(not playing)
    pygame.event.set_grab(playing)


def main():
    global SOUNDS, MENU_BG
    pygame.init()
    SOUNDS = init_sounds()
    screen = pygame.display.set_mode((W, H), pygame.SCALED)
    MENU_BG = paint_menu_bg()      # after set_mode, since it uses convert()
    pygame.display.set_caption("OG TRAINING SCHOOL")
    for w in WEAPONS:
        load_frames(w['sheet'])
    for m in MAPS:
        prepare_map(m)
    font = pygame.font.Font(None, 30)
    big = pygame.font.Font(None, 52)
    bold = pygame.font.Font(None, 36)
    bold.set_bold(True)
    clock = pygame.time.Clock()
    g = Game()
    state, selected, map_sel, running = "menu", 0, 0, True
    paused = dragging = typing = repeat_on = False
    set_playing(False)
    wait_release = False    # ignore the mouse button that was clicked to enter the game

    def start_round(map_index):
        g.map = map_index
        g.name = g.name.strip() or HOST
        g.reset()

    while running:
        dt = clock.tick(144) / 1000
        for e in pygame.event.get():
            key = e.key if e.type == pygame.KEYDOWN else None
            click = e.type == pygame.MOUSEBUTTONDOWN and e.button == 1
            back = key == pygame.K_ESCAPE or (
                e.type == pygame.MOUSEBUTTONDOWN and e.button == 3)
            if e.type == pygame.QUIT:
                running = False
            elif key == pygame.K_F11:
                pygame.display.toggle_fullscreen()
                set_playing(state == "play")
            elif state == "menu":
                items = menu_items(paused)
                choice = None
                if e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                    for i in range(len(items)):
                        if button_rect(i).collidepoint(e.pos):
                            selected = i
                            if click:
                                choice = items[i]
                elif key in (pygame.K_UP, pygame.K_DOWN):
                    selected = (selected + (1 if key == pygame.K_DOWN else -1)) % len(items)
                elif key == pygame.K_RETURN:
                    choice = items[selected]
                elif key == pygame.K_ESCAPE and paused:
                    choice = "Resume game"
                if choice == "Resume game":
                    g.name = g.name.strip() or HOST
                    state, paused = "play", False
                    wait_release = True
                    set_playing(True)
                elif choice in ("Start game", "New game"):
                    state, map_sel = "maps", g.map
                elif choice == "Top scores":
                    state = "scores"
                elif choice == "Controls":
                    state = "controls"
                elif choice == "Exit":
                    running = False
            elif state == "maps":
                pick = None
                if back:
                    state = "menu"
                elif e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                    for i in range(len(MAPS)):
                        if card_rect(i).collidepoint(e.pos):
                            map_sel = i
                            if click:
                                pick = i
                elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
                    map_sel = (map_sel + 1) % len(MAPS)
                elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    pick = map_sel
                if pick is not None:
                    start_round(pick)
                    state, paused = "play", False
                    wait_release = True
                    set_playing(True)
            elif state in ("scores", "controls"):
                if back:
                    state, dragging, typing = "menu", False, False
                    g.name = g.name.strip() or HOST
                elif state == "controls":
                    if click:
                        typing = NAME_BOX.collidepoint(e.pos)
                        for i in range(len(CROSS_COLORS)):
                            sx, sy = swatch_pos(i)
                            if math.hypot(e.pos[0] - sx, e.pos[1] - sy) <= 18:
                                g.cross_color = i
                        for i in range(len(CROSS_SIZES)):
                            if size_rect(i).collidepoint(e.pos):
                                g.cross_size = i
                        if HAND_RECT_R.collidepoint(e.pos):
                            g.left_hand = False
                        elif HAND_RECT_L.collidepoint(e.pos):
                            g.left_hand = True
                    if typing and e.type == pygame.KEYDOWN:
                        if key == pygame.K_BACKSPACE:
                            g.name = g.name[:-1]
                        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            typing = False
                        elif e.unicode and e.unicode.isprintable() and len(g.name) < NAME_MAX:
                            g.name += e.unicode
                    elif not typing:
                        if click and SLIDER.inflate(30, 30).collidepoint(e.pos):
                            dragging = True
                        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                            dragging = False
                        if dragging and e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                            part = max(0.0, min(1.0, (e.pos[0] - SLIDER.x) / SLIDER.w))
                            g.sens = SENS_MIN + part * (SENS_MAX - SENS_MIN)
            elif e.type == pygame.MOUSEMOTION and g.time_left > 0:
                g.look(*e.rel)
            elif click:
                g.shoot()
            elif key == pygame.K_ESCAPE:
                state, selected, paused = "menu", 0, g.time_left > 0
                g.vel = 0.0
                set_playing(False)
            elif key == pygame.K_r:
                g.reload()
            elif key == pygame.K_F5:
                g.reset()
                play_sound("restart")
            elif key in (pygame.K_2, pygame.K_KP1):
                g.switch(0)
            elif key in (pygame.K_3, pygame.K_KP2):
                g.switch(1)
            elif key == pygame.K_q:
                g.switch(g.last_weapon)
            elif key == pygame.K_RETURN and g.time_left <= 0:
                g.reset()

        # key repeat only while typing the nickname (hold Backspace to delete fast)
        if typing != repeat_on:
            if typing:
                pygame.key.set_repeat(400, 35)
            else:
                pygame.key.set_repeat()
            repeat_on = typing

        if state == "play":
            keys = pygame.key.get_pressed()
            direction = (int(keys[pygame.K_d] or keys[pygame.K_RIGHT])
                         - int(keys[pygame.K_a] or keys[pygame.K_LEFT]))
            g.update(dt, direction)
            held = pygame.mouse.get_pressed()[0]
            if not held:
                wait_release = False
            if held and g.w['auto'] and not wait_release:
                g.shoot()
            if g.time_left <= 0 and not g.saved:
                save_score(g.score, g.name)
                g.saved = True
            draw_world(screen, g, MAPS[g.map])
            draw_weapon(screen, g)
            draw_hud(screen, g, font, big, bold)
            if keys[pygame.K_TAB] or g.time_left <= 0:
                draw_scoreboard(screen, g, font, big)
        else:
            draw_menu(screen, state, menu_items(paused), selected, font, big, g, typing, map_sel)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
