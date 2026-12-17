"""Simple aim trainer. Install: pip install pygame   Run: python aim_trainer.py"""
import json
import math
import os
import random
import pygame

W, H = 1280, 720
CX, CY = W // 2, H // 2

# Settings you can tweak
MAG_SIZE = 12
RELOAD_TIME = 1.4       # seconds
FIRE_DELAY = 0.15       # minimum seconds between shots
ROUND_TIME = 60
TARGET_COUNT = 3
TARGET_RADIUS = 26
BULLSEYE_RADIUS = 9
HERE = os.path.dirname(os.path.abspath(__file__))
MENU = ["Start game", "Weapon", "Top scores", "Fullscreen", "Exit"]
WEAPONS = [
    dict(name="Banana", sheet="bananashooter.png", mag=12, delay=0.15, reload=1.4,
         auto=False, kick=0, spread=0, scores="scores.json"),
    dict(name="Corn-47", sheet="cornrifle.png", mag=30, delay=0.1, reload=2.2,
         auto=True, kick=9, spread=7, scores="scores_corn.json"),
]
AREA_X, AREA_Y = 550, 220   # how far targets spread from the middle


class Game:
    def __init__(self):
        self.sens = 1.0
        self.weapon = 0
        self.reset()

    def reset(self):
        self.view_x = self.view_y = 0.0
        self.w = WEAPONS[self.weapon]
        self.ammo = self.w['mag']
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

    def spawn(self):
        for _ in range(100):  # try to avoid overlapping targets
            x = random.uniform(-AREA_X, AREA_X)
            y = random.uniform(-AREA_Y, AREA_Y)
            if all(math.hypot(x - t[0], y - t[1]) > TARGET_RADIUS * 3 for t in self.targets):
                break
        self.targets.append([x, y, 0.0])  # x, y, age

    def look(self, dx, dy):
        self.view_x = max(-AREA_X, min(AREA_X, self.view_x + dx * self.sens))
        self.view_y = max(-AREA_Y, min(AREA_Y, self.view_y + dy * self.sens))

    def reload(self):
        if self.reload_left <= 0 and self.ammo < self.w['mag']:
            self.reload_left = self.w['reload']

    def shoot(self):
        if self.time_left <= 0 or self.cooldown > 0 or self.reload_left > 0:
            return
        if self.ammo == 0:
            self.reload()
            return
        self.ammo -= 1
        self.shots += 1
        self.burst = self.burst + 1 if self.cooldown > -0.15 else 0
        self.cooldown = self.w['delay']
        self.recoil = 1.0
        self.flash = 0.09
        spread = self.w['spread'] * min(self.burst, 6)
        aim_x = self.view_x + random.uniform(-spread, spread)
        aim_y = self.view_y + random.uniform(-spread, spread)
        for t in self.targets:
            dist = math.hypot(t[0] - aim_x, t[1] - aim_y)
            if dist <= TARGET_RADIUS:
                self.score += 2 if dist <= BULLSEYE_RADIUS else 1
                self.hits += 1
                self.hit_times.append(t[2])
                self.targets.remove(t)
                self.spawn()
                break
        if self.w['kick']:
            self.look(random.uniform(-4, 4) / self.sens, -self.w['kick'] / self.sens)

    def update(self, dt):
        if self.time_left <= 0:
            return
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


def draw_world(screen, g):
    screen.fill((38, 44, 56))
    ox, oy = CX - g.view_x, CY - g.view_y
    for x in range(-1200, 1201, 100):
        pygame.draw.line(screen, (55, 63, 78), (ox + x, 0), (ox + x, H))
    for y in range(-600, 601, 100):
        pygame.draw.line(screen, (55, 63, 78), (0, oy + y), (W, oy + y))
    for x, y, _ in g.targets:
        pos = (int(ox + x), int(oy + y))
        pygame.draw.circle(screen, (255, 120, 40), pos, TARGET_RADIUS)
        pygame.draw.circle(screen, (255, 225, 190), pos, BULLSEYE_RADIUS)


frames = {}
FRAME_SIZE = 480
MUZZLE = (148, 180)   # banana tip inside one 512x512 frame


def load_frames(name):
    sheet = pygame.image.load(os.path.join(HERE, name)).convert_alpha()
    if sheet.get_at((0, 0)).a == 255:        # no transparency: hide the background color
        sheet = sheet.convert()
        sheet.set_colorkey(sheet.get_at((0, 0)))
    size = sheet.get_width() // 4
    for i in range(4):
        part = sheet.subsurface((i * size, 0, size, sheet.get_height()))
        frames.setdefault(name, []).append(pygame.transform.scale(part, (FRAME_SIZE, FRAME_SIZE)))


def draw_weapon(screen, g):
    frame, dip = 0, 0.0              # 0 = idle
    if g.reload_left > 0:
        progress = 1 - g.reload_left / g.w['reload']
        frame = 2 if progress < 0.5 else 3     # toss the peel, grab a new banana
        dip = math.sin(math.pi * progress) * 60
    elif g.flash > 0:
        frame = 1                    # firing
    x = 560 + g.recoil * 18
    y = H - FRAME_SIZE + g.recoil * 28 + dip
    screen.blit(frames[g.w['sheet']][frame], (x, y))
    if frame == 1:
        tip = (x + MUZZLE[0] * FRAME_SIZE / 512, y + MUZZLE[1] * FRAME_SIZE / 512)
        pygame.draw.line(screen, (255, 230, 60), tip, (CX, CY), 3)


def draw_hud(screen, g, font, big):
    gap = 6 + int(g.recoil * 8)
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        pygame.draw.line(screen, (60, 255, 90),
                         (CX + sx * gap, CY + sy * gap),
                         (CX + sx * (gap + 9), CY + sy * (gap + 9)), 2)
    def text(s, pos, f=font):
        img = f.render(s, True, (240, 240, 240))
        screen.blit(img, img.get_rect(center=pos))

    acc = 100 * g.hits / g.shots if g.shots else 0
    avg = 1000 * sum(g.hit_times) / len(g.hit_times) if g.hit_times else 0
    text(f"Time {max(0, g.time_left):.0f}   Score {g.score}   Hits {g.hits}   Accuracy {acc:.0f}%   "
         f"Avg target life {avg:.0f} ms", (CX, 30))
    if g.reload_left <= 0:
        text(f"{g.ammo} / {g.w['mag']}", (100, H - 50), big)
    text(f"LMB shoot | R reload | +/- sens ({g.sens:.1f}) | Esc menu", (CX, 62))
    if g.time_left <= 0:
        text(f"ROUND OVER - Score {g.score} - Enter to play again", (CX, CY - 80), big)


def load_scores(path):
    try:
        with open(os.path.join(HERE, path)) as f:
            return [int(x) for x in json.load(f)]
    except (OSError, ValueError, TypeError):
        return []


def save_score(score, path):
    if score <= 0:
        return
    try:
        with open(os.path.join(HERE, path), "w") as f:
            json.dump(sorted(load_scores(path) + [score], reverse=True)[:5], f)
    except OSError as error:
        print("Could not save score:", error)


def button_rect(i):
    return pygame.Rect(CX - 150, 230 + i * 84, 300, 66)


def draw_menu(screen, state, selected, font, big, weapon):
    screen.fill((38, 44, 56))

    def text(s, pos, f=big, color=(240, 240, 240)):
        img = f.render(s, True, color)
        screen.blit(img, img.get_rect(center=pos))

    if state == "menu":
        text("BANANA AIM TRAINER", (CX, 160), color=(245, 200, 0))
        for i, label in enumerate(MENU):
            color = (245, 200, 0) if i == selected else (80, 90, 110)
            pygame.draw.rect(screen, color, button_rect(i), border_radius=12)
            if label == 'Weapon':
                label = 'Weapon: ' + weapon['name']
            text(label, button_rect(i).center, color=(20, 20, 20) if i == selected else (240, 240, 240))
    else:
        text('TOP SCORES - ' + weapon['name'], (CX, 160), color=(245, 200, 0))
        scores = load_scores(weapon['scores'])
        for i, score in enumerate(scores):
            text(f"{i + 1}.   {score}", (CX, 250 + i * 55))
        if not scores:
            text("No scores yet", (CX, 280))
        text("Click or press Esc to go back", (CX, 600), font)


def set_playing(playing):
    pygame.mouse.set_visible(not playing)
    pygame.event.set_grab(playing)


def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H), pygame.SCALED)
    pygame.display.set_caption("Banana Aim Trainer")
    for w in WEAPONS:
        load_frames(w['sheet'])
    font = pygame.font.Font(None, 30)
    big = pygame.font.Font(None, 52)
    clock = pygame.time.Clock()
    g = Game()
    state, selected, running = "menu", 0, True
    set_playing(False)

    while running:
        dt = clock.tick(144) / 1000
        for e in pygame.event.get():
            key = e.key if e.type == pygame.KEYDOWN else None
            click = e.type == pygame.MOUSEBUTTONDOWN and e.button == 1
            if e.type == pygame.QUIT:
                running = False
            elif key == pygame.K_F11:
                pygame.display.toggle_fullscreen()
            elif state == "menu":
                choice = None
                if e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                    for i in range(len(MENU)):
                        if button_rect(i).collidepoint(e.pos):
                            selected = i
                            if click:
                                choice = i
                elif key in (pygame.K_UP, pygame.K_DOWN):
                    selected = (selected + (1 if key == pygame.K_DOWN else -1)) % len(MENU)
                elif key == pygame.K_RETURN:
                    choice = selected
                if choice == 0:
                    g.reset()
                    state = "play"
                    set_playing(True)
                elif choice == 1:
                    g.weapon = (g.weapon + 1) % len(WEAPONS)
                elif choice == 2:
                    state = "scores"
                elif choice == 3:
                    pygame.display.toggle_fullscreen()
                elif choice == 4:
                    running = False
            elif state == "scores":
                if click or key == pygame.K_ESCAPE:
                    state = "menu"
            elif e.type == pygame.MOUSEMOTION and g.time_left > 0:
                g.look(*e.rel)
            elif click:
                g.shoot()
            elif key == pygame.K_ESCAPE:
                state = "menu"
                set_playing(False)
            elif key == pygame.K_r:
                g.reload()
            elif key == pygame.K_RETURN and g.time_left <= 0:
                g.reset()
            elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                g.sens = min(3.0, g.sens + 0.1)
            elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                g.sens = max(0.2, g.sens - 0.1)

        if state == "play":
            g.update(dt)
            if g.w['auto'] and pygame.mouse.get_pressed()[0]:
                g.shoot()
            if g.time_left <= 0 and not g.saved:
                save_score(g.score, g.w['scores'])
                g.saved = True
            draw_world(screen, g)
            draw_weapon(screen, g)
            draw_hud(screen, g, font, big)
        else:
            draw_menu(screen, state, selected, font, big, WEAPONS[g.weapon])
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
