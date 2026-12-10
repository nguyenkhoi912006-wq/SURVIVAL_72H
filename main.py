
import math
import random
import sys
import os
import time

import pygame

try:
    import cv2
    import mediapipe as mp
except Exception:
    cv2 = None
    mp = None

from player import Player
from zombie import Zombie, Boss, Teammate
from weapons import GroundItem
from survival import Survival, REGIONS


# ============================================================
# CẤU HÌNH GAME
# ============================================================
pygame.init()

WIDTH, HEIGHT = 1280, 800
FPS = 60
PICKUP_RANGE = 105

SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("SURVIVAL 72H - HÀNH TRÌNH SINH TỒN")
CLOCK = pygame.time.Clock()


# ============================================================
# TẢI BẢN ĐỒ HD
# ============================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MAP_DIR = os.path.join(BASE_DIR, "assets", "maps")

MAP_FILES = {
    1: "day1_snow.png",
    2: "day2_grass.png",
    3: "day3_lava.png",
}

MAP_BACKGROUNDS = {}

for map_day, filename in MAP_FILES.items():

    image_path = os.path.join(
        MAP_DIR,
        filename
    )

    if os.path.isfile(image_path):

        try:
            map_image = pygame.image.load(
                image_path
            ).convert()

            MAP_BACKGROUNDS[map_day] = pygame.transform.smoothscale(
                map_image,
                (WIDTH, HEIGHT)
            )

            print(
                f"[MAP] Da tai ban do ngay {map_day}: {filename}"
            )

        except (pygame.error, OSError) as exc:

            print(
                f"[MAP] Khong tai duoc {filename}: {exc}"
            )

    else:

        print(
            f"[MAP] Khong tim thay: assets/maps/{filename}"
        )


# ============================================================
# FONT TIẾNG VIỆT
# ============================================================
WINDOWS_FONTS = os.path.join(
    os.environ.get("WINDIR", r"C:\Windows"),
    "Fonts"
)

FONT_CANDIDATES = (
    os.path.join(WINDOWS_FONTS, "arial.ttf"),
    os.path.join(WINDOWS_FONTS, "segoeui.ttf"),
    os.path.join(WINDOWS_FONTS, "tahoma.ttf"),
)

FONT_PATH = next(
    (path for path in FONT_CANDIDATES if os.path.isfile(path)),
    None
)


def load_font(size, bold=False):

    if FONT_PATH is not None:

        try:
            font = pygame.font.Font(
                FONT_PATH,
                size
            )

            font.set_bold(bold)
            return font

        except (pygame.error, OSError):
            pass

    matched_font = (
        pygame.font.match_font("arial")
        or pygame.font.match_font("segoeui")
    )

    if matched_font:
        font = pygame.font.Font(matched_font, size)
    else:
        font = pygame.font.Font(None, size)

    font.set_bold(bold)

    return font


FONT_BIG = load_font(54, True)
FONT_TITLE = load_font(34, True)
FONT_MED = load_font(23, True)
FONT = load_font(18)
FONT_SMALL = load_font(14)

WHITE = (245, 248, 250)
DARK = (20, 27, 35)
GOLD = (250, 205, 100)
RED = (220, 70, 70)
GREEN = (80, 200, 130)


# ============================================================
# ĐIỀU KHIỂN TAY BẰNG MEDIAPIPE
#
# Tay trái:
#   Di chuyển nhân vật.
#
# Tay phải:
#   0 ngón: tấn công.
#   2 ngón: nhặt vật phẩm / dùng hòm.
#   5 ngón: phòng thủ.
#   LIKE: ném bom.
# ============================================================
class HandController:

    def __init__(self):

        self.cap = None
        self.hands = None
        self.available = False

        self.preview = None
        self.left_position = None

        self.right_fingers = None
        self.right_thumbs_up = False

        self._movement_vector = (0.0, 0.0)

        self.joystick_center = (0.25, 0.5)
        self.left_control_max_x = 0.5

        self.status = "Đang khởi tạo camera..."

        if cv2 is None or mp is None:
            self.status = "Chưa có OpenCV/MediaPipe"
            return

        try:

            camera_options = []

            if (
                sys.platform.startswith("win")
                and hasattr(cv2, "CAP_DSHOW")
            ):

                camera_options.extend((
                    (0, cv2.CAP_DSHOW),
                    (1, cv2.CAP_DSHOW),
                ))

            camera_options.extend((
                (0, cv2.CAP_ANY),
                (1, cv2.CAP_ANY),
            ))

            for camera_index, backend in camera_options:

                candidate = cv2.VideoCapture(
                    camera_index,
                    backend
                )

                if candidate is not None and candidate.isOpened():

                    candidate.set(
                        cv2.CAP_PROP_FRAME_WIDTH,
                        640
                    )

                    candidate.set(
                        cv2.CAP_PROP_FRAME_HEIGHT,
                        480
                    )

                    frame_ok, _ = candidate.read()

                    if frame_ok:
                        self.cap = candidate
                        break

                if candidate is not None:
                    candidate.release()

            if self.cap is None:

                self.status = "Không mở được camera"
                return

            self.hands = mp.solutions.hands.Hands(
                static_image_mode=False,
                max_num_hands=2,
                model_complexity=1,
                min_detection_confidence=0.60,
                min_tracking_confidence=0.55,
            )

            self.available = True
            self.status = "Camera sẵn sàng"

        except Exception as exc:

            self.status = f"Lỗi camera: {exc}"
            self.available = False

            if self.cap is not None:
                self.cap.release()
                self.cap = None

    # --------------------------------------------------------
    # ĐẾM SỐ NGÓN TAY
    # --------------------------------------------------------
    @staticmethod
    def _count_fingers(landmarks):

        lm = landmarks.landmark
        count = 0

        for tip, pip in (
            (8, 6),
            (12, 10),
            (16, 14),
            (20, 18)
        ):

            if lm[tip].y < lm[pip].y - 0.018:
                count += 1

        thumb_tip = lm[4]
        thumb_ip = lm[3]
        index_mcp = lm[5]

        tip_dist = math.hypot(
            thumb_tip.x - index_mcp.x,
            thumb_tip.y - index_mcp.y
        )

        ip_dist = math.hypot(
            thumb_ip.x - index_mcp.x,
            thumb_ip.y - index_mcp.y
        )

        if tip_dist > ip_dist + 0.045:
            count += 1

        return count

    # --------------------------------------------------------
    # NHẬN DIỆN LIKE
    # --------------------------------------------------------
    @staticmethod
    def _is_thumbs_up(landmarks):

        lm = landmarks.landmark

        thumb_tip = lm[4]
        thumb_ip = lm[3]
        thumb_mcp = lm[2]

        thumb_points_up = (
            thumb_tip.y < thumb_ip.y - 0.045
            and thumb_tip.y < thumb_mcp.y - 0.075
        )

        tip_to_mcp = math.hypot(
            thumb_tip.x - thumb_mcp.x,
            thumb_tip.y - thumb_mcp.y
        )

        ip_to_mcp = math.hypot(
            thumb_ip.x - thumb_mcp.x,
            thumb_ip.y - thumb_mcp.y
        )

        thumb_extended = (
            tip_to_mcp > ip_to_mcp + 0.035
        )

        folded_count = 0

        for mcp_id, pip_id, tip_id in (
            (5, 6, 8),
            (9, 10, 12),
            (13, 14, 16),
            (17, 18, 20)
        ):

            mcp = lm[mcp_id]
            pip = lm[pip_id]
            tip = lm[tip_id]

            pip_distance = math.hypot(
                pip.x - mcp.x,
                pip.y - mcp.y
            )

            tip_distance = math.hypot(
                tip.x - mcp.x,
                tip.y - mcp.y
            )

            if tip_distance < pip_distance * 1.18:
                folded_count += 1

        return (
            thumb_points_up
            and thumb_extended
            and folded_count >= 3
        )

    # --------------------------------------------------------
    # CẬP NHẬT CAMERA
    # --------------------------------------------------------
    def update(self):

        self.left_position = None
        self.right_fingers = None
        self.right_thumbs_up = False

        if not self.available or self.cap is None:
            self._movement_vector = (0.0, 0.0)
            return

        ok, frame = self.cap.read()

        if not ok or frame is None:

            self.status = "Camera không nhận được hình"
            self.preview = None
            self._movement_vector = (0.0, 0.0)
            return

        frame = cv2.flip(frame, 1)

        rgb = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        result = self.hands.process(rgb)

        if result.multi_hand_landmarks:

            handedness_list = result.multi_handedness or []

            for index, hand_landmarks in enumerate(
                result.multi_hand_landmarks
            ):

                label = "Right"

                if index < len(handedness_list):

                    label = (
                        handedness_list[index]
                        .classification[0]
                        .label
                    )

                lm = hand_landmarks.landmark

                # TAY TRÁI: ĐIỀU KHIỂN NHÂN VẬT.
                if label == "Left":

                    fingertip = lm[8]

                    finger_x = float(fingertip.x)
                    finger_y = float(fingertip.y)

                    inside_left_zone = (
                        0.0 <= finger_x <= self.left_control_max_x
                    )

                    if inside_left_zone:

                        self.left_position = (
                            finger_x,
                            finger_y
                        )

                    frame_h, frame_w = frame.shape[:2]

                    tip_px = (
                        int(finger_x * frame_w),
                        int(finger_y * frame_h)
                    )

                    tip_color = (
                        (40, 235, 120)
                        if inside_left_zone
                        else (40, 70, 240)
                    )

                    cv2.circle(
                        frame,
                        tip_px,
                        9,
                        tip_color,
                        -1
                    )

                    cv2.circle(
                        frame,
                        tip_px,
                        13,
                        (245, 250, 255),
                        2
                    )

                # TAY PHẢI: NHẬN DIỆN CỬ CHỈ.
                elif label == "Right":

                    self.right_fingers = self._count_fingers(
                        hand_landmarks
                    )

                    self.right_thumbs_up = self._is_thumbs_up(
                        hand_landmarks
                    )

                mp.solutions.drawing_utils.draw_landmarks(
                    frame,
                    hand_landmarks,
                    mp.solutions.hands.HAND_CONNECTIONS
                )

        rgb_preview = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        self.preview = pygame.image.frombuffer(
            rgb_preview.tobytes(),
            (frame.shape[1], frame.shape[0]),
            "RGB"
        ).copy()

        self.status = "Đang nhận diện 2 tay"

        # ----------------------------------------------------
        # JOYSTICK ẢO
        # ----------------------------------------------------
        if self.left_position is None:

            self._movement_vector = (0.0, 0.0)

        else:

            x, y = self.left_position

            center_x, center_y = self.joystick_center

            offset_x = x - center_x
            offset_y = y - center_y

            deadzone = 0.010
            full_range_x = 0.095
            full_range_y = 0.19

            def joystick_axis(offset, full_range):

                magnitude = abs(offset)

                if magnitude <= deadzone:
                    return 0.0

                ratio = (
                    (magnitude - deadzone)
                    / (full_range - deadzone)
                )

                ratio = max(
                    0.0,
                    min(1.0, ratio)
                )

                ratio = ratio ** 0.72

                return math.copysign(
                    ratio,
                    offset
                )

            move_x = joystick_axis(
                offset_x,
                full_range_x
            )

            move_y = joystick_axis(
                offset_y,
                full_range_y
            )

            length = math.hypot(
                move_x,
                move_y
            )

            if length > 1.0:

                move_x /= length
                move_y /= length

            if move_x == 0.0 and move_y == 0.0:

                self._movement_vector = (0.0, 0.0)

            else:

                smoothing = 0.84

                old_x, old_y = self._movement_vector

                smooth_x = (
                    old_x * (1.0 - smoothing)
                    + move_x * smoothing
                )

                smooth_y = (
                    old_y * (1.0 - smoothing)
                    + move_y * smoothing
                )

                smooth_length = math.hypot(
                    smooth_x,
                    smooth_y
                )

                if smooth_length > 1.0:

                    smooth_x /= smooth_length
                    smooth_y /= smooth_length

                self._movement_vector = (
                    smooth_x,
                    smooth_y
                )

    def movement_vector(self):
        return self._movement_vector

    # --------------------------------------------------------
    # HIỂN THỊ CAMERA
    # --------------------------------------------------------
    def draw_preview(self, screen):

        box = pygame.Rect(
            WIDTH - 250,
            HEIGHT - 178,
            230,
            158
        )

        pygame.draw.rect(
            screen,
            (12, 18, 24),
            box,
            border_radius=10
        )

        pygame.draw.rect(
            screen,
            (230, 235, 240),
            box,
            2,
            border_radius=10
        )

        if self.preview is not None:

            preview = pygame.transform.smoothscale(
                self.preview,
                (222, 126)
            )

            screen.blit(
                preview,
                (box.x + 4, box.y + 4)
            )

        else:

            label = FONT_SMALL.render(
                "CAMERA",
                True,
                WHITE
            )

            screen.blit(
                label,
                label.get_rect(
                    center=(box.centerx, box.centery - 6)
                )
            )

        status = FONT_SMALL.render(
            self.status[:33],
            True,
            (220, 230, 235)
        )

        screen.blit(
            status,
            (box.x + 6, box.bottom - 20)
        )

    def close(self):

        if self.cap is not None:
            self.cap.release()

        if self.hands is not None:
            self.hands.close()


# ============================================================
# HÀM GIAO DIỆN
# ============================================================
def draw_text(
    surface,
    text,
    font,
    color,
    center,
    shadow=False
):

    rendered = font.render(
        str(text),
        True,
        color
    )

    rect = rendered.get_rect(
        center=center
    )

    if shadow:

        shadow_render = font.render(
            str(text),
            True,
            (10, 15, 20)
        )

        surface.blit(
            shadow_render,
            (rect.x + 2, rect.y + 2)
        )

    surface.blit(
        rendered,
        rect
    )

    return rect


def draw_button(
    surface,
    rect,
    text,
    mouse_pos,
    active=True
):

    hovered = (
        rect.collidepoint(mouse_pos)
        and active
    )

    color = (
        (65, 125, 165)
        if hovered
        else (42, 82, 115)
    )

    if not active:
        color = (65, 70, 75)

    pygame.draw.rect(
        surface,
        (13, 20, 28),
        rect.move(0, 5),
        border_radius=12
    )

    pygame.draw.rect(
        surface,
        color,
        rect,
        border_radius=12
    )

    pygame.draw.rect(
        surface,
        (155, 205, 225),
        rect,
        2,
        border_radius=12
    )

    draw_text(
        surface,
        text,
        FONT_MED,
        WHITE,
        rect.center
    )


def draw_panel(surface, rect, alpha=225):

    panel = pygame.Surface(
        (rect.width, rect.height),
        pygame.SRCALPHA
    )

    panel.fill(
        (12, 20, 29, alpha)
    )

    surface.blit(
        panel,
        rect.topleft
    )

    pygame.draw.rect(
        surface,
        (130, 175, 195),
        rect,
        2,
        border_radius=14
    )


def format_time(seconds):

    seconds = max(
        0,
        int(seconds)
    )

    return (
        f"{seconds // 60:02d}:"
        f"{seconds % 60:02d}"
    )


# ============================================================
# VẼ MÁU
# ============================================================
def draw_health_bar(
    screen,
    x,
    y,
    width,
    height,
    value,
    maximum,
    fill_color
):

    pygame.draw.rect(
        screen,
        (35, 35, 40),
        (x, y, width, height),
        border_radius=5
    )

    ratio = (
        0.0
        if maximum <= 0
        else max(0.0, min(1.0, value / maximum))
    )

    if ratio > 0:

        pygame.draw.rect(
            screen,
            fill_color,
            (
                x,
                y,
                max(1, int(width * ratio)),
                height
            ),
            border_radius=5
        )

    pygame.draw.rect(
        screen,
        (230, 235, 240),
        (x, y, width, height),
        1,
        border_radius=5
    )


# ============================================================
# VẼ BẢN ĐỒ
# ============================================================
def draw_environment(screen, day, elapsed):

    # Ưu tiên dùng ảnh bản đồ HD.
    if day in MAP_BACKGROUNDS:

        screen.blit(
            MAP_BACKGROUNDS[day],
            (0, 0)
        )

    # NỀN DỰ PHÒNG NGÀY 1.
    elif day == 1:

        screen.fill((175, 218, 232))

        for row in range(7):
            for col in range(11):

                x = col * 135 + (row % 2) * 45
                y = row * 125 + 20

                pygame.draw.ellipse(
                    screen,
                    (190, 229, 239),
                    (x, y, 92, 38)
                )

                pygame.draw.ellipse(
                    screen,
                    (210, 240, 246),
                    (x + 12, y + 5, 50, 14)
                )

        for x in (45, 120, 1160, 1230):
            for y in (150, 320, 510, 690):

                pygame.draw.rect(
                    screen,
                    (100, 90, 75),
                    (x - 5, y + 15, 10, 28)
                )

                pygame.draw.polygon(
                    screen,
                    (40, 105, 125),
                    [
                        (x, y - 35),
                        (x - 25, y + 20),
                        (x + 25, y + 20)
                    ]
                )

                pygame.draw.polygon(
                    screen,
                    (65, 145, 160),
                    [
                        (x, y - 18),
                        (x - 20, y + 24),
                        (x + 20, y + 24)
                    ]
                )

        for i in range(30):

            x = (i * 197 + 51) % WIDTH
            y = (i * 113 + 77) % HEIGHT

            pygame.draw.circle(
                screen,
                (235, 250, 255),
                (x, y),
                2
            )

    # NỀN DỰ PHÒNG NGÀY 2.
    elif day == 2:

        screen.fill((105, 155, 88))

        for row in range(8):
            for col in range(12):

                x = col * 115 + (row % 2) * 35
                y = row * 105 + 18

                pygame.draw.ellipse(
                    screen,
                    (115, 165, 95),
                    (x, y, 70, 32)
                )

                pygame.draw.line(
                    screen,
                    (145, 185, 105),
                    (x + 8, y + 17),
                    (x + 48, y + 9),
                    2
                )

        for x, y in (
            (70, 120),
            (1190, 155),
            (95, 700),
            (1170, 690),
            (300, 90),
            (1000, 90)
        ):

            pygame.draw.rect(
                screen,
                (90, 65, 42),
                (x - 5, y, 10, 33)
            )

            pygame.draw.circle(
                screen,
                (45, 105, 55),
                (x, y - 5),
                26
            )

            pygame.draw.circle(
                screen,
                (65, 130, 65),
                (x - 13, y + 4),
                17
            )

    # NỀN DỰ PHÒNG NGÀY 3.
    else:

        screen.fill((65, 58, 55))

        for i in range(12):

            y = 70 + i * 62
            points = []

            for x in range(-20, WIDTH + 40, 90):

                wave = (
                    math.sin(
                        x * 0.012
                        + i * 0.8
                        + elapsed * 0.45
                    )
                    * 11
                )

                points.append(
                    (x, int(y + wave))
                )

            if len(points) >= 2:

                pygame.draw.lines(
                    screen,
                    (150, 65, 40),
                    False,
                    points,
                    5
                )

                pygame.draw.lines(
                    screen,
                    (235, 105, 45),
                    False,
                    [
                        (x, point_y - 2)
                        for x, point_y in points
                    ],
                    2
                )

        for i in range(38):

            x = (i * 173 + 61) % WIDTH
            y = (i * 97 + 31) % HEIGHT

            pygame.draw.circle(
                screen,
                (105, 88, 78),
                (x, y),
                5 + i % 6
            )

        glow = pygame.Surface(
            (WIDTH, HEIGHT),
            pygame.SRCALPHA
        )

        pygame.draw.rect(
            glow,
            (185, 55, 30, 24),
            (0, HEIGHT - 170, WIDTH, 170)
        )

        screen.blit(
            glow,
            (0, 0)
        )

    pygame.draw.rect(
        screen,
        (25, 35, 40),
        (13, 13, WIDTH - 26, HEIGHT - 26),
        3,
        border_radius=12
    )


# ============================================================
# VẬT PHẨM
# ============================================================
def random_ground_position():

    return (
        random.randint(90, WIDTH - 90),
        random.randint(110, HEIGHT - 100)
    )


def spawn_ground_item(items, item_type=None):

    # Dao là vũ khí mặc định, không cần sinh dao trên bản đồ.
    if item_type is None:

        item_type = random.choice(
            ("pistol", "rifle", "bomb")
        )

    x, y = random_ground_position()

    items.append(
        GroundItem(item_type, x, y)
    )


# ============================================================
# HÒM TIẾP TẾ HỒI MÁU
# ============================================================
def create_supply_crate(player, items):

    for _ in range(150):

        x, y = random_ground_position()

        if math.hypot(
            x - player.x,
            y - player.y
        ) < 220:
            continue

        if any(
            math.hypot(x - item.x, y - item.y) < 85
            for item in items
        ):
            continue

        return {
            "x": float(x),
            "y": float(y),
            "cooldown": 0.0
        }

    return {
        "x": float(WIDTH - 120),
        "y": float(HEIGHT - 120),
        "cooldown": 0.0
    }


def draw_supply_crate(screen, crate, font):

    x = int(crate["x"])
    y = int(crate["y"])

    pygame.draw.ellipse(
        screen,
        (20, 25, 25),
        (x - 27, y + 17, 54, 15)
    )

    body = pygame.Rect(
        x - 24,
        y - 19,
        48,
        38
    )

    pygame.draw.rect(
        screen,
        (105, 65, 35),
        body,
        border_radius=5
    )

    pygame.draw.rect(
        screen,
        (225, 180, 85),
        body,
        3,
        border_radius=5
    )

    pygame.draw.rect(
        screen,
        (135, 88, 45),
        (x - 24, y - 19, 48, 10),
        border_radius=3
    )

    pygame.draw.line(
        screen,
        (230, 190, 110),
        (x - 13, y - 17),
        (x - 13, y + 17),
        3
    )

    pygame.draw.line(
        screen,
        (230, 190, 110),
        (x + 13, y - 17),
        (x + 13, y + 17),
        3
    )

    pygame.draw.rect(
        screen,
        (210, 55, 55),
        (x - 4, y - 10, 8, 20),
        border_radius=2
    )

    pygame.draw.rect(
        screen,
        (210, 55, 55),
        (x - 10, y - 4, 20, 8),
        border_radius=2
    )

    label = font.render(
        "HÒM TIẾP TẾ",
        True,
        (255, 255, 245)
    )

    label_rect = label.get_rect(
        center=(x, y + 34)
    )

    screen.blit(
        label,
        label_rect
    )

    if crate["cooldown"] <= 0:

        status = font.render(
            "SẴN SÀNG",
            True,
            (110, 255, 145)
        )

    else:

        status = font.render(
            f"{crate['cooldown']:.1f}s",
            True,
            (255, 225, 125)
        )

    screen.blit(
        status,
        status.get_rect(center=(x, y + 50))
    )


# ============================================================
# HÒM ĐẠN
# ============================================================
def create_ammo_crate(player, items, supply_crate):

    for _ in range(200):

        x, y = random_ground_position()

        if math.hypot(
            x - player.x,
            y - player.y
        ) < 220:
            continue

        if math.hypot(
            x - supply_crate["x"],
            y - supply_crate["y"]
        ) < 180:
            continue

        if any(
            math.hypot(x - item.x, y - item.y) < 75
            for item in items
        ):
            continue

        return {
            "x": float(x),
            "y": float(y),
            "cooldown": 0.0
        }

    return {
        "x": float(WIDTH - 115),
        "y": float(HEIGHT - 120),
        "cooldown": 0.0
    }


def draw_ammo_crate(screen, crate, font):

    x = int(crate["x"])
    y = int(crate["y"])

    pygame.draw.ellipse(
        screen,
        (20, 25, 25),
        (x - 29, y + 17, 58, 14)
    )

    body = pygame.Rect(
        x - 27,
        y - 20,
        54,
        38
    )

    pygame.draw.rect(
        screen,
        (35, 75, 100),
        body,
        border_radius=5
    )

    pygame.draw.rect(
        screen,
        (130, 205, 225),
        body,
        3,
        border_radius=5
    )

    for offset in (-13, 0, 13):

        pygame.draw.rect(
            screen,
            (205, 175, 85),
            (x + offset - 3, y - 10, 6, 17)
        )

        pygame.draw.circle(
            screen,
            (245, 220, 135),
            (x + offset, y - 10),
            3
        )

    label = font.render(
        "HÒM ĐẠN",
        True,
        (255, 255, 245)
    )

    screen.blit(
        label,
        label.get_rect(center=(x, y + 34))
    )

    if crate["cooldown"] <= 0:

        status = font.render(
            "SẴN SÀNG",
            True,
            (110, 255, 145)
        )

    else:

        status = font.render(
            f"{crate['cooldown']:.1f}s",
            True,
            (255, 225, 125)
        )

    screen.blit(
        status,
        status.get_rect(center=(x, y + 50))
    )


# ============================================================
# HIỂN THỊ ĐỒNG ĐỘI ĐANG CHỜ TUYỂN
# ============================================================
def draw_ally_candidate(
    screen,
    candidate,
    progress,
    nearby
):

    candidate.draw(screen)

    x = int(candidate.x)
    y = int(candidate.y)

    pygame.draw.circle(
        screen,
        (95, 245, 180),
        (x, y),
        25,
        2
    )

    label = FONT_SMALL.render(
        "ĐỒNG ĐỘI",
        True,
        (235, 255, 245)
    )

    screen.blit(
        label,
        label.get_rect(
            center=(x, y - 34)
        )
    )

    if nearby:

        hint = FONT_SMALL.render(
            "GIỮ YÊN 3 GIÂY",
            True,
            (255, 240, 150)
        )

        screen.blit(
            hint,
            hint.get_rect(
                center=(x, y - 49)
            )
        )

        bar = pygame.Rect(
            x - 35,
            y + 28,
            70,
            8
        )

        pygame.draw.rect(
            screen,
            (25, 30, 35),
            bar,
            border_radius=4
        )

        fill_width = int(
            70 * max(
                0.0,
                min(1.0, progress / 3.0)
            )
        )

        if fill_width > 0:

            pygame.draw.rect(
                screen,
                (85, 225, 155),
                (
                    bar.x,
                    bar.y,
                    fill_width,
                    bar.height
                ),
                border_radius=4
            )

        pygame.draw.rect(
            screen,
            (235, 245, 240),
            bar,
            1,
            border_radius=4
        )

    else:

        hint = FONT_SMALL.render(
            "ĐẾN GẦN ĐỂ TUYỂN",
            True,
            (235, 255, 245)
        )

        screen.blit(
            hint,
            hint.get_rect(
                center=(x, y - 49)
            )
        )


# ============================================================
# KHỞI TẠO TRẬN ĐẤU
# ============================================================
def create_game():

    survival = Survival()

    player = Player(
        WIDTH // 2,
        HEIGHT // 2
    )

    player.is_defending = False
    player.defense_ready = True
    player.defense_cooldown = 0.0

    items = []

    # Dao đã có sẵn.
    # Súng và bom xuất hiện trên bản đồ.
    for kind in (
        "pistol",
        "rifle",
        "bomb",
        "bomb",
        "pistol"
    ):

        spawn_ground_item(
            items,
            kind
        )

    supply_crate = create_supply_crate(
        player,
        items
    )

    ammo_crate = create_ammo_crate(
        player,
        items,
        supply_crate
    )

    return {
        "survival": survival,
        "player": player,
        "zombies": [],
        "projectiles": [],
        "bombs": [],
        "items": items,

        "supply_crate": supply_crate,
        "ammo_crate": ammo_crate,

        "boss": None,

        "teammate": None,
        "ally_candidate": None,

        "ally_recruit_progress": 0.0,
        "ally_nearby": False,

        "item_spawn_timer": 16.0,
        "weapon_spawn_timer": 10.0,

        "message": "Hãy thu thập súng, bom và đạn trên bản đồ.",
        "message_timer": 4.0,
    }


# ============================================================
# TÌM MỤC TIÊU
# ============================================================
def find_targets(game):

    targets = list(
        game["zombies"]
    )

    boss = game["boss"]

    if boss is not None and boss.health > 0:
        targets.append(boss)

    return targets


def set_message(game, text, duration=2.4):

    game["message"] = text
    game["message_timer"] = duration


# ============================================================
# NHẶT VẬT PHẨM / DÙNG HÒM
# ============================================================
def attempt_pickup(game):

    player = game["player"]
    items = game["items"]

    # Hòm tiếp tế.
    crate = game.get("supply_crate")

    if crate is not None:

        distance = math.hypot(
            crate["x"] - player.x,
            crate["y"] - player.y
        )

        if distance <= 88:

            if crate["cooldown"] > 0:

                set_message(
                    game,
                    f"Hòm tiếp tế đang hồi: {crate['cooldown']:.1f}s",
                    1.5
                )

                return

            old_health = player.health

            player.heal(60)

            healed = player.health - old_health

            ammo_given = player.add_ammo(30)

            crate["cooldown"] = 10.0

            set_message(
                game,
                (
                    f"Hòm tiếp tế: +{healed} máu, "
                    f"+{ammo_given} đạn. Hồi sau 10 giây!"
                ),
                3.0
            )

            return

    # Hòm đạn riêng.
    ammo_crate = game.get("ammo_crate")

    if ammo_crate is not None:

        distance = math.hypot(
            ammo_crate["x"] - player.x,
            ammo_crate["y"] - player.y
        )

        if distance <= 88:

            if ammo_crate["cooldown"] > 0:

                set_message(
                    game,
                    f"Hòm đạn đang hồi: {ammo_crate['cooldown']:.1f}s",
                    1.5
                )

                return

            player.add_ammo(60)

            ammo_crate["cooldown"] = 15.0

            set_message(
                game,
                "Đã nhận 60 viên đạn! Hòm đạn hồi sau 15 giây.",
                2.5
            )

            return

    # Tìm vật phẩm gần nhất.
    nearest_index = None
    nearest_distance = float(PICKUP_RANGE)

    for index, item in enumerate(items):

        distance = math.hypot(
            item.x - player.x,
            item.y - player.y
        )

        if (
            item.item_type == "bomb"
            and player.bombs >= player.max_bombs
        ):
            continue

        if distance <= nearest_distance:

            nearest_distance = distance
            nearest_index = index

    if nearest_index is None:

        set_message(
            game,
            "Hãy đến gần vật phẩm hoặc hòm tiếp tế hơn.",
            1.8
        )

        return

    item = items[nearest_index]

    if item.item_type == "bomb":

        player.bombs = min(
            player.max_bombs,
            player.bombs + 1
        )

        set_message(
            game,
            f"Đã nhặt bom! Hiện có {player.bombs}/{player.max_bombs} quả."
        )

    elif item.item_type in ("pistol", "rifle"):

        result = player.pickup_weapon(
            item.item_type
        )

        set_message(
            game,
            result
        )

    elif item.item_type == "sword":

        set_message(
            game,
            "Bạn đã có dao mặc định."
        )

    else:

        set_message(
            game,
            f"Không hỗ trợ vật phẩm: {item.item_type}.",
            1.8
        )

        return

    items.pop(nearest_index)


# ============================================================
# SINH ZOMBIE
# ============================================================
def spawn_zombies(game, amount):

    zombies = game["zombies"]

    if len(zombies) >= 45:
        return

    allowed = min(
        amount,
        45 - len(zombies)
    )

    for _ in range(allowed):

        side = random.randrange(4)

        if side == 0:
            x, y = random.randint(30, WIDTH - 30), 40

        elif side == 1:
            x, y = random.randint(30, WIDTH - 30), HEIGHT - 40

        elif side == 2:
            x, y = 40, random.randint(60, HEIGHT - 40)

        else:
            x, y = WIDTH - 40, random.randint(60, HEIGHT - 40)

        game["zombies"].append(
            Zombie(
                x,
                y,
                game["survival"].day
            )
        )


# ============================================================
# SINH BOSS - MÁU 500
# ============================================================
def start_boss(game):

    boss = Boss(
        WIDTH // 2,
        105,
        game["survival"].day
    )

    boss.max_health = 500
    boss.health = 500

    game["boss"] = boss

    set_message(
        game,
        game["survival"].region["boss_story"],
        5.0
    )


# ============================================================
# SINH ĐỒNG ĐỘI Ở VỊ TRÍ NGẪU NHIÊN
# ============================================================
def spawn_ally_candidate(game):

    player = game["player"]

    supply = game.get("supply_crate")
    ammo = game.get("ammo_crate")

    for _ in range(250):

        x, y = random_ground_position()

        # Không sinh quá gần người chơi.
        if math.hypot(
            x - player.x,
            y - player.y
        ) < 260:
            continue

        # Tránh hòm tiếp tế.
        if supply and math.hypot(
            x - supply["x"],
            y - supply["y"]
        ) < 130:
            continue

        # Tránh hòm đạn.
        if ammo and math.hypot(
            x - ammo["x"],
            y - ammo["y"]
        ) < 130:
            continue

        # Tránh sinh chồng lên vật phẩm.
        if any(
            math.hypot(x - item.x, y - item.y) < 65
            for item in game["items"]
        ):
            continue

        game["ally_candidate"] = Teammate(
            x,
            y,
            60.0
        )

        game["ally_recruit_progress"] = 0.0
        game["ally_nearby"] = False

        set_message(
            game,
            (
                "Một đồng đội đang ở đâu đó trên bản đồ. "
                "Hãy tìm và đứng yên cạnh họ 3 giây!"
            ),
            5.0
        )

        return

    # Vị trí dự phòng nếu không tìm được điểm trống.
    x = max(
        90,
        min(
            WIDTH - 90,
            player.x + random.choice((-300, 300))
        )
    )

    y = max(
        110,
        min(
            HEIGHT - 100,
            player.y + random.choice((-230, 230))
        )
    )

    game["ally_candidate"] = Teammate(
        x,
        y,
        60.0
    )

    game["ally_recruit_progress"] = 0.0
    game["ally_nearby"] = False

    set_message(
        game,
        "Đồng đội đã xuất hiện trên bản đồ! Hãy tìm họ.",
        4.0
    )


# ============================================================
# KHOẢNG CÁCH TỪ ĐIỂM ĐẾN ĐOẠN THẲNG
# ============================================================
def point_to_segment_distance(
    px,
    py,
    x1,
    y1,
    x2,
    y2
):

    dx = x2 - x1
    dy = y2 - y1

    length_sq = dx * dx + dy * dy

    if length_sq <= 1e-9:

        return math.hypot(
            px - x1,
            py - y1
        )

    t = (
        (px - x1) * dx
        + (py - y1) * dy
    ) / length_sq

    t = max(
        0.0,
        min(1.0, t)
    )

    closest_x = x1 + t * dx
    closest_y = y1 + t * dy

    return math.hypot(
        px - closest_x,
        py - closest_y
    )


# ============================================================
# CẬP NHẬT ĐẠN
# ============================================================
def update_projectiles(game, dt):

    targets = find_targets(game)

    alive_projectiles = []

    for projectile in game["projectiles"]:

        projectile.update(dt)

        hit = False

        for target in targets:

            if target.health <= 0:
                continue

            distance = point_to_segment_distance(
                target.x,
                target.y,
                projectile.prev_x,
                projectile.prev_y,
                projectile.x,
                projectile.y
            )

            hit_radius = (
                target.radius
                + projectile.radius
                + 4
            )

            if distance <= hit_radius:

                target.take_damage(
                    projectile.damage
                )

                hit = True
                break

        if hit:
            continue

        if (
            projectile.life > 0
            and -20 <= projectile.x <= WIDTH + 20
            and -20 <= projectile.y <= HEIGHT + 20
        ):

            alive_projectiles.append(
                projectile
            )

    game["projectiles"] = alive_projectiles


# ============================================================
# CẬP NHẬT BOM
# ============================================================
def update_bombs(game, dt):

    targets = find_targets(game)

    alive_bombs = []

    for bomb in game["bombs"]:

        bomb.update(dt)

        if bomb.detonated and not bomb.damage_applied:

            for target in targets:

                distance = math.hypot(
                    target.x - bomb.x,
                    target.y - bomb.y
                )

                if (
                    target.health > 0
                    and distance <= bomb.blast_radius + target.radius
                ):

                    target.take_damage(200)

            bomb.damage_applied = True

        if bomb.state != "done":
            alive_bombs.append(bomb)

    game["bombs"] = alive_bombs


# ============================================================
# CẬP NHẬT TOÀN BỘ GAME
# ============================================================
def update_game(game, dt, move_x, move_y):

    survival = game["survival"]
    player = game["player"]

    player.update(
        dt,
        move_x,
        move_y,
        WIDTH,
        HEIGHT
    )

    # --------------------------------------------------------
    # HỒI CHIÊU HÒM TIẾP TẾ VÀ HÒM ĐẠN
    # --------------------------------------------------------
    for crate_key in (
        "supply_crate",
        "ammo_crate"
    ):

        crate = game.get(crate_key)

        if crate is not None and crate["cooldown"] > 0:

            crate["cooldown"] = max(
                0.0,
                crate["cooldown"] - dt
            )

    # --------------------------------------------------------
    # HỒI KHIÊN PHÒNG THỦ
    # --------------------------------------------------------
    if getattr(player, "defense_cooldown", 0.0) > 0:

        player.defense_cooldown = max(
            0.0,
            player.defense_cooldown - dt
        )

        if player.defense_cooldown <= 0:
            player.defense_ready = True

    # --------------------------------------------------------
    # CẬP NHẬT THỜI GIAN SINH TỒN
    # --------------------------------------------------------
    events = survival.update(dt)

    if events["zombies"]:
        spawn_zombies(
            game,
            events["zombies"]
        )

    # --------------------------------------------------------
    # ĐỒNG ĐỘI XUẤT HIỆN NGẪU NHIÊN 15 GIÂY TRƯỚC BOSS
    # --------------------------------------------------------
    if (
        events["spawn_ally"]
        and game["teammate"] is None
        and game["ally_candidate"] is None
    ):

        spawn_ally_candidate(game)

    # Boss xuất hiện theo thời gian.
    if events["spawn_boss"]:
        start_boss(game)

    # --------------------------------------------------------
    # TUYỂN ĐỒNG ĐỘI
    #
    # Điều kiện:
    #   1. Đứng trong bán kính 90 pixel.
    #   2. Không di chuyển.
    #   3. Duy trì liên tục trong 3 giây.
    # --------------------------------------------------------
    candidate = game.get("ally_candidate")

    if candidate is not None and game["teammate"] is None:

        distance = math.hypot(
            candidate.x - player.x,
            candidate.y - player.y
        )

        game["ally_nearby"] = distance <= 90.0

        is_standing_still = (
            math.hypot(move_x, move_y) <= 0.05
        )

        if (
            game["ally_nearby"]
            and is_standing_still
        ):

            game["ally_recruit_progress"] += dt

        else:

            # Di chuyển hoặc rời xa sẽ reset thời gian.
            game["ally_recruit_progress"] = 0.0

        if game["ally_recruit_progress"] >= 3.0:

            # Chuyển đối tượng đang chờ thành đồng đội thực sự.
            game["teammate"] = candidate

            game["ally_candidate"] = None

            game["ally_recruit_progress"] = 0.0
            game["ally_nearby"] = False

            set_message(
                game,
                (
                    "ĐÃ TUYỂN ĐƯỢC ĐỒNG ĐỘI! "
                    "Họ sẽ hỗ trợ bạn trong 60 giây."
                ),
                4.0
            )

    # --------------------------------------------------------
    # SINH VẬT PHẨM NGẪU NHIÊN
    # --------------------------------------------------------
    game["item_spawn_timer"] -= dt

    if game["item_spawn_timer"] <= 0:

        if len(game["items"]) < 10:
            spawn_ground_item(game["items"])

        game["item_spawn_timer"] = random.uniform(
            17.0,
            25.0
        )

    # --------------------------------------------------------
    # TIẾP TẾ SÚNG MỚI KHI ĐÃ NHẶT HẾT SÚNG TRÊN BẢN ĐỒ
    # --------------------------------------------------------
    game["weapon_spawn_timer"] -= dt

    if game["weapon_spawn_timer"] <= 0:

        weapon_on_ground = any(
            item.item_type in ("pistol", "rifle")
            for item in game["items"]
        )

        if not weapon_on_ground:

            spawn_ground_item(
                game["items"],
                random.choice(("pistol", "rifle"))
            )

            set_message(
                game,
                "Vũ khí mới đã được tiếp tế trên bản đồ!",
                2.0
            )

        game["weapon_spawn_timer"] = 10.0

    # --------------------------------------------------------
    # CẬP NHẬT VẬT PHẨM
    # --------------------------------------------------------
    for item in game["items"]:
        item.update(dt)

    # --------------------------------------------------------
    # CẬP NHẬT ZOMBIE
    # --------------------------------------------------------
    for zombie in game["zombies"]:
        zombie.update(dt, player)

    game["zombies"] = [
        zombie
        for zombie in game["zombies"]
        if zombie.health > 0
    ]

    # --------------------------------------------------------
    # CẬP NHẬT BOSS
    # --------------------------------------------------------
    boss = game["boss"]

    if boss is not None and boss.health > 0:

        summon_count = boss.update(
            dt,
            player
        )

        if summon_count:
            spawn_zombies(
                game,
                summon_count
            )

    # --------------------------------------------------------
    # CẬP NHẬT ĐỒNG ĐỘI ĐÃ ĐƯỢC TUYỂN
    # --------------------------------------------------------
    teammate = game["teammate"]

    if teammate is not None:

        teammate.update(
            dt,
            find_targets(game),
            game["projectiles"]
        )

        if teammate.time_left <= 0:

            game["teammate"] = None

            set_message(
                game,
                "Đồng đội đã hết thời gian hỗ trợ.",
                2.0
            )

    # --------------------------------------------------------
    # CẬP NHẬT ĐẠN VÀ BOM
    # --------------------------------------------------------
    update_projectiles(game, dt)
    update_bombs(game, dt)

    game["message_timer"] = max(
        0.0,
        game["message_timer"] - dt
    )


# ============================================================
# XỬ LÝ CỬ CHỈ TAY PHẢI
# ============================================================
def handle_right_hand_gesture(
    game,
    gesture,
    previous_gesture,
    cooldowns,
    dt
):

    for key in cooldowns:

        cooldowns[key] = max(
            0.0,
            cooldowns[key] - dt
        )

    player = game["player"]

    # 5 NGÓN: PHÒNG THỦ.
    player.is_defending = (
        gesture == 5
    )

    # 0 NGÓN: TẤN CÔNG.
    if (
        gesture == 0
        and cooldowns["attack"] <= 0
    ):

        text = player.attack(
            find_targets(game),
            game["projectiles"]
        )

        set_message(
            game,
            text,
            1.0
        )

        cooldowns["attack"] = 0.48

    # 2 NGÓN: NHẶT VẬT PHẨM / DÙNG HÒM.
    elif (
        gesture == 2
        and cooldowns["pickup"] <= 0
    ):

        attempt_pickup(game)

        cooldowns["pickup"] = 0.40

    # LIKE: NÉM BOM.
    elif (
        gesture == "THUMBS_UP"
        and previous_gesture != "THUMBS_UP"
        and cooldowns["bomb"] <= 0
    ):

        text = player.throw_bomb(
            find_targets(game),
            game["bombs"]
        )

        set_message(
            game,
            text
        )

        cooldowns["bomb"] = 0.7

    return gesture


# ============================================================
# HUD
# ============================================================
def draw_hud(screen, game, hand_controller):

    survival = game["survival"]
    player = game["player"]
    region = survival.region

    top = pygame.Rect(
        24,
        22,
        540,
        105
    )

    draw_panel(
        screen,
        top,
        215
    )

    draw_text(
        screen,
        f"NGÀY {survival.day}/3 | {region['name']}",
        FONT_MED,
        WHITE,
        (top.x + 270, top.y + 22)
    )

    draw_text(
        screen,
        "MÁU",
        FONT_SMALL,
        WHITE,
        (top.x + 38, top.y + 61)
    )

    draw_health_bar(
        screen,
        top.x + 77,
        top.y + 52,
        260,
        17,
        player.health,
        player.max_health,
        (65, 205, 125)
    )

    draw_text(
        screen,
        f"{player.health}/{player.max_health}",
        FONT_SMALL,
        WHITE,
        (top.x + 405, top.y + 61)
    )

    draw_text(
        screen,
        f"Thời gian: {format_time(survival.time_left)}",
        FONT,
        GOLD,
        (top.x + 135, top.y + 89)
    )

    draw_text(
        screen,
        f"Zombie: {len(game['zombies'])}",
        FONT,
        WHITE,
        (top.x + 365, top.y + 89)
    )

    weapon_names = {
        "sword": "DAO",
        "pistol": "SÚNG LỤC",
        "rifle": "SÚNG TRƯỜNG"
    }

    weapon = player.current_weapon

    weapon_info = weapon_names.get(
        weapon,
        str(weapon).upper()
    )

    if weapon in player.ammo:
        weapon_info += f" | ĐẠN: {player.ammo[weapon]}"

    bottom = pygame.Rect(
        24,
        HEIGHT - 111,
        480,
        82
    )

    draw_panel(
        screen,
        bottom,
        220
    )

    draw_text(
        screen,
        f"VŨ KHÍ: {weapon_info}",
        FONT_MED,
        WHITE,
        (bottom.x + 240, bottom.y + 16)
    )

    draw_text(
        screen,
        f"BOM: {player.bombs}/2 | SÁT THƯƠNG BOM: 200",
        FONT,
        GOLD,
        (bottom.x + 240, bottom.y + 43)
    )

    draw_text(
        screen,
        f"ĐẠN DỰ TRỮ: {player.reserve_ammo}",
        FONT_SMALL,
        WHITE,
        (bottom.x + 240, bottom.y + 66)
    )

    # --------------------------------------------------------
    # THANH MÁU BOSS
    # --------------------------------------------------------
    boss = game["boss"]

    if boss is not None and boss.health > 0:

        boss_panel = pygame.Rect(
            WIDTH // 2 - 245,
            22,
            490,
            82
        )

        draw_panel(
            screen,
            boss_panel,
            225
        )

        draw_text(
            screen,
            boss.name,
            FONT_MED,
            (255, 225, 195),
            (boss_panel.centerx, boss_panel.y + 17)
        )

        draw_health_bar(
            screen,
            boss_panel.x + 22,
            boss_panel.y + 36,
            boss_panel.width - 44,
            14,
            boss.health,
            500,
            (210, 65, 55)
        )

        draw_text(
            screen,
            f"{int(boss.health)}/500 HP",
            FONT_SMALL,
            WHITE,
            (boss_panel.centerx, boss_panel.y + 65)
        )

    # --------------------------------------------------------
    # HIỂN THỊ CỬ CHỈ
    # --------------------------------------------------------
    if hand_controller.right_thumbs_up:

        gesture_text = "Tay phải: LIKE"

    elif hand_controller.right_fingers is None:

        gesture_text = "Tay phải: chưa thấy"

    else:

        gesture_text = (
            f"Tay phải: {hand_controller.right_fingers} ngón"
        )

    draw_text(
        screen,
        gesture_text,
        FONT_SMALL,
        WHITE,
        (WIDTH - 125, HEIGHT - 192)
    )

    # --------------------------------------------------------
    # HƯỚNG DẪN NHANH
    # --------------------------------------------------------
    hints = pygame.Rect(
        WIDTH - 275,
        22,
        250,
        160
    )

    draw_panel(
        screen,
        hints,
        205
    )

    hint_lines = [
        "TAY TRÁI: di chuyển",
        "Nắm đấm: tấn công",
        "2 ngón: nhặt / dùng hòm",
        "5 ngón: phòng thủ",
        "LIKE: ném bom",
        "Đứng yên cạnh đồng đội 3s",
    ]

    for index, line in enumerate(hint_lines):

        txt = FONT_SMALL.render(
            line,
            True,
            WHITE
        )

        screen.blit(
            txt,
            (
                hints.x + 12,
                hints.y + 8 + index * 23
            )
        )

    # --------------------------------------------------------
    # TRẠNG THÁI TUYỂN ĐỒNG ĐỘI
    # --------------------------------------------------------
    if game.get("ally_candidate") is not None:

        if game.get("ally_nearby"):

            progress_text = (
                f"TUYỂN ĐỒNG ĐỘI: "
                f"{min(3.0, game['ally_recruit_progress']):.1f}/3.0s"
            )

            progress_color = (145, 245, 180)

        else:

            progress_text = (
                "ĐỒNG ĐỘI: HÃY TÌM TRÊN BẢN ĐỒ"
            )

            progress_color = (255, 225, 145)

    elif game.get("teammate") is not None:

        progress_text = (
            f"ĐỒNG ĐỘI ĐANG HỖ TRỢ: "
            f"{int(game['teammate'].time_left)}s"
        )

        progress_color = (145, 245, 180)

    else:

        progress_text = (
            "ĐỒNG ĐỘI: XUẤT HIỆN TRƯỚC BOSS 15S"
        )

        progress_color = WHITE

    ally_panel = pygame.Rect(
        WIDTH // 2 - 230,
        HEIGHT - 58,
        460,
        30
    )

    draw_panel(
        screen,
        ally_panel,
        205
    )

    draw_text(
        screen,
        progress_text,
        FONT_SMALL,
        progress_color,
        ally_panel.center
    )

    # --------------------------------------------------------
    # THÔNG BÁO
    # --------------------------------------------------------
    if game["message_timer"] > 0:

        msg_rect = pygame.Rect(
            WIDTH // 2 - 345,
            HEIGHT - 150,
            690,
            40
        )

        draw_panel(
            screen,
            msg_rect,
            220
        )

        draw_text(
            screen,
            game["message"],
            FONT,
            WHITE,
            msg_rect.center
        )


# ============================================================
# MENU
# ============================================================
def draw_menu(screen, mouse_pos):

    screen.fill((16, 27, 39))

    for i in range(8):

        y = 100 + i * 85

        pygame.draw.line(
            screen,
            (24 + i * 2, 45 + i * 2, 61 + i * 2),
            (0, y),
            (WIDTH, y - 80),
            3
        )

    draw_text(
        screen,
        "SURVIVAL 72H",
        FONT_BIG,
        WHITE,
        (WIDTH // 2, 170),
        True
    )

    draw_text(
        screen,
        "3 NGÀY - 3 VÙNG ĐẤT - 3 CON BOSS",
        FONT_MED,
        GOLD,
        (WIDTH // 2, 225)
    )

    draw_text(
        screen,
        "Sống sót, thu thập vũ khí và tìm cách chấm dứt đại dịch zombie.",
        FONT,
        (210, 225, 235),
        (WIDTH // 2, 275)
    )

    start_rect = pygame.Rect(
        WIDTH // 2 - 145,
        370,
        290,
        58
    )

    help_rect = pygame.Rect(
        WIDTH // 2 - 145,
        450,
        290,
        58
    )

    quit_rect = pygame.Rect(
        WIDTH // 2 - 145,
        530,
        290,
        58
    )

    draw_button(
        screen,
        start_rect,
        "BẮT ĐẦU",
        mouse_pos
    )

    draw_button(
        screen,
        help_rect,
        "HƯỚNG DẪN CHƠI",
        mouse_pos
    )

    draw_button(
        screen,
        quit_rect,
        "THOÁT GAME",
        mouse_pos
    )

    draw_text(
        screen,
        "Điều khiển bằng hai tay qua camera",
        FONT_SMALL,
        (180, 200, 215),
        (WIDTH // 2, 650)
    )

    return start_rect, help_rect, quit_rect


# ============================================================
# HƯỚNG DẪN
# ============================================================
def draw_instructions(screen, mouse_pos):

    screen.fill((17, 28, 40))

    panel = pygame.Rect(
        150,
        70,
        980,
        640
    )

    draw_panel(
        screen,
        panel,
        235
    )

    draw_text(
        screen,
        "HƯỚNG DẪN CHƠI",
        FONT_TITLE,
        WHITE,
        (WIDTH // 2, 112)
    )

    lines = [
        (
            "MỤC TIÊU",
            "Vượt qua 3 ngày, mỗi ngày 2 phút. Cuối mỗi ngày phải đánh bại một con boss."
        ),
        (
            "TAY TRÁI",
            "Đưa ngón trỏ trong nửa trái camera theo hướng muốn di chuyển."
        ),
        (
            "TAY PHẢI - NẮM ĐẤM",
            "Tấn công. Dao 50 sát thương, súng lục 60, súng trường 80."
        ),
        (
            "TAY PHẢI - 2 NGÓN",
            "Đến gần vật phẩm hoặc hòm tiếp tế rồi giơ 2 ngón tay để dùng."
        ),
        (
            "TAY PHẢI - 5 NGÓN",
            "Phòng thủ: chặn một đòn zombie, sau đó hồi lại sau 10 giây."
        ),
        (
            "TAY PHẢI - LIKE",
            "Giơ ngón cái lên, co các ngón còn lại để ném bom."
        ),
        (
            "VŨ KHÍ",
            "Súng lục 30 viên; súng trường 60 viên. Đạn dự trữ tự nạp khi hết băng."
        ),
        (
            "HÒM TIẾP TẾ",
            "Hồi tối đa 60 máu và thêm 30 đạn; hồi sau 10 giây."
        ),
        (
            "HÒM ĐẠN",
            "Nhận 60 viên đạn; hòm hồi lại sau 15 giây."
        ),
        (
            "BOSS",
            "Boss có 500 máu và các chiêu dậm đất, lao tới, triệu hồi zombie."
        ),
        (
            "ĐỒNG ĐỘI",
            "Tìm đồng đội, đến gần và đứng yên 3 giây để tuyển; hỗ trợ 60 giây."
        ),
        (
            "3 VÙNG ĐẤT",
            "Ngày 1: Băng tuyết. Ngày 2: Đồng bằng. Ngày 3: Núi lửa."
        ),
    ]

    y = 160

    for heading, detail in lines:

        head = FONT.render(
            heading,
            True,
            GOLD
        )

        body = FONT.render(
            detail,
            True,
            WHITE
        )

        screen.blit(
            head,
            (205, y)
        )

        screen.blit(
            body,
            (430, y)
        )

        y += 42

    back_rect = pygame.Rect(
        WIDTH // 2 - 135,
        650,
        270,
        48
    )

    draw_button(
        screen,
        back_rect,
        "QUAY LẠI",
        mouse_pos
    )

    return back_rect


# ============================================================
# GIỚI THIỆU TỪNG NGÀY
# ============================================================
def draw_story(screen, day, mouse_pos):

    screen.fill((14, 24, 35))

    region = REGIONS[day]

    colors = {
        1: (135, 205, 225),
        2: (145, 190, 110),
        3: (230, 115, 65)
    }

    pygame.draw.circle(
        screen,
        colors[day],
        (WIDTH // 2, 210),
        92
    )

    pygame.draw.circle(
        screen,
        (20, 30, 38),
        (WIDTH // 2, 210),
        92,
        5
    )

    draw_text(
        screen,
        f"NGÀY {day}/3",
        FONT_TITLE,
        WHITE,
        (WIDTH // 2, 345)
    )

    draw_text(
        screen,
        region["name"],
        FONT_BIG,
        colors[day],
        (WIDTH // 2, 405)
    )

    draw_text(
        screen,
        region["subtitle"],
        FONT_MED,
        WHITE,
        (WIDTH // 2, 455)
    )

    panel = pygame.Rect(
        205,
        500,
        870,
        105
    )

    draw_panel(
        screen,
        panel,
        225
    )

    words = region["story"].split()

    lines = []
    current = ""

    for word in words:

        attempt = (
            current + " " + word
        ).strip()

        if FONT.size(attempt)[0] > panel.width - 40:

            if current:
                lines.append(current)

            current = word

        else:

            current = attempt

    if current:
        lines.append(current)

    for index, line in enumerate(lines[:3]):

        draw_text(
            screen,
            line,
            FONT,
            WHITE,
            (
                panel.centerx,
                panel.y + 28 + index * 25
            )
        )

    button = pygame.Rect(
        WIDTH // 2 - 145,
        660,
        290,
        55
    )

    draw_button(
        screen,
        button,
        "VÀO CHIẾN TRƯỜNG",
        mouse_pos
    )

    return button


# ============================================================
# GAME OVER / VICTORY
# ============================================================
def draw_end_screen(
    screen,
    mouse_pos,
    victory=False
):

    screen.fill((12, 20, 30))

    if victory:

        headline = "BẠN ĐÃ SỐNG SÓT 72H!"

        subline = (
            "HỎA NGỤC CHỦ đã bị đánh bại. "
            "Thế giới có cơ hội hồi sinh."
        )

        color = (115, 225, 165)

    else:

        headline = "GAME OVER"
        subline = "Bạn đã thất bại. Hãy thử lại!"

        color = (235, 100, 85)

    draw_text(
        screen,
        headline,
        FONT_BIG,
        color,
        (WIDTH // 2, 300),
        True
    )

    draw_text(
        screen,
        subline,
        FONT,
        WHITE,
        (WIDTH // 2, 370)
    )

    play_rect = pygame.Rect(
        WIDTH // 2 - 155,
        455,
        310,
        60
    )

    menu_rect = pygame.Rect(
        WIDTH // 2 - 155,
        540,
        310,
        60
    )

    draw_button(
        screen,
        play_rect,
        "CHƠI LẠI",
        mouse_pos
    )

    draw_button(
        screen,
        menu_rect,
        "VỀ TRANG CHỦ",
        mouse_pos
    )

    return play_rect, menu_rect


# ============================================================
# VẼ TOÀN BỘ GAME
# ============================================================
def draw_game(screen, game, hand_controller):

    survival = game["survival"]

    draw_environment(
        screen,
        survival.day,
        survival.elapsed
    )

    # Hòm tiếp tế.
    if game.get("supply_crate") is not None:

        draw_supply_crate(
            screen,
            game["supply_crate"],
            FONT_SMALL
        )

    # Hòm đạn.
    if game.get("ammo_crate") is not None:

        draw_ammo_crate(
            screen,
            game["ammo_crate"],
            FONT_SMALL
        )

    # Vật phẩm.
    for item in game["items"]:
        item.draw(screen, FONT_SMALL)

    # Bom.
    for bomb in game["bombs"]:
        bomb.draw(screen)

    # Zombie.
    for zombie in game["zombies"]:
        zombie.draw(screen, FONT_SMALL)

    # Boss.
    if (
        game["boss"] is not None
        and game["boss"].health > 0
    ):
        game["boss"].draw(screen, FONT)

    # Đạn.
    for projectile in game["projectiles"]:
        projectile.draw(screen)

    # Đồng đội chưa được tuyển.
    if game.get("ally_candidate") is not None:

        draw_ally_candidate(
            screen,
            game["ally_candidate"],
            game["ally_recruit_progress"],
            game["ally_nearby"]
        )

    # Đồng đội đã được tuyển.
    if game["teammate"] is not None:
        game["teammate"].draw(screen)

    # Người chơi.
    game["player"].draw(screen)

    draw_hud(
        screen,
        game,
        hand_controller
    )

    hand_controller.draw_preview(screen)


# ============================================================
# VÒNG LẶP CHÍNH
# ============================================================
def main():

    hand_controller = HandController()

    state = "menu"
    game = None
    story_day = 1

    previous_gesture = None

    gesture_cooldowns = {
        "attack": 0.0,
        "pickup": 0.0,
        "bomb": 0.0
    }

    running = True

    try:

        while running:

            dt = min(
                CLOCK.tick(FPS) / 1000.0,
                0.05
            )

            mouse_pos = pygame.mouse.get_pos()

            hand_controller.update()

            for event in pygame.event.get():

                if event.type == pygame.QUIT:

                    running = False

                elif event.type == pygame.KEYDOWN:

                    if event.key == pygame.K_ESCAPE:

                        if state in (
                            "playing",
                            "instructions",
                            "story"
                        ):

                            state = "menu"

                        else:

                            running = False

                elif (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 1
                ):

                    # MENU.
                    if state == "menu":

                        start_rect = pygame.Rect(
                            WIDTH // 2 - 145,
                            370,
                            290,
                            58
                        )

                        help_rect = pygame.Rect(
                            WIDTH // 2 - 145,
                            450,
                            290,
                            58
                        )

                        quit_rect = pygame.Rect(
                            WIDTH // 2 - 145,
                            530,
                            290,
                            58
                        )

                        if start_rect.collidepoint(event.pos):

                            game = create_game()

                            story_day = 1
                            state = "story"

                            previous_gesture = None

                            gesture_cooldowns = {
                                key: 0.0
                                for key in gesture_cooldowns
                            }

                        elif help_rect.collidepoint(event.pos):

                            state = "instructions"

                        elif quit_rect.collidepoint(event.pos):

                            running = False

                    # HƯỚNG DẪN.
                    elif state == "instructions":

                        back_rect = pygame.Rect(
                            WIDTH // 2 - 135,
                            650,
                            270,
                            48
                        )

                        if back_rect.collidepoint(event.pos):
                            state = "menu"

                    # GIỚI THIỆU NGÀY.
                    elif state == "story":

                        button = pygame.Rect(
                            WIDTH // 2 - 145,
                            660,
                            290,
                            55
                        )

                        if button.collidepoint(event.pos):
                            state = "playing"

                    # GAME OVER / VICTORY.
                    elif state in (
                        "gameover",
                        "victory"
                    ):

                        play_rect = pygame.Rect(
                            WIDTH // 2 - 155,
                            455,
                            310,
                            60
                        )

                        menu_rect = pygame.Rect(
                            WIDTH // 2 - 155,
                            540,
                            310,
                            60
                        )

                        if play_rect.collidepoint(event.pos):

                            game = create_game()

                            story_day = 1
                            state = "story"

                            previous_gesture = None

                            gesture_cooldowns = {
                                key: 0.0
                                for key in gesture_cooldowns
                            }

                        elif menu_rect.collidepoint(event.pos):

                            state = "menu"

            # ------------------------------------------------
            # CẬP NHẬT TRẬN ĐẤU
            # ------------------------------------------------
            if state == "playing" and game is not None:

                # Di chuyển hoàn toàn bằng tay trái.
                move_x, move_y = (
                    hand_controller.movement_vector()
                )

                if not hand_controller.available:
                    move_x, move_y = 0.0, 0.0

                # Nhận diện cử chỉ tay phải.
                current_gesture = None

                if hand_controller.available:

                    if hand_controller.right_thumbs_up:

                        current_gesture = "THUMBS_UP"

                    else:

                        current_gesture = (
                            hand_controller.right_fingers
                        )

                if current_gesture is not None:

                    previous_gesture = handle_right_hand_gesture(
                        game,
                        current_gesture,
                        previous_gesture,
                        gesture_cooldowns,
                        dt
                    )

                else:

                    previous_gesture = None

                    game["player"].is_defending = False

                    for key in gesture_cooldowns:

                        gesture_cooldowns[key] = max(
                            0.0,
                            gesture_cooldowns[key] - dt
                        )

                update_game(
                    game,
                    dt,
                    move_x,
                    move_y
                )

                # Kiểm tra người chơi thất bại.
                if game["player"].health <= 0:

                    state = "gameover"

                # Kiểm tra boss.
                boss = game["boss"]

                if (
                    boss is not None
                    and boss.health <= 0
                ):

                    result = game["survival"].boss_defeated()

                    game["boss"] = None

                    game["zombies"].clear()
                    game["projectiles"].clear()
                    game["bombs"].clear()

                    if result == "won":

                        state = "victory"

                    else:

                        story_day = game["survival"].day

                        game["player"].x = WIDTH // 2
                        game["player"].y = HEIGHT // 2
                        game["player"].invulnerable = 2.0

                        # Tạo lại hai hòm ở vị trí mới.
                        game["supply_crate"] = create_supply_crate(
                            game["player"],
                            game["items"]
                        )

                        game["ammo_crate"] = create_ammo_crate(
                            game["player"],
                            game["items"],
                            game["supply_crate"]
                        )

                        # Xóa đồng đội chờ tuyển của bản đồ cũ.
                        game["ally_candidate"] = None
                        game["ally_recruit_progress"] = 0.0
                        game["ally_nearby"] = False

                        game["weapon_spawn_timer"] = 10.0

                        set_message(
                            game,
                            "Bản đồ mới! Hòm tiếp tế và hòm đạn đã đổi vị trí.",
                            3.0
                        )

                        state = "story"

            # ------------------------------------------------
            # VẼ GIAO DIỆN
            # ------------------------------------------------
            if state == "menu":

                draw_menu(
                    SCREEN,
                    mouse_pos
                )

                hand_controller.draw_preview(SCREEN)

            elif state == "instructions":

                draw_instructions(
                    SCREEN,
                    mouse_pos
                )

            elif state == "story":

                draw_story(
                    SCREEN,
                    story_day,
                    mouse_pos
                )

            elif state == "playing" and game is not None:

                draw_game(
                    SCREEN,
                    game,
                    hand_controller
                )

                if not hand_controller.available:

                    warning = pygame.Rect(
                        WIDTH // 2 - 230,
                        160,
                        460,
                        48
                    )

                    draw_panel(
                        SCREEN,
                        warning,
                        225
                    )

                    draw_text(
                        SCREEN,
                        "KHÔNG CÓ CAMERA - KIỂM TRA WEBCAM / MEDIAPIPE",
                        FONT_SMALL,
                        (255, 220, 150),
                        warning.center
                    )

            elif state == "gameover":

                draw_end_screen(
                    SCREEN,
                    mouse_pos,
                    victory=False
                )

            elif state == "victory":

                draw_end_screen(
                    SCREEN,
                    mouse_pos,
                    victory=True
                )

            pygame.display.flip()

    finally:

        hand_controller.close()

        pygame.quit()


if __name__ == "__main__":
    main()
