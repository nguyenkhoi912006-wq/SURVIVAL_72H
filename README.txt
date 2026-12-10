SURVIVAL 72H - HUONG DAN CAI DAT VA CHAY

1. Cai Python
   Nen dung Python 3.10 hoac 3.11 de de cai dat cac thu vien MediaPipe.

2. Mo CMD tai thu muc game72h va cai thu vien:
   py -m pip install -r requirements.txt

   Hoac cai truc tiep:
   py -m pip install pygame opencv-python mediapipe

3. Chay game:
   py main.py

4. Dieu khien bang hai tay:
   - Tay trai: dua tay khoi tam khung hinh camera de di chuyen len/xuong/trai/phai.
   - Tay phai nam dam (0 ngon): tan cong.
   - Tay phai xoe 5 ngon: nhat vat pham khi dung gan.
   - Tay phai 2 ngon: doi vu khi da nhat.
   - Tay phai 3 ngon: nem bom (toi da mang 2 qua).

5. Dieu khien du phong neu camera/MediaPipe chua hoat dong:
   - WASD: di chuyen.
   - SPACE: tan cong.
   - E: nhat do.
   - Q: doi vu khi.
   - B: nem bom.

LUU Y
- Nguoi choi bat dau voi kiem.
- Sung luc co 30 vien, sung truong co 60 vien.
- Kiem gay 100 sat thuong, sung luc 60, sung truong 80, bom 200.
- Nguoi choi va zombie co 200 mau; boss co 500 mau.
- Moi ngay dai 5 phut; het 5 phut boss cua vung se xuat hien.
- Co 3 ngay: bang tuyet, dong bang, nui lua.
- Dong doi xuat hien mot lan ngau nhien trong moi ngay va ho tro trong 60 giay.

Cac file:
- main.py: menu, giao dien, camera, dieu khien va vong lap game.
- player.py: nguoi choi, vu khi, mau va bom mang theo.
- zombie.py: zombie, boss va dong doi.
- weapons.py: dan, bom duoc nem va vat pham tren mat dat.
- survival.py: 3 ngay, 3 vung va bo dem 5 phut.
