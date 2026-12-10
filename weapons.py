import math
import pygame


class Projectile:
    """Đạn có vệt sáng rõ ràng và hỗ trợ ngắm bám mục tiêu ở mức vừa phải."""

    def __init__(
        self, x, y, target_x, target_y, damage, speed=760, owner="player",
        color=(255, 230, 120), target=None
    ):
        self.x = float(x)
        self.y = float(y)
        self.prev_x = self.x
        self.prev_y = self.y
        self.damage = int(damage)
        self.speed = float(speed)
        self.owner = owner
        self.color = color
        # Tăng kích thước để đạn dễ quan sát ở độ phân giải 1280x800.
        self.radius = 7 if owner == "player" else 6
        self.life = 1.8
        self.target = target
        self.turn_rate = 5.5  # radian/giây; hỗ trợ bám mục tiêu đang di chuyển.

        dx = target_x - x
        dy = target_y - y
        length = math.hypot(dx, dy)
        if length < 0.001:
            dx, dy, length = 1.0, 0.0, 1.0
        self.vx = dx / length * self.speed
        self.vy = dy / length * self.speed

    def update(self, dt):
        self.prev_x = self.x
        self.prev_y = self.y

        # Điều chỉnh hướng nhẹ về phía mục tiêu đã khóa; không đổi tốc độ viên đạn.
        if self.target is not None and getattr(self.target, "health", 0) > 0:
            dx = self.target.x - self.x
            dy = self.target.y - self.y
            if math.hypot(dx, dy) > 1.0:
                desired_angle = math.atan2(dy, dx)
                current_angle = math.atan2(self.vy, self.vx)
                angle_delta = (desired_angle - current_angle + math.pi) % (2 * math.pi) - math.pi
                max_turn = self.turn_rate * max(0.0, dt)
                angle_delta = max(-max_turn, min(max_turn, angle_delta))
                new_angle = current_angle + angle_delta
                self.vx = math.cos(new_angle) * self.speed
                self.vy = math.sin(new_angle) * self.speed

        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, screen, camera_x=0, camera_y=0):
        # Vệt đạn có viền tối và lõi sáng để nổi bật trên cả nền sáng lẫn tối.
        head = (int(self.x - camera_x), int(self.y - camera_y))
        tail = (int(self.prev_x - camera_x), int(self.prev_y - camera_y))
        pygame.draw.line(screen, (20, 24, 30), tail, head, self.radius * 2 + 5)
        pygame.draw.line(screen, self.color, tail, head, self.radius + 4)
        pygame.draw.line(screen, (255, 250, 220), tail, head, 3)
        pygame.draw.circle(screen, (25, 28, 34), head, self.radius + 3)
        pygame.draw.circle(screen, self.color, head, self.radius + 1)
        pygame.draw.circle(screen, (255, 255, 245), head, max(3, self.radius // 2))


class Bomb:
    """Bom được ném tới mặt đất, chờ ngòi nổ rồi phát nổ theo vùng."""

    def __init__(self, x, y, target_x, target_y, damage=200, blast_radius=155):
        self.start_x = float(x)
        self.start_y = float(y)
        self.x = float(x)
        self.y = float(y)
        self.target_x = float(target_x)
        self.target_y = float(target_y)
        self.damage = int(damage)
        self.blast_radius = float(blast_radius)

        self.state = "flying"
        self.flight_duration = 0.48
        self.flight_time = 0.0
        self.fuse_time = 1.05
        self.explosion_time = 0.42
        self.explosion_age = 0.0
        self.height = 0.0
        self.detonated = False
        self.damage_applied = False

    def update(self, dt):
        if self.state == "flying":
            self.flight_time += dt
            t = min(1.0, self.flight_time / self.flight_duration)
            self.x = self.start_x + (self.target_x - self.start_x) * t
            self.y = self.start_y + (self.target_y - self.start_y) * t
            self.height = math.sin(t * math.pi) * 48
            if t >= 1.0:
                self.state = "armed"
                self.height = 0.0

        elif self.state == "armed":
            self.fuse_time -= dt
            if self.fuse_time <= 0:
                self.state = "exploding"
                self.detonated = True
                self.explosion_age = 0.0

        elif self.state == "exploding":
            self.explosion_age += dt
            if self.explosion_age >= self.explosion_time:
                self.state = "done"

    def draw(self, screen, camera_x=0, camera_y=0):
        if self.state == "done":
            return

        if self.state != "exploding":
            draw_x = int(self.x - camera_x)
            draw_y = int(self.y - camera_y - self.height)
            ground_y = int(self.y - camera_y)
            pygame.draw.ellipse(screen, (35, 35, 35), (draw_x - 9, ground_y - 4, 18, 9))
            pygame.draw.circle(screen, (40, 42, 48), (draw_x, draw_y), 9)
            pygame.draw.circle(screen, (230, 185, 75), (draw_x - 3, draw_y - 3), 3)
            if self.state == "armed":
                blink = int(self.fuse_time * 8) % 2 == 0
                if blink:
                    pygame.draw.circle(screen, (255, 75, 55), (draw_x, draw_y - 13), 4)
        else:
            progress = min(1.0, self.explosion_age / self.explosion_time)
            radius = int(self.blast_radius * (0.48 + progress * 0.52))
            alpha_surface = pygame.Surface((radius * 2 + 8, radius * 2 + 8), pygame.SRCALPHA)
            pygame.draw.circle(alpha_surface, (255, 135, 35, 80), (radius + 4, radius + 4), radius)
            pygame.draw.circle(alpha_surface, (255, 220, 100, 145), (radius + 4, radius + 4), int(radius * 0.55))
            screen.blit(alpha_surface, (int(self.x - camera_x - radius - 4), int(self.y - camera_y - radius - 4)))
            pygame.draw.circle(screen, (255, 245, 190), (int(self.x - camera_x), int(self.y - camera_y)), max(5, int(radius * 0.25)))


class GroundItem:
    """Vật phẩm nằm trên bản đồ để người chơi nhặt."""

    INFO = {
        "sword": ("DAO", (215, 220, 235)),
        "pistol": ("SÚNG LỤC", (225, 190, 105)),
        "rifle": ("SÚNG TRƯỜNG", (105, 195, 150)),
        "bomb": ("BOM", (235, 105, 75)),
    }

    def __init__(self, item_type, x, y):
        self.item_type = item_type
        self.x = float(x)
        self.y = float(y)
        self.radius = 17
        self.bob = 0.0

    def update(self, dt):
        self.bob += dt * 3.0

    def draw(self, screen, font, camera_x=0, camera_y=0):
        label, color = self.INFO.get(self.item_type, (self.item_type.upper(), (220, 220, 220)))
        x = int(self.x - camera_x)
        world_y = self.y + math.sin(self.bob) * 3
        y = int(world_y - camera_y)
        pygame.draw.ellipse(screen, (0, 0, 0), (x - 17, int(self.y - camera_y + 12), 34, 10))
        pygame.draw.circle(screen, (255, 255, 255), (x, y), 17)
        pygame.draw.circle(screen, color, (x, y), 13)

        if self.item_type == "sword":
            pygame.draw.line(screen, (245, 248, 255), (x - 7, y + 7), (x + 8, y - 8), 4)
            pygame.draw.line(screen, (80, 55, 35), (x - 9, y + 8), (x - 3, y + 2), 4)
        elif self.item_type == "pistol":
            pygame.draw.rect(screen, (55, 58, 65), (x - 8, y - 3, 16, 7), border_radius=2)
            pygame.draw.rect(screen, (55, 58, 65), (x - 3, y + 2, 6, 8), border_radius=2)
        elif self.item_type == "rifle":
            pygame.draw.line(screen, (45, 55, 48), (x - 10, y), (x + 11, y), 5)
            pygame.draw.line(screen, (45, 55, 48), (x + 3, y), (x + 7, y + 7), 3)
        elif self.item_type == "bomb":
            pygame.draw.circle(screen, (45, 45, 50), (x, y), 8)
            pygame.draw.line(screen, (250, 210, 95), (x + 3, int(y - 7)), (x + 8, int(y - 12)), 3)

        text = font.render(label, True, (255, 255, 255))
        shadow = font.render(label, True, (20, 25, 30))
        rect = text.get_rect(center=(x, int(self.y - camera_y + 31)))
        screen.blit(shadow, (rect.x + 1, rect.y + 1))
        screen.blit(text, rect)
