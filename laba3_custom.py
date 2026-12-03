import math
import random
import pygame
from pygame.math import Vector2
from enum import Enum

WIDTH, HEIGHT = 1280, 720
BG_COLOR = (100, 100, 200)
TILT_THRESHOLD = 75.0
AIM_TIMEOUT = 15.0

SHAKE_DURATION = 0.35
SHAKE_MAG = 6.0


class GS(Enum):
    MENU = 0
    APPROACH = 1
    AIM = 2
    WIN = 3
    LOSE = 4


# ---------------------------------------------------------------- Aircraft
class Aircraft:
    MAX_Y_SPEED = 220.0
    ACCEL_RATE = 4.5
    FALL_ACCEL = 400.0
    FALL_JITTER = 150.0
    FALL_BACK_ACCEL = -200.0
    OFFSCREEN_MARGIN = 80

    def __init__(self, x, y, direction=0,
                 image_path='', image_path_r=None, image_path_l=None,
                 fallback_color=(200, 200, 200)):
        self.pos = Vector2(x, y)
        self.velocity = Vector2(0, 0)
        self.direction = direction
        self.alive = True
        self.hit = False
        self.trail_timer = 0.0

        sign = random.choice((-1.0, 1.0))
        self.fall_accel_y = sign * (self.FALL_ACCEL + random.uniform(
            -self.FALL_JITTER, self.FALL_JITTER))
        self._fallback = fallback_color

        self._sources = {
            'straight': image_path,
            'right':    image_path_r or image_path,
            'left':     image_path_l or image_path,
        }
        self._sprites = {k: self._load(p) for k, p in self._sources.items()}
        self._tilt = 'straight'
        self._rebuild()

    def _load(self, path):
        try:
            return pygame.transform.rotate(
                pygame.image.load(path).convert_alpha(), 90)
        except (pygame.error, FileNotFoundError):
            surf = pygame.Surface((40, 40), pygame.SRCALPHA)
            pygame.draw.circle(surf, self._fallback, (20, 20), 20)
            return surf

    def _rebuild(self):
        img = self._sprites[self._tilt]
        self.image = pygame.transform.rotate(img, -self.direction)
        center = (self.rect.center if hasattr(self, 'rect')
                  else (round(self.pos.x), round(self.pos.y)))
        self.rect = self.image.get_rect(center=center)

    def _update_tilt(self, prev_y, dt):
        vy = (self.pos.y - prev_y) / dt if dt > 0 else 0.0
        if vy > TILT_THRESHOLD:
            new_tilt = 'right'
        elif vy < -TILT_THRESHOLD:
            new_tilt = 'left'
        else:
            new_tilt = 'straight'
        if new_tilt != self._tilt:
            self._tilt = new_tilt
            self._rebuild()

    def take_hit(self):
        if self.hit:
            return
        self.hit = True

    def update(self, dt):
        if not self.alive:
            return
        if self.hit:
            self.velocity.x += self.FALL_BACK_ACCEL * dt
            self.velocity.y += self.fall_accel_y * dt
        prev_y = self.pos.y
        self.pos += self.velocity * dt
        self.rect.center = (round(self.pos.x), round(self.pos.y))
        self._update_tilt(prev_y, dt)
        if self.hit and (
                self.pos.y > HEIGHT + self.OFFSCREEN_MARGIN or
                self.pos.y < -self.OFFSCREEN_MARGIN or
                self.pos.x < -self.OFFSCREEN_MARGIN or
                self.pos.x > WIDTH + self.OFFSCREEN_MARGIN):
            self.alive = False

    def draw(self, surface, offset=(0, 0)):
        if self.alive:
            surface.blit(self.image, self.rect.move(offset))


# ---------------------------------------------------------------- Interceptor
class Interceptor(Aircraft):
    IMAGE   = "assets/interceptor.png"
    IMAGE_R = "assets/interceptor_r.png"
    IMAGE_L = "assets/interceptor_l.png"

    OSC_MID = 360.0
    OSC_AMP = 130.0
    OSC_OMEGA = 2.2
    APPROACH_SPEED = 150.0
    MISSILES = 2

    def __init__(self, x, y, direction=180):
        super().__init__(x, y, direction,
                         self.IMAGE, self.IMAGE_R, self.IMAGE_L,
                         fallback_color=(120, 200, 255))
        self.MISSILES = type(self).MISSILES
        self.phase = 'approach'
        self.osc_time = 0.0

    def update_autopilot(self, dt):
        prev_y = self.pos.y
        if self.phase == 'approach':
            self.pos.y -= self.APPROACH_SPEED * dt
            if self.pos.y <= self.OSC_MID + self.OSC_AMP:
                self.pos.y = self.OSC_MID + self.OSC_AMP
                self.phase = 'oscillate'
                self.osc_time = 0.0
        else:
            self.osc_time += dt
            self.pos.y = self.OSC_MID + self.OSC_AMP * math.cos(
                self.OSC_OMEGA * self.osc_time)
        self.rect.center = (round(self.pos.x), round(self.pos.y))
        self._update_tilt(prev_y, dt)

    def draw_aim_cone(self, surface, offset=(0, 0), length=999):
        half_angle = Missile.SEEKER_HALF_ANGLE
        fwd = Vector2(1, 0)
        color = (255, 220, 120)
        p0 = (self.pos.x + offset[0], self.pos.y + offset[1])
        for angle in (-half_angle, half_angle):
            end = self.pos + fwd.rotate(angle) * length
            p1 = (end.x + offset[0], end.y + offset[1])
            pygame.draw.line(surface, color, p0, p1, 1)


# ---------------------------------------------------------------- Fighter / Bomber
class Fighter(Aircraft):
    IMAGE   = "assets/fighter.png"
    IMAGE_R = "assets/fighter_r.png"
    IMAGE_L = "assets/fighter_l.png"
    FALL_ACCEL = 500.0
    FALL_JITTER = 150.0

    def __init__(self, x, y, direction=180):
        super().__init__(x, y, direction,
                         self.IMAGE, self.IMAGE_R, self.IMAGE_L,
                         fallback_color=(255, 120, 90))


class Bomber(Aircraft):
    IMAGE   = "assets/bomber.png"
    IMAGE_R = "assets/bomber_r.png"
    IMAGE_L = "assets/bomber_l.png"
    FALL_ACCEL = 320.0
    FALL_JITTER = 80.0

    def __init__(self, x, y, direction=180):
        super().__init__(x, y, direction,
                         self.IMAGE, self.IMAGE_R, self.IMAGE_L,
                         fallback_color=(170, 170, 170))


# ---------------------------------------------------------------- Missile
class Missile(Aircraft):
    SEEKER_HALF_ANGLE = 3.0
    TURN_RATE = 60.0
    MAX_HITS = 1

    START_SPEED = 300.0
    MAX_SPEED = 900.0
    MIN_SPEED = 50.0
    BOOST_TIME = 0.5
    DRAG_RATE = 1.1

    def __init__(self, x, y, direction=0, speed=None, fighters=None, bomber=None):
        super().__init__(x, y, direction, "assets/missile.png",
                         fallback_color=(255, 220, 120))
        self.speed = speed if speed is not None else self.START_SPEED
        self.age = 0.0
        self.hits_left = self.MAX_HITS
        self.velocity = self._forward() * self.speed
        self.target = (self._acquire_once(fighters, bomber)
                       if fighters is not None and bomber is not None
                       else None)

    def _forward(self):
        r = math.radians(self.direction)
        return Vector2(math.cos(r), math.sin(r))

    def _in_seeker_cone(self, target):
        to = target.pos - self.pos
        if to.length_squared() < 1:
            return False
        return abs(self._forward().angle_to(to)) <= self.SEEKER_HALF_ANGLE

    def _acquire_once(self, fighters, bomber):
        def ok(t):
            return (t.alive and not t.hit
                    and self._in_seeker_cone(t))
        candidates = [f for f in fighters if ok(f)]
        if ok(bomber):
            candidates.append(bomber)
        if not candidates:
            return None
        return min(candidates, key=lambda t: self.pos.distance_squared_to(t.pos))

    def _guide(self, dt):
        if self.target is None or not self.target.alive:
            return
        to = self.target.pos - self.pos
        desired = math.degrees(math.atan2(to.y, to.x))
        diff = (desired - self.direction + 180) % 360 - 180
        max_turn = self.TURN_RATE * dt
        delta = max(-max_turn, min(max_turn, diff))
        if abs(delta) > 0.01:
            self.direction += delta
            self._rebuild()

    def _update_speed(self, dt):
        self.age += dt
        if self.age < self.BOOST_TIME:
            t = self.age / self.BOOST_TIME
            self.speed = self.START_SPEED + (self.MAX_SPEED - self.START_SPEED) * (1 - (1 - t) ** 2)
        else:
            self.speed = max(self.MIN_SPEED, self.speed * (1 - self.DRAG_RATE * dt))

    def destroy(self):
        self.alive = False

    def update(self, dt):
        if not self.alive:
            return
        self._update_speed(dt)
        self._guide(dt)
        self.velocity = self._forward() * self.speed
        prev_y = self.pos.y
        self.pos += self.velocity * dt
        self.rect.center = (round(self.pos.x), round(self.pos.y))
        self._update_tilt(prev_y, dt)
        if not (0 <= self.pos.x <= WIDTH and 0 <= self.pos.y <= HEIGHT):
            self.destroy()


# ---------------------------------------------------------------- Explosion
class Explosion:
    DURATION = 0.4

    def __init__(self, x, y, max_radius=60, duration=None):
        self.pos = Vector2(x, y)
        self.age = 0.0
        self.alive = True
        self.max_radius = max_radius
        if duration is not None:
            self.DURATION = duration

    def update(self, dt):
        self.age += dt
        if self.age >= self.DURATION:
            self.alive = False

    def draw(self, surface, offset=(0, 0)):
        if not self.alive:
            return
        t = self.age / self.DURATION
        radius = int(self.max_radius * (1.0 * t))
        if radius <= 0:
            return
        size = radius * 2 + 2
        tmp = pygame.Surface((size, size), pygame.SRCALPHA)
        cx = cy = size // 2
        outer_alpha = int(220 * (1.0 - t))
        inner_alpha = int(255 * (1.0 - t))
        pygame.draw.circle(tmp, (255, 140, 30, outer_alpha), (cx, cy), radius)
        if radius > 6:
            pygame.draw.circle(tmp, (255, 240, 150, inner_alpha),
                               (cx, cy), int(radius * 0.55))
        blit_pos = (int(self.pos.x - size // 2 + offset[0]),
                    int(self.pos.y - size // 2 + offset[1]))
        surface.blit(tmp, blit_pos)


# ---------------------------------------------------------------- Background
class Background:
    BASE_SPEED = 600
    NOISE_SPEED = 1000

    def __init__(self, image_path=None):
        
        self.base_surf = pygame.Surface((WIDTH, HEIGHT)).convert()
        self.base_surf.fill((100, 100, 255))
        for x in range(0, WIDTH, 64):
            pygame.draw.line(self.base_surf, (27, 30, 44), (x, 0), (x, HEIGHT))
        for y in range(0, HEIGHT, 64):
            pygame.draw.line(self.base_surf, (27, 30, 44), (0, y), (WIDTH, y))
        self.noise_surf = self._make_fractal_noise()
        self.base_scroll = 0.0
        self.noise_scroll = 0.0

    @staticmethod
    def _make_fractal_noise():
        width, height = 320, 180
        surf = pygame.Surface((width, height), pygame.SRCALPHA)
        rng = random.Random(73421)
        layers = []
        for cells_x, cells_y in ((4, 3), (8, 6), (16, 12), (32, 24)):
            grid = [[rng.random() for _ in range(cells_x)]
                    for _ in range(cells_y)]
            layers.append((cells_x, cells_y, grid))

        for y in range(height):
            row = y / height
            for x in range(width):
                col = x / width
                value, amplitude, total = 0.0, 1.0, 0.0
                for cells_x, cells_y, grid in layers:
                    gx, gy = col * cells_x, row * cells_y
                    ix, iy = int(gx), int(gy)
                    fx, fy = gx - ix, gy - iy
                    fx = fx * fx * (3 - 2 * fx)
                    fy = fy * fy * (3 - 2 * fy)
                    a = grid[iy % cells_y][ix % cells_x]
                    b = grid[iy % cells_y][(ix + 1) % cells_x]
                    c = grid[(iy + 1) % cells_y][ix % cells_x]
                    d = grid[(iy + 1) % cells_y][(ix + 1) % cells_x]
                    top = a + (b - a) * fx
                    bottom = c + (d - c) * fx
                    value += (top + (bottom - top) * fy) * amplitude
                    total += amplitude
                    amplitude *= 0.5
                shade = int(200 * value / total)
                surf.set_at((x, y), (shade, shade + 3, min(70, shade + 14), 145))
        return pygame.transform.smoothscale(surf, (WIDTH, HEIGHT)).convert_alpha()

    def update(self, dt):
        self.base_scroll = (self.base_scroll + self.BASE_SPEED * dt) % self.base_surf.get_width()
        self.noise_scroll = (self.noise_scroll + self.NOISE_SPEED * dt) % self.noise_surf.get_width()

    @staticmethod
    def _draw_tiled(surface, image, scroll, offset=(0, 0)):
        w, h = image.get_size()
        start_x = (-int(scroll) + offset[0]) % w - w
        start_y = offset[1] % h - h
        x = start_x
        while x < WIDTH:
            y = start_y
            while y < HEIGHT:
                surface.blit(image, (x, y))
                y += h
            x += w

    def draw(self, surface, offset=(0, 0)):
        self._draw_tiled(surface, self.base_surf, self.base_scroll, offset)
        self._draw_tiled(surface, self.noise_surf, self.noise_scroll, offset)


# ---------------------------------------------------------------- main
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Перехват")
    clock = pygame.time.Clock()
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 32)

    background = Background("assets/background.png")

    def new_game():
        interceptor = Interceptor(200, 720)
        fighters = [Fighter(900, 300), Fighter(920, 420), Fighter(880, 330), Fighter(890, 440)]
        bomber = Bomber(1150, 360)
        return interceptor, fighters, bomber, None, 0.0

    def add_fall_trail(aircraft, dt):
        aircraft.trail_timer += dt
        while aircraft.trail_timer >= 0.075:
            aircraft.trail_timer -= 0.075
            trail_explosions.append(Explosion(
                aircraft.pos.x + random.uniform(-aircraft.rect.width * 0.35,
                                                aircraft.rect.width * 0.35),
                aircraft.pos.y + random.uniform(-aircraft.rect.height * 0.35,
                                                aircraft.rect.height * 0.35),
                max_radius=random.randint(5, 11),
                duration=random.uniform(0.18, 0.32)))

    interceptor, fighters, bomber, missile, aim_timer = new_game()
    explosions = []
    defeat_explosions = []
    trail_explosions = []
    defeat_spawn_timer = 0.0
    lose_elapsed = 0.0
    lose_explosions_started = False
    shake_timer = 0.0
    state = GS.MENU

    running = True
    while running:
        dt = clock.tick(60) / 1000
        state_at_frame_start = state

        if shake_timer > 0:
            shake_timer = max(0.0, shake_timer - dt)

        # ---------------- events ----------------
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                if state == GS.MENU:
                    interceptor, fighters, bomber, missile, aim_timer = new_game()
                    explosions = []
                    defeat_explosions = []
                    trail_explosions = []
                    defeat_spawn_timer = 0.0
                    lose_elapsed = 0.0
                    lose_explosions_started = False
                    shake_timer = 0.0
                    state = GS.APPROACH
                elif state == GS.AIM and missile is None and interceptor.MISSILES > 0:
                    missile = Missile(interceptor.pos.x, interceptor.pos.y,
                                      speed=600, fighters=fighters, bomber=bomber)
                    interceptor.MISSILES -= 1
                elif state in (GS.WIN, GS.LOSE):
                    interceptor, fighters, bomber, missile, aim_timer = new_game()
                    explosions = []
                    defeat_explosions = []
                    trail_explosions = []
                    defeat_spawn_timer = 0.0
                    lose_elapsed = 0.0
                    lose_explosions_started = False
                    shake_timer = 0.0
                    state = GS.APPROACH

        # ---------------- gamestates ----------------
        if state == GS.APPROACH:
            interceptor.update_autopilot(dt)
            if interceptor.phase == 'oscillate':
                state = GS.AIM
                aim_timer = 0.0
        elif state == GS.AIM:
            interceptor.update_autopilot(dt)
            if missile is None:
                aim_timer += dt
                if aim_timer >= AIM_TIMEOUT:
                    state = GS.LOSE

        # ---------------- missile ----------------
        if missile is not None:
            missile.update(dt)

            if missile.alive:
                if missile.age < missile.BOOST_TIME:
                    missile.trail_timer += dt
                    while missile.trail_timer >= 0.045:
                        missile.trail_timer -= 0.045
                        tail = missile.pos - missile._forward() * random.uniform(14, 28)
                        tail += Vector2(random.uniform(-4, 4), random.uniform(-4, 4))
                        trail_explosions.append(Explosion(
                            tail.x, tail.y, max_radius=random.randint(4, 9),
                            duration=random.uniform(0.16, 0.28)))
                hit_target = None
                if bomber.alive and not bomber.hit and missile.rect.colliderect(bomber.rect):
                    hit_target = bomber
                else:
                    for f in fighters:
                        if f.alive and not f.hit and missile.rect.colliderect(f.rect):
                            hit_target = f
                            break

                if hit_target is not None:
                    hit_target.take_hit()
                    max_r = 110 if hit_target is bomber else 70
                    explosions.append(Explosion(hit_target.pos.x,
                                                hit_target.pos.y,
                                                max_radius=max_r))
                    shake_timer = SHAKE_DURATION
                    missile.hits_left -= 1

                    if hit_target is bomber:
                        state = GS.WIN
                        missile.destroy()
                    elif missile.hits_left <= 0:
                        missile.destroy()

            if not missile.alive:
                if state == GS.AIM and interceptor.MISSILES == 0:
                    state = GS.LOSE
                missile = None

        # ---------------- other ----------------
        for f in fighters:
            f.update(dt)
            if f.hit and f.alive:
                add_fall_trail(f, dt)
        bomber.update(dt)
        if bomber.hit and bomber.alive:
            add_fall_trail(bomber, dt)
        for effects in (explosions, defeat_explosions, trail_explosions):
            for effect in effects:
                effect.update(dt)
            effects[:] = [effect for effect in effects if effect.alive]
        if state == GS.LOSE:
            shake_timer = SHAKE_DURATION
            if state_at_frame_start != GS.LOSE:
                lose_elapsed = 0.0
                lose_explosions_started = False
                interceptor.velocity = Vector2(-720, -130)
            lose_elapsed += dt
            if not lose_explosions_started:
                interceptor.pos += interceptor.velocity * dt
                interceptor.rect.center = (round(interceptor.pos.x), round(interceptor.pos.y))
                if lose_elapsed >= 0.85 or interceptor.pos.x < -interceptor.OFFSCREEN_MARGIN:
                    lose_explosions_started = True
            if lose_explosions_started:
                defeat_spawn_timer -= dt
                if defeat_spawn_timer <= 0:
                    defeat_spawn_timer += 0.10
                    for _ in range(5):
                        defeat_explosions.append(Explosion(
                            random.uniform(0, WIDTH), random.uniform(0, HEIGHT),
                            max_radius=random.randint(24, 78),
                            duration=random.uniform(0.45, 1.0)))
        fighters = [f for f in fighters if f.alive]
        background.update(dt)

        # ---------------- screenshake ----------------
        if shake_timer > 0:
            frac = shake_timer / SHAKE_DURATION
            mag = SHAKE_MAG * frac
            offset = (int(random.uniform(-mag, mag)),
                      int(random.uniform(-mag, mag)))
        else:
            offset = (0, 0)

        # ---------------- draw ----------------
        screen.fill(BG_COLOR)
        background.draw(screen, offset)
        for e in defeat_explosions:
            e.draw(screen, offset)
        for e in trail_explosions:
            e.draw(screen, offset)
        interceptor.draw(screen, offset)
        if state == GS.AIM and missile is None:
            interceptor.draw_aim_cone(screen, offset)
        for f in fighters:
            f.draw(screen, offset)
        bomber.draw(screen, offset)
        if missile is not None:
            missile.draw(screen, offset)
        for e in explosions:
            e.draw(screen, offset)

        # ---------------- UI ----------------
        if state == GS.MENU:
            txt = font.render("Press SPACEBAR to play", True, (255, 255, 255))
            screen.blit(txt, txt.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
        elif state == GS.AIM:
            t_left = max(0.0, AIM_TIMEOUT - aim_timer)
            txt = small_font.render(f"Time: {t_left:.1f}s", True, (255, 255, 100))
            screen.blit(txt, (20, 20))
            txt = small_font.render(f"Missiles: {interceptor.MISSILES}",
                                    True, (255, 255, 255))
            screen.blit(txt, (20, 60))
        elif state == GS.WIN:
            txt = font.render("WIN! Press SPACE to play again",
                              True, (100, 255, 100))
            screen.blit(txt, txt.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
        elif state == GS.LOSE:
            txt = font.render("LOSE! Press SPACE to try again",
                              True, (255, 100, 100))
            screen.blit(txt, txt.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
