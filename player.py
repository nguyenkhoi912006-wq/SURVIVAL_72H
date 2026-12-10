
import math
import os

import pygame

from weapons import Projectile, Bomb


class Player:
    """Người chơi: di chuyển, máu, vũ khí, đạn, bom và sprite HD."""

    # Tốc độ nhân vật và tốc độ bay của đạn.
    PLAYER_SPEED = 130
    PISTOL_BULLET_SPEED = 520
    RIFLE_BULLET_SPEED = 980

    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)

        self.radius = 19
        self.speed = self.PLAYER_SPEED

        # Máu.
        self.max_health = 200
        self.health = 200

        self.invulnerable = 0.0
        self.damage_flash = 0.0

        # Phòng thủ bằng 5 ngón.
        self.is_defending = False
        self.defense_ready = True
        self.defense_cooldown = 0.0

        # Người chơi luôn có dao từ đầu.
        # Dao không thể bị mất.
        self.owned_weapons = ["sword"]
        self.current_weapon = "sword"

        # Đạn súng.
        self.ammo = {
            "pistol": 30,
            "rifle": 60
        }

        self.max_ammo = {
            "pistol": 30,
            "rifle": 60
        }

        # Đạn dự trữ.
        self.reserve_ammo = 0

        # Bom.
        self.bombs = 0
        self.max_bombs = 2

        # Hướng nhìn.
        self.facing = (1.0, 0.0)

        # Hiệu ứng chém dao.
        self.slash_timer = 0.0

        # Tải sprite nhân vật.
        self.sprite = None
        self.sprite_size = (64, 64)

        self._load_sprite()

    # =====================================================
    # TAI ANH NHAN VAT
    # =====================================================
    def _load_sprite(self):
        base_dir = os.path.dirname(
            os.path.abspath(__file__)
        )

        sprite_path = os.path.join(
            base_dir,
            "assets",
            "characters",
            "player.png"
        )

        if not os.path.isfile(sprite_path):
            print(
                "[PLAYER] Không tìm thấy player.png, "
                "sử dụng nhân vật dự phòng."
            )
            return

        try:
            image = pygame.image.load(sprite_path)

            if pygame.display.get_surface() is not None:
                image = image.convert_alpha()

            self.sprite = pygame.transform.smoothscale(
                image,
                self.sprite_size
            )

            print(
                "[PLAYER] Đã tải sprite HD: "
                "assets/characters/player.png"
            )

        except (pygame.error, OSError) as exc:
            self.sprite = None
            print(f"[PLAYER] Lỗi tải sprite: {exc}")

    # =====================================================
    # RESET NHAN VAT
    # =====================================================
    def reset(self, x, y):
        self.__init__(x, y)

    # =====================================================
    # DI CHUYEN
    # =====================================================
    def update(
        self,
        dt,
        move_x,
        move_y,
        width,
        height
    ):
        move_x = float(move_x)
        move_y = float(move_y)

        length = math.hypot(
            move_x,
            move_y
        )

        # Chuẩn hóa đường chéo.
        if length > 1.0:
            move_x /= length
            move_y /= length

        # Cập nhật hướng nhìn.
        if length > 0.08:
            self.facing = (
                move_x,
                move_y
            )

        # Di chuyển nhân vật.
        self.x += move_x * self.speed * dt
        self.y += move_y * self.speed * dt

        # Giữ nhân vật trong màn hình.
        self.x = max(
            34.0,
            min(float(width) - 34.0, self.x)
        )

        self.y = max(
            55.0,
            min(float(height) - 35.0, self.y)
        )

        # Giảm thời gian hiệu ứng.
        self.invulnerable = max(
            0.0,
            self.invulnerable - dt
        )

        self.slash_timer = max(
            0.0,
            self.slash_timer - dt
        )

        self.damage_flash = max(
            0.0,
            self.damage_flash - dt
        )

    # =====================================================
    # NHAN SAT THUONG
    # =====================================================
    def take_damage(self, amount):
        if self.invulnerable > 0.0 or self.health <= 0:
            return False

        damage = max(
            0,
            int(amount)
        )

        self.health = max(
            0,
            self.health - damage
        )

        self.invulnerable = 0.55
        self.damage_flash = 0.20

        return True

    # =====================================================
    # HOI MAU
    # =====================================================
    def heal(self, amount):
        amount = max(
            0,
            int(amount)
        )

        before = self.health

        self.health = min(
            self.max_health,
            self.health + amount
        )

        return self.health - before

    # =====================================================
    # NHAN DAN
    # =====================================================
    def add_ammo(self, amount):
        amount = max(
            0,
            int(amount)
        )

        remaining = amount

        # Nạp vào băng đạn đang sử dụng trước.
        if self.current_weapon in self.ammo:

            weapon = self.current_weapon

            capacity = self.max_ammo.get(
                weapon,
                self.ammo[weapon]
            )

            room = max(
                0,
                capacity - self.ammo[weapon]
            )

            loaded = min(
                room,
                remaining
            )

            self.ammo[weapon] += loaded
            remaining -= loaded

        # Phần còn lại vào đạn dự trữ.
        self.reserve_ammo += remaining

        return amount

    # =====================================================
    # NHAT VU KHI
    # =====================================================
    def pickup_weapon(self, weapon_name):
        if weapon_name not in (
            "sword",
            "pistol",
            "rifle"
        ):
            return "Vật phẩm không hợp lệ."

        if weapon_name not in self.owned_weapons:
            self.owned_weapons.append(weapon_name)

        # Nhặt súng sẽ nạp lại băng đạn.
        if weapon_name in self.max_ammo:
            self.ammo[weapon_name] = (
                self.max_ammo[weapon_name]
            )

        self.current_weapon = weapon_name

        names = {
            "sword": "Dao",
            "pistol": "Súng lục",
            "rifle": "Súng trường"
        }

        return (
            f"Đã trang bị {names[weapon_name]}!"
        )

    # =====================================================
    # DOI VU KHI
    # =====================================================
    def switch_weapon(self):
        # Luôn giữ dao trong danh sách.
        if "sword" not in self.owned_weapons:
            self.owned_weapons.insert(
                0,
                "sword"
            )

        if len(self.owned_weapons) <= 1:
            self.current_weapon = "sword"
            return "Bạn hiện chỉ có dao. Hãy nhặt thêm súng!"

        try:
            index = self.owned_weapons.index(
                self.current_weapon
            )
        except ValueError:
            index = 0

        self.current_weapon = self.owned_weapons[
            (index + 1) % len(self.owned_weapons)
        ]

        names = {
            "sword": "Dao",
            "pistol": "Súng lục",
            "rifle": "Súng trường"
        }

        ammo_text = ""

        if self.current_weapon in self.ammo:
            ammo_text = (
                f" ({self.ammo[self.current_weapon]} viên)"
            )

        return (
            f"Đã đổi sang "
            f"{names[self.current_weapon]}"
            f"{ammo_text}."
        )

    # =====================================================
    # TAN CONG
    # =====================================================
    def attack(self, targets, projectiles):
        targets = [
            target
            for target in targets
            if getattr(target, "health", 0) > 0
        ]

        # -------------------------------------------------
        # DAO
        # -------------------------------------------------
        if self.current_weapon == "sword":

            self.slash_timer = 0.22

            candidates = []

            for target in targets:

                dx = target.x - self.x
                dy = target.y - self.y

                distance = math.hypot(
                    dx,
                    dy
                )

                if distance <= 145:
                    candidates.append(
                        (distance, target, dx, dy)
                    )

            if not candidates:
                return (
                    "Chém dao! "
                    "Không có mục tiêu trong tầm."
                )

            candidates.sort(
                key=lambda item: item[0]
            )

            _, _, dx, dy = candidates[0]

            length = max(
                1.0,
                math.hypot(dx, dy)
            )

            self.facing = (
                dx / length,
                dy / length
            )

            hit_count = 0

            for _, target, tx, ty in candidates:

                target_length = max(
                    1.0,
                    math.hypot(tx, ty)
                )

                dot = (
                    (tx / target_length) * self.facing[0]
                    + (ty / target_length) * self.facing[1]
                )

                if dot >= 0.35:

                    target.take_damage(50)
                    hit_count += 1

            return (
                f"Dao gây 50 sát thương! "
                f"Trúng {hit_count} mục tiêu."
            )

        # -------------------------------------------------
        # SUNG LUC / SUNG TRUONG
        # -------------------------------------------------
        if self.current_weapon in (
            "pistol",
            "rifle"
        ):

            weapon = self.current_weapon

            # Kiểm tra đạn.
            if self.ammo.get(weapon, 0) <= 0:

                # Tự nạp từ đạn dự trữ.
                if self.reserve_ammo > 0:

                    loaded = min(
                        self.max_ammo[weapon],
                        self.reserve_ammo
                    )

                    self.ammo[weapon] = loaded
                    self.reserve_ammo -= loaded

                else:

                    # Hết đạn thì quay về dao.
                    self.current_weapon = "sword"

                    return (
                        "Đã hết đạn! "
                        "Tự chuyển về dao."
                    )

            # SÁT THƯƠNG VÀ TỐC ĐỘ ĐẠN.
            if weapon == "pistol":

                damage = 60

                # Giảm tốc độ đạn súng lục.
                speed = self.PISTOL_BULLET_SPEED

                color = (255, 220, 120)

            else:

                damage = 80

                # Giữ tốc độ đạn súng trường.
                speed = self.RIFLE_BULLET_SPEED

                color = (135, 235, 180)

            # -------------------------------------------------
            # AUTO AIM
            # -------------------------------------------------
            target = None
            best_distance = 620.0

            for candidate in targets:

                distance = math.hypot(
                    candidate.x - self.x,
                    candidate.y - self.y
                )

                if distance < best_distance:

                    best_distance = distance
                    target = candidate

            if target is not None:

                target_x = target.x
                target_y = target.y

                dx = target_x - self.x
                dy = target_y - self.y

                length = max(
                    1.0,
                    math.hypot(dx, dy)
                )

                self.facing = (
                    dx / length,
                    dy / length
                )

            else:

                target_x = (
                    self.x + self.facing[0] * 500
                )

                target_y = (
                    self.y + self.facing[1] * 500
                )

            # Tạo viên đạn.
            projectiles.append(
                Projectile(
                    self.x,
                    self.y,
                    target_x,
                    target_y,
                    damage,
                    speed,
                    "player",
                    color,
                    target=target
                )
            )

            self.ammo[weapon] -= 1

            label = (
                "Súng lục"
                if weapon == "pistol"
                else "Súng trường"
            )

            return (
                f"{label}: {damage} sát thương | "
                f"Còn {self.ammo[weapon]} viên."
            )

        return "Chưa có vũ khí phù hợp."

    # =====================================================
    # NEM BOM
    # =====================================================
    def throw_bomb(self, targets, bombs):
        if self.bombs <= 0:
            return "Bạn không còn bom!"

        target = None
        best_distance = 520.0

        for candidate in targets:

            if getattr(candidate, "health", 0) <= 0:
                continue

            distance = math.hypot(
                candidate.x - self.x,
                candidate.y - self.y
            )

            if distance < best_distance:

                best_distance = distance
                target = candidate

        if target is not None:

            dx = target.x - self.x
            dy = target.y - self.y

            length = max(
                1.0,
                math.hypot(dx, dy)
            )

            target_x = (
                target.x + (dx / length) * 25
            )

            target_y = (
                target.y + (dy / length) * 25
            )

        else:

            target_x = (
                self.x + self.facing[0] * 190
            )

            target_y = (
                self.y + self.facing[1] * 190
            )

        target_x = max(
            30.0,
            min(1250.0, target_x)
        )

        target_y = max(
            55.0,
            min(760.0, target_y)
        )

        bombs.append(
            Bomb(
                self.x,
                self.y,
                target_x,
                target_y,
                200,
                155
            )
        )

        self.bombs -= 1

        return (
            f"Đã ném bom! "
            f"Còn {self.bombs}/{self.max_bombs} quả."
        )

    # =====================================================
    # NHAN VAT DU PHONG
    # =====================================================
    def _draw_fallback_character(
        self,
        screen,
        x,
        y,
        body_color
    ):
        pygame.draw.circle(
            screen,
            (25, 50, 75),
            (x, y),
            self.radius + 3
        )

        pygame.draw.circle(
            screen,
            body_color,
            (x, y),
            self.radius
        )

        pygame.draw.circle(
            screen,
            (210, 235, 255),
            (x - 5, y - 7),
            5
        )

    # =====================================================
    # VE NHAN VAT
    # =====================================================
    def draw(self, screen):
        x = int(self.x)
        y = int(self.y)

        if (
            self.invulnerable > 0
            and int(self.invulnerable * 18) % 2 == 0
        ):

            body_color = (255, 245, 245)

        elif self.damage_flash > 0:

            body_color = (255, 105, 105)

        else:

            body_color = (70, 155, 235)

        # Bóng dưới chân.
        pygame.draw.ellipse(
            screen,
            (15, 25, 35),
            (x - 22, y + 16, 44, 13)
        )

        # Vẽ sprite HD nếu có.
        if self.sprite is not None:

            facing_angle = math.atan2(
                self.facing[1],
                self.facing[0]
            )

            rotation_degrees = -math.degrees(
                facing_angle + (math.pi / 2.0)
            )

            rotated = pygame.transform.rotate(
                self.sprite,
                rotation_degrees
            )

            if (
                self.invulnerable > 0
                and int(self.invulnerable * 18) % 2 == 0
            ):
                rotated.set_alpha(150)

            sprite_rect = rotated.get_rect(
                center=(x, y)
            )

            screen.blit(
                rotated,
                sprite_rect
            )

            if self.damage_flash > 0:

                pygame.draw.ellipse(
                    screen,
                    (255, 85, 85),
                    (
                        sprite_rect.x + 5,
                        sprite_rect.y + 5,
                        max(1, sprite_rect.width - 10),
                        max(1, sprite_rect.height - 10)
                    ),
                    2
                )

        else:

            self._draw_fallback_character(
                screen,
                x,
                y,
                body_color
            )

        # Hướng nhìn và vũ khí.
        fx = x + int(self.facing[0] * 20)
        fy = y + int(self.facing[1] * 20)

        pygame.draw.line(
            screen,
            (250, 250, 255),
            (x, y),
            (fx, fy),
            3
        )

        if self.current_weapon == "sword":

            pygame.draw.line(
                screen,
                (230, 240, 255),
                (fx, fy),
                (
                    fx + int(-self.facing[1] * 20),
                    fy + int(self.facing[0] * 20)
                ),
                5
            )

        elif self.current_weapon == "pistol":

            pygame.draw.rect(
                screen,
                (45, 48, 55),
                (fx - 4, fy - 4, 13, 8),
                border_radius=2
            )

        else:

            pygame.draw.rect(
                screen,
                (45, 60, 55),
                (fx - 5, fy - 4, 19, 8),
                border_radius=2
            )

        # Hiệu ứng chém dao.
        if self.slash_timer > 0:

            start = math.atan2(
                self.facing[1],
                self.facing[0]
            ) - 0.95

            end = start + 1.9

            slash_rect = pygame.Rect(
                x - 65,
                y - 65,
                130,
                130
            )

            pygame.draw.arc(
                screen,
                (230, 245, 255),
                slash_rect,
                start,
                end,
                6
            )
