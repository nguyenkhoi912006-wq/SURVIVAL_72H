import random


REGIONS = {
    1: {
        "name": "VÙNG BĂNG TUYẾT",
        "subtitle": "Miền Bắc đóng băng",
        "story": (
            "Năm 2094, một tín hiệu cầu cứu phát ra từ trạm nghiên cứu nằm sâu trong vùng cực. "
            "Bạn đến nơi và phát hiện cả khu vực đã bị bao phủ bởi một sinh vật lạ. "
            "Hãy sống sót qua ngày đầu tiên và đánh bại BĂNG VƯƠNG để mở đường thoát thân."
        ),
        "boss_story": "BĂNG VƯƠNG đã xuất hiện. Hãy né vòng cảnh báo khi nó chuẩn bị dậm đất!",
    },
    2: {
        "name": "VÙNG ĐỒNG BẰNG",
        "subtitle": "Cánh đồng bị bỏ hoang",
        "story": (
            "Rời khỏi bão tuyết, bạn tiến vào đồng bằng để tìm nguồn phát tín hiệu. "
            "Những cánh đồng từng xanh tươi nay đã bị zombie chiếm giữ. "
            "Sống sót thêm một ngày và hạ MỘC THÚ VƯƠNG đang canh giữ con đường phía trước."
        ),
        "boss_story": "MỘC THÚ VƯƠNG đã xuất hiện. Cẩn thận cú lao nhanh và đợt triệu hồi zombie!",
    },
    3: {
        "name": "VÙNG NÚI LỬA",
        "subtitle": "Miệng núi lửa cuối cùng",
        "story": (
            "Tín hiệu cuối cùng dẫn bạn đến chân một ngọn núi lửa đang phun trào. "
            "Đây là nơi bắt nguồn của dịch bệnh. Hãy sống sót đến hết ngày thứ ba, "
            "đánh bại HỎA NGỤC CHỦ và chấm dứt thảm họa 72H."
        ),
        "boss_story": "HỎA NGỤC CHỦ đã thức tỉnh. Đây là trận chiến cuối cùng!",
    },
}


class Survival:
    def __init__(self):
        self.day_duration = 120.0  # 2 phút cho mỗi ngày.
        self.reset()

    def reset(self):
        self.day = 1
        self.elapsed = 0.0
        self.phase = "survival"
        self.zombie_spawn_timer = 0.0
        self.boss_spawned = False
        self.ally_spawned = False
        # Đồng đội xuất hiện 15 giây trước khi boss xuất hiện.
        self.ally_spawn_at = max(0.0, self.day_duration - 15.0)

    @property
    def region(self):
        return REGIONS[self.day]

    @property
    def time_left(self):
        if self.phase != "survival":
            return 0.0
        return max(0.0, self.day_duration - self.elapsed)

    def update(self, dt):
        """Trả về số zombie cần sinh và cờ triệu hồi đồng đội/boss."""
        result = {"zombies": 0, "spawn_boss": False, "spawn_ally": False}
        if self.phase != "survival":
            return result

        self.elapsed += dt
        self.zombie_spawn_timer += dt

        while self.zombie_spawn_timer >= 5.0:
            self.zombie_spawn_timer -= 5.0
            result["zombies"] += 5

        if not self.ally_spawned and self.elapsed >= self.ally_spawn_at:
            self.ally_spawned = True
            result["spawn_ally"] = True

        if self.elapsed >= self.day_duration:
            self.elapsed = self.day_duration
            self.phase = "boss"
            if not self.boss_spawned:
                self.boss_spawned = True
                result["spawn_boss"] = True

        return result

    def boss_defeated(self):
        if self.day >= 3:
            self.phase = "won"
            return "won"

        self.day += 1
        self.elapsed = 0.0
        self.phase = "survival"
        self.zombie_spawn_timer = 0.0
        self.boss_spawned = False
        self.ally_spawned = False
        # Đồng đội xuất hiện 15 giây trước khi boss xuất hiện.
        self.ally_spawn_at = max(0.0, self.day_duration - 15.0)
        return "next_day"
