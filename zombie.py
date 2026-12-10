import math
import random
import pygame
from weapons import Projectile


REGION_STYLE = {
    1: {
        "zombie_name": "Thây ma băng",
        "zombie_color": (130, 205, 225),
        "boss_name": "BĂNG VƯƠNG",
        "boss_color": (90, 180, 220),
        "zombie_speed": 66,
    },
    2: {
        "zombie_name": "Thây ma đồng bằng",
        "zombie_color": (125, 175, 95),
        "boss_name": "MỘC THÚ VƯƠNG",
        "boss_color": (140, 190, 90),
        "zombie_speed": 76,
    },
    3: {
        "zombie_name": "Thây ma dung nham",
        "zombie_color": (220, 105, 65),
        "boss_name": "HỎA NGỤC CHỦ",
        "boss_color": (235, 95, 50),
        "zombie_speed": 85,
    },
}


class Zombie:
    def __init__(self, x, y, region=1):
        style = REGION_STYLE.get(region, REGION_STYLE[1])
        self.x = float(x)
        self.y = float(y)
        self.region = region
        self.name = style["zombie_name"]
        self.color = style["zombie_color"]
        self.radius = 17
        self.max_health = 200
        self.health = 200
        self.speed = style["zombie_speed"]
        self.attack_cooldown = random.uniform(0.1, 0.8)
        self.hit_flash = 0.0

    def take_damage(self, amount):
        self.health = max(0, self.health - int(amount))
        self.hit_flash = 0.12

    def update(self, dt, player):
        if self.health <= 0:
            return
        self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
        self.hit_flash = max(0.0, self.hit_flash - dt)

        dx = player.x - self.x
        dy = player.y - self.y
        distance = max(1.0, math.hypot(dx, dy))
        if distance > self.radius + player.radius + 4:
            self.x += dx / distance * self.speed * dt
            self.y += dy / distance * self.speed * dt
        elif self.attack_cooldown <= 0:
            if getattr(player, "is_defending", False) and getattr(player, "defense_ready", False):
                # Khi đang giơ 5 ngón, lá chắn chặn một đòn zombie.
                player.defense_ready = False
                player.defense_cooldown = 10.0
            else:
                player.take_damage(20)
            self.attack_cooldown = 0.9

    def draw(self, screen, small_font, camera_x=0, camera_y=0):
        x, y = int(self.x - camera_x), int(self.y - camera_y)
        color = (255, 245, 245) if self.hit_flash > 0 else self.color
        pygame.draw.ellipse(screen, (25, 30, 28), (x - 16, y + 10, 32, 10))
        pygame.draw.circle(screen, (65, 70, 65), (x, y), self.radius + 2)
        pygame.draw.circle(screen, color, (x, y), self.radius)
        pygame.draw.circle(screen, (35, 40, 35), (x - 6, y - 3), 3)
        pygame.draw.circle(screen, (35, 40, 35), (x + 6, y - 3), 3)
        pygame.draw.line(screen, (50, 35, 35), (x - 5, y + 7), (x + 5, y + 7), 2)

        bar_w = 34
        pygame.draw.rect(screen, (45, 30, 30), (x - bar_w // 2, y - 27, bar_w, 5), border_radius=2)
        pygame.draw.rect(screen, (220, 65, 65), (x - bar_w // 2, y - 27, int(bar_w * self.health / self.max_health), 5), border_radius=2)


class Boss:
    """Boss có ba kỹ năng: dậm đất, lao tới và gọi thêm zombie."""

    def __init__(self, x, y, region=1):
        style = REGION_STYLE.get(region, REGION_STYLE[1])
        self.x = float(x)
        self.y = float(y)
        self.region = region
        self.name = style["boss_name"]
        self.color = style["boss_color"]
        self.radius = 39
        # Máu boss tăng theo từng ngày; máu zombie thường vẫn giữ 200.
        self.max_health = {1: 500, 2: 1000, 3: 1500}.get(region, 500)
        self.health = self.max_health
        self.world_width = 1280
        self.world_height = 800

        self.state = "idle"
        self.state_timer = 2.0
        self.attack_timer = 2.3
        self.stomp_target = (x, y)
        self.dash_direction = (1.0, 0.0)
        self.dash_hit = False
        self.hit_flash = 0.0
        self.summon_request = 0

    def take_damage(self, amount):
        self.health = max(0, self.health - int(amount))
        self.hit_flash = 0.14

    def update(self, dt, player):
        self.hit_flash = max(0.0, self.hit_flash - dt)
        self.summon_request = 0

        if self.state == "idle":
            dx = player.x - self.x
            dy = player.y - self.y
            distance = max(1.0, math.hypot(dx, dy))
            if distance > 125:
                self.x += dx / distance * 55 * dt
                self.y += dy / distance * 55 * dt

            self.attack_timer -= dt
            if self.attack_timer <= 0:
                attack = random.choice(("stomp", "dash", "summon"))
                if attack == "stomp":
                    self.state = "stomp_charge"
                    self.state_timer = 2.0
                    self.stomp_target = (player.x, player.y)
                elif attack == "dash":
                    self.state = "dash_charge"
                    self.state_timer = 0.7
                    dx = player.x - self.x
                    dy = player.y - self.y
                    length = max(1.0, math.hypot(dx, dy))
                    self.dash_direction = (dx / length, dy / length)
                    self.dash_hit = False
                else:
                    self.state = "summon_charge"
                    self.state_timer = 1.25

        elif self.state == "stomp_charge":
            self.state_timer -= dt
            if self.state_timer <= 0:
                tx, ty = self.stomp_target
                if math.hypot(player.x - tx, player.y - ty) <= 155:
                    player.take_damage(40)
                self.state = "idle"
                self.attack_timer = 1.35

        elif self.state == "dash_charge":
            self.state_timer -= dt
            if self.state_timer <= 0:
                self.state = "dashing"
                self.state_timer = 0.58

        elif self.state == "dashing":
            self.x += self.dash_direction[0] * 500 * dt
            self.y += self.dash_direction[1] * 500 * dt
            self.x = max(35, min(self.world_width - 35, self.x))
            self.y = max(60, min(self.world_height - 45, self.y))
            if not self.dash_hit and math.hypot(player.x - self.x, player.y - self.y) < self.radius + player.radius + 13:
                player.take_damage(35)
                self.dash_hit = True
            self.state_timer -= dt
            if self.state_timer <= 0:
                self.state = "idle"
                self.attack_timer = 1.5

        elif self.state == "summon_charge":
            self.state_timer -= dt
            if self.state_timer <= 0:
                self.summon_request = 4
                self.state = "idle"
                self.attack_timer = 1.7

        return self.summon_request

    def draw(self, screen, font, camera_x=0, camera_y=0):
        x, y = int(self.x - camera_x), int(self.y - camera_y)
        color = (255, 245, 245) if self.hit_flash > 0 else self.color

        # Bóng và phần thân boss.
        pygame.draw.ellipse(screen, (25, 25, 30), (x - 36, y + 25, 72, 22))
        pygame.draw.circle(screen, (50, 45, 48), (x, y), self.radius + 5)
        pygame.draw.circle(screen, color, (x, y), self.radius)
        pygame.draw.circle(screen, (40, 35, 35), (x - 13, y - 5), 6)
        pygame.draw.circle(screen, (40, 35, 35), (x + 13, y - 5), 6)
        pygame.draw.circle(screen, (255, 220, 125), (x - 13, y - 5), 2)
        pygame.draw.circle(screen, (255, 220, 125), (x + 13, y - 5), 2)
        pygame.draw.arc(screen, (55, 35, 35), (x - 14, y + 5, 28, 20), 3.4, 5.9, 3)

        # Vòng cảnh báo kỹ năng dậm đất trong 2 giây.
        if self.state == "stomp_charge":
            tx = int(self.stomp_target[0] - camera_x)
            ty = int(self.stomp_target[1] - camera_y)
            pygame.draw.circle(screen, (255, 85, 65), (tx, ty), 155, 3)
            pygame.draw.circle(screen, (255, 165, 85), (tx, ty), 155, 1)
            text = font.render("DẬM ĐẤT! DI CHUYỂN RA XA", True, (255, 235, 210))
            screen.blit(text, text.get_rect(center=(tx, ty - 175)))
        elif self.state == "dash_charge":
            text = font.render("BOSS ĐANG LẤY ĐÀ!", True, (255, 220, 150))
            screen.blit(text, text.get_rect(center=(x, y - 58)))
        elif self.state == "dashing":
            pygame.draw.line(screen, (255, 175, 95), (x, y), (x - int(self.dash_direction[0] * 55), y - int(self.dash_direction[1] * 55)), 9)
        elif self.state == "summon_charge":
            text = font.render("ĐANG TRIỆU HỒI ZOMBIE", True, (255, 210, 155))
            screen.blit(text, text.get_rect(center=(x, y - 58)))


class Teammate:
    """Đồng đội dùng súng hỗ trợ trong 60 giây."""

    def __init__(self, x, y, lifetime=60.0):
        self.x = float(x)
        self.y = float(y)
        self.radius = 15
        self.time_left = lifetime
        self.fire_cooldown = 0.2
        self.color = (90, 205, 165)

    def update(self, dt, targets, projectiles):
        self.time_left -= dt
        self.fire_cooldown -= dt
        if self.fire_cooldown <= 0:
            target = None
            best_distance = 620
            for candidate in targets:
                if getattr(candidate, "health", 0) <= 0:
                    continue
                distance = math.hypot(candidate.x - self.x, candidate.y - self.y)
                if distance < best_distance:
                    target = candidate
                    best_distance = distance
            if target is not None:
                projectiles.append(
                    Projectile(
                        self.x, self.y, target.x, target.y, 25, 850,
                        "ally", (105, 255, 190), target=target
                    )
                )
            self.fire_cooldown = 0.72

    def draw(self, screen, camera_x=0, camera_y=0):
        x, y = int(self.x - camera_x), int(self.y - camera_y)
        pygame.draw.ellipse(screen, (15, 30, 30), (x - 15, y + 9, 30, 9))
        pygame.draw.circle(screen, (35, 80, 75), (x, y), self.radius + 2)
        pygame.draw.circle(screen, self.color, (x, y), self.radius)
        pygame.draw.circle(screen, (235, 245, 225), (x - 4, y - 6), 4)
        pygame.draw.rect(screen, (35, 50, 50), (x + 7, y - 4, 16, 6), border_radius=2)
