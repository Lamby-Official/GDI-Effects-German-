import ctypes
import math
import os
import random
import tempfile
import threading
import time
import wave
import winsound
from dataclasses import dataclass

import win32api
import win32con
import win32gui

# --- Bytebeat-Konfiguration ---
RATE = 8000            # Abtastrate in Hz (klassisch für Bytebeat)
PHASE = 9              # Sekunden pro Formel
SOUND_SECONDS = 36     # Gesamtlänge der WAV (4 Formeln x 9 s), läuft danach in Schleife
TARGET_FPS = 48
FRAME_DELAY = 1.0 / TARGET_FPS

formeln = [
    lambda t: t * (t >> 5 | t >> 8) >> (t >> 16),
    lambda t: t * ((t >> 12 | t >> 8) & 63 & t >> 4),
    lambda t: (t * 5 & t >> 7) | (t * 3 & t >> 10),
    lambda t: int(t * (1 + (t >> 10 & 7)) * 0.5) ^ (t >> 6),
]

stop_event = threading.Event()
pause_event = threading.Event()
_f8_was_down = False
_f9_was_down = False


@dataclass
class AudioTelemetry:
    """Vorberechnete Audio-Energie pro Frame (0.0..1.0), Beat-Spike und aktueller Formel-Index."""
    energy: list[float]
    sub_bass: list[float]
    spike: list[float]
    formula_idx: list[int]
    fps: int = 60


@dataclass
class Shockwave:
    x: float
    y: float
    radius: float
    max_radius: float
    hue: float
    width: int


@dataclass
class Spark:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    hue: float
    size: int


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", ctypes.c_uint32),
        ("biWidth", ctypes.c_int32),
        ("biHeight", ctypes.c_int32),
        ("biPlanes", ctypes.c_uint16),
        ("biBitCount", ctypes.c_uint16),
        ("biCompression", ctypes.c_uint32),
        ("biSizeImage", ctypes.c_uint32),
        ("biXPelsPerMeter", ctypes.c_int32),
        ("biYPelsPerMeter", ctypes.c_int32),
        ("biClrUsed", ctypes.c_uint32),
        ("biClrImportant", ctypes.c_uint32),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", BITMAPINFOHEADER),
        ("bmiColors", ctypes.c_uint32 * 3),
    ]


def enable_dpi_awareness():
    """Verhindert abgeschnittene Ränder bei Windows-Skalierung."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def show_warning_dialog() -> bool:
    """Bestätigungsdialog vor dem Start."""
    text = (
        "EPILEPSIE- & AUDIO-WARNUNG\n\n"
        "Audio-reaktive GDI-Demo mit Bytebeat-Sound (harmlos, KEINE Malware).\n\n"
        "• ESC = Sofort beenden\n"
        "• F8  = Pause / Weiter\n"
        "• F9  = Snapshot in %TEMP%\n\n"
        "Starten?"
    )
    res = win32gui.MessageBox(
        0,
        text,
        "Bytebeat Audio-Reactive GDI",
        win32con.MB_YESNO | win32con.MB_ICONWARNING | win32con.MB_DEFBUTTON2,
    )
    return res == win32con.IDYES


def is_paused() -> bool:
    return pause_event.is_set()


def poll_hotkeys(mem_dc=None, w: int = 0, h: int = 0):
    """Prüft ESC (Beenden), F8 (Pause/Weiter) und F9 (Snapshot)."""
    global _f8_was_down, _f9_was_down

    if win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8000:
        stop_event.set()
        return

    f8_down = bool(win32api.GetAsyncKeyState(win32con.VK_F8) & 0x8000)
    if f8_down and not _f8_was_down:
        if pause_event.is_set():
            pause_event.clear()
        else:
            pause_event.set()
    _f8_was_down = f8_down

    f9_down = bool(win32api.GetAsyncKeyState(win32con.VK_F9) & 0x8000)
    if f9_down and not _f9_was_down and mem_dc and w > 0 and h > 0:
        save_bmp_snapshot(mem_dc, w, h)
    _f9_was_down = f9_down


def save_bmp_snapshot(mem_dc, w: int, h: int):
    """Speichert einen 24-Bit-BMP-Snapshot ohne störendes HUD."""
    out_path = os.path.join(
        tempfile.gettempdir(),
        f"bytebeat_reactive_{int(time.time())}.bmp",
    )
    snap_dc = win32gui.CreateCompatibleDC(mem_dc)
    snap_bmp = win32gui.CreateCompatibleBitmap(mem_dc, w, h)
    old_bmp = win32gui.SelectObject(snap_dc, snap_bmp)
    win32gui.BitBlt(snap_dc, 0, 0, w, h, mem_dc, 0, 0, win32con.SRCCOPY)

    bmi = BITMAPINFO()
    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 24
    bmi.bmiHeader.biCompression = win32con.BI_RGB

    row_bytes = ((w * 3 + 3) // 4) * 4
    buf = ctypes.create_string_buffer(row_bytes * h)
    got = ctypes.windll.gdi32.GetDIBits(
        int(snap_dc),
        int(snap_bmp),
        0,
        h,
        buf,
        ctypes.byref(bmi),
        win32con.DIB_RGB_COLORS,
    )
    win32gui.SelectObject(snap_dc, old_bmp)
    win32gui.DeleteObject(snap_bmp)
    win32gui.DeleteDC(snap_dc)

    if got:
        offset = 14 + ctypes.sizeof(BITMAPINFOHEADER)
        file_size = offset + len(buf)
        with open(out_path, "wb") as f:
            f.write(b"BM")
            f.write(file_size.to_bytes(4, "little"))
            f.write((0).to_bytes(4, "little"))
            f.write(offset.to_bytes(4, "little"))
            f.write(bytes(bmi.bmiHeader))
            f.write(buf.raw)


def bytebeat_with_telemetry(seconds, formulas) -> tuple[str, AudioTelemetry]:
    """Erzeugt WAV in %TEMP% und berechnet dazu eine Audio-Hüllkurve für die Effekte."""
    samples = bytearray()
    total = RATE * seconds
    telemetry_fps = 60
    win_size = max(1, RATE // telemetry_fps)

    energy = []
    sub_bass = []
    spike = []
    formula_idx = []

    acc_sq = 0.0
    acc_low = 0.0
    prev_val = 128
    prev_energy = 0.0
    count = 0

    for t in range(total):
        f_idx = (t // (RATE * PHASE)) % len(formulas)
        try:
            raw = int(formulas[f_idx](t)) & 255
        except Exception:
            raw = 0
        samples.append(raw)

        centered = (raw - 128) / 128.0
        acc_sq += centered * centered
        # Grober Tiefpass für Bass-Wahrnehmung
        acc_low = acc_low * 0.96 + abs(centered) * 0.04
        diff = abs(raw - prev_val) / 255.0
        prev_val = raw
        count += 1

        if count >= win_size:
            rms = min(1.0, math.sqrt(acc_sq / count) * 1.65)
            low = min(1.0, acc_low * 2.2)
            spk = min(1.0, max(0.0, (rms - prev_energy) * 3.2 + diff * 0.35))
            energy.append(rms)
            sub_bass.append(low)
            spike.append(spk)
            formula_idx.append(f_idx)
            prev_energy = rms * 0.7 + prev_energy * 0.3
            acc_sq = 0.0
            count = 0

    pfad = os.path.join(tempfile.gettempdir(), "bytebeat_demo.wav")
    with wave.open(pfad, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(1)
        wf.setframerate(RATE)
        wf.writeframes(bytes(samples))

    telem = AudioTelemetry(
        energy=energy,
        sub_bass=sub_bass,
        spike=spike,
        formula_idx=formula_idx,
        fps=telemetry_fps,
    )
    return pfad, telem


def hsv_to_rgb(h: float, s: float = 1.0, v: float = 1.0) -> tuple[int, int, int]:
    i = int(h * 6.0)
    f = (h * 6.0) - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    i %= 6
    mapping = [
        (v, t, p),
        (q, v, p),
        (p, v, t),
        (p, q, v),
        (t, p, v),
        (v, p, q),
    ]
    r, g, b = mapping[i]
    return int(r * 255), int(g * 255), int(b * 255)


def hsv_to_colorref(h: float, s: float = 1.0, v: float = 1.0) -> int:
    r, g, b = hsv_to_rgb(h, s, v)
    return win32api.RGB(r, g, b)


def clear_screen():
    win32gui.InvalidateRect(None, None, True)


class ReactiveEngine:
    """Audio-reaktive GDI-Effekte ohne HUD-Leiste."""

    def __init__(self, w: int, h: int, telem: AudioTelemetry):
        self.w = w
        self.h = h
        self.cx = w // 2
        self.cy = h // 2
        self.telem = telem
        self.waves: list[Shockwave] = []
        self.sparks: list[Spark] = []
        self.last_formula = -1

        # Kompaktes DIB-Feld für Formel 2 (Plasma-Feedback)
        self.pw = max(64, min(180, w // 10))
        self.ph = max(48, min(130, h // 10))
        self.bmi = BITMAPINFO()
        self.bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        self.bmi.bmiHeader.biWidth = self.pw
        self.bmi.bmiHeader.biHeight = -self.ph
        self.bmi.bmiHeader.biPlanes = 1
        self.bmi.bmiHeader.biBitCount = 24
        self.bmi.bmiHeader.biCompression = win32con.BI_RGB
        self.stride = ((self.pw * 3 + 3) // 4) * 4
        self.buf = bytearray(self.stride * self.ph)

    def sample_audio(self, elapsed: float) -> tuple[float, float, float, int]:
        t_loop = elapsed % SOUND_SECONDS
        idx = int(t_loop * self.telem.fps) % max(1, len(self.telem.energy))
        return (
            self.telem.energy[idx],
            self.telem.sub_bass[idx],
            self.telem.spike[idx],
            self.telem.formula_idx[idx],
        )

    def trigger_drop(self, hue: float, strength: float):
        max_r = math.hypot(self.cx, self.cy) * (0.45 + 0.55 * strength)
        self.waves.append(
            Shockwave(
                x=float(self.cx),
                y=float(self.cy),
                radius=20.0,
                max_radius=max_r,
                hue=hue,
                width=max(3, int(4 + strength * 12)),
            )
        )
        for _ in range(int(14 + strength * 24)):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(5.0, 18.0 + strength * 14.0)
            life = random.uniform(0.35, 0.95)
            self.sparks.append(
                Spark(
                    x=float(self.cx),
                    y=float(self.cy),
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    life=life,
                    max_life=life,
                    hue=(hue + random.uniform(-0.12, 0.12)) % 1.0,
                    size=random.randint(3, 8),
                )
            )

    def draw_waves_and_sparks(self, dc, dt: float):
        old_b = win32gui.SelectObject(dc, win32gui.GetStockObject(win32con.NULL_BRUSH))
        next_waves: list[Shockwave] = []
        for sw in self.waves:
            sw.radius += 28.0 + sw.max_radius * 0.045
            if sw.radius < sw.max_radius:
                next_waves.append(sw)
                pen = win32gui.CreatePen(
                    win32con.PS_SOLID, sw.width, hsv_to_colorref(sw.hue, 0.95, 1.0)
                )
                old_p = win32gui.SelectObject(dc, pen)
                r = int(sw.radius)
                win32gui.Ellipse(
                    dc, int(sw.x - r), int(sw.y - r), int(sw.x + r), int(sw.y + r)
                )
                win32gui.SelectObject(dc, old_p)
                win32gui.DeleteObject(pen)
        self.waves = next_waves
        win32gui.SelectObject(dc, old_b)

        next_sparks: list[Spark] = []
        for sp in self.sparks:
            sp.life -= dt
            if sp.life <= 0:
                continue
            sp.x += sp.vx
            sp.y += sp.vy
            sp.vx *= 0.96
            sp.vy = sp.vy * 0.96 + 0.35
            next_sparks.append(sp)
            fade = max(0.25, sp.life / sp.max_life)
            brush = win32gui.CreateSolidBrush(hsv_to_colorref(sp.hue, 0.9, fade))
            rad = int(sp.size * fade) + 1
            win32gui.FillRect(
                dc,
                (int(sp.x - rad), int(sp.y - rad), int(sp.x + rad), int(sp.y + rad)),
                brush,
            )
            win32gui.DeleteObject(brush)
        self.sparks = next_sparks

    def formula_0_orbit_equalizer(self, dc, frame: int, elapsed: float, energy: float, bass: float):
        """Formel 1: Radiale Audio-Spikes + Lissajous-Stift über den Desktop."""
        hue = (elapsed * 0.16) % 1.0
        bars = 48
        base_r = 90 + bass * 130
        for i in range(bars):
            ang = (math.tau * i / bars) + elapsed * 0.55
            mod = 0.4 + 0.6 * abs(math.sin(elapsed * 7.0 + i * 0.45))
            r_out = base_r + energy * mod * 240
            x1 = int(self.cx + math.cos(ang) * base_r)
            y1 = int(self.cy + math.sin(ang) * base_r)
            x2 = int(self.cx + math.cos(ang) * r_out)
            y2 = int(self.cy + math.sin(ang) * r_out)
            pen = win32gui.CreatePen(
                win32con.PS_SOLID, max(2, int(2 + energy * 6)),
                hsv_to_colorref((hue + i / bars) % 1.0),
            )
            old_p = win32gui.SelectObject(dc, pen)
            win32gui.MoveToEx(dc, x1, y1)
            win32gui.LineTo(dc, x2, y2)
            win32gui.SelectObject(dc, old_p)
            win32gui.DeleteObject(pen)

        # Freihand-ähnliche Spur
        prev = None
        for k in range(24):
            a = frame * 0.08 + k * 0.22
            px = int(self.cx + math.cos(a * 1.5) * (self.w * 0.34))
            py = int(self.cy + math.sin(a * 2.0) * (self.h * 0.30))
            if prev:
                pen = win32gui.CreatePen(win32con.PS_SOLID, 4, hsv_to_colorref((hue + k * 0.03) % 1.0))
                old_p = win32gui.SelectObject(dc, pen)
                win32gui.MoveToEx(dc, prev[0], prev[1])
                win32gui.LineTo(dc, px, py)
                win32gui.SelectObject(dc, old_p)
                win32gui.DeleteObject(pen)
            prev = (px, py)

    def formula_1_plasma_pulse(self, dc, elapsed: float, energy: float, bass: float):
        """Formel 2: Audio-moduliertes Plasma über den Desktop gemischt."""
        t = elapsed * (2.2 + energy * 4.5)
        buf = self.buf
        stride = self.stride
        pw, ph = self.pw, self.ph
        val_scale = 0.45 + bass * 0.55

        for y in range(ph):
            row = y * stride
            sy = math.sin(y * 0.11 + t)
            for x in range(pw):
                v = (
                    math.sin(x * 0.08 + t)
                    + sy
                    + math.sin((x - y) * 0.06 - t * 0.8)
                    + 3.0
                ) / 6.0
                r, g, b = hsv_to_rgb((v + elapsed * 0.08) % 1.0, 0.9, val_scale)
                idx = row + x * 3
                buf[idx] = b
                buf[idx + 1] = g
                buf[idx + 2] = r

        pdc = win32gui.CreateCompatibleDC(dc)
        pbmp = win32gui.CreateCompatibleBitmap(dc, pw, ph)
        old_b = win32gui.SelectObject(pdc, pbmp)
        ctypes.windll.gdi32.SetDIBits(
            int(pdc), int(pbmp), 0, ph, bytes(buf), ctypes.byref(self.bmi), win32con.DIB_RGB_COLORS
        )
        old_rop = win32gui.SetROP2(dc, win32con.R2_XORPEN)
        win32gui.StretchBlt(dc, 0, 0, self.w, self.h, pdc, 0, 0, pw, ph, win32con.SRCCOPY)
        win32gui.SetROP2(dc, old_rop)
        win32gui.SelectObject(pdc, old_b)
        win32gui.DeleteObject(pbmp)
        win32gui.DeleteDC(pdc)

    def formula_2_kaleido_tunnel(self, dc, frame: int, elapsed: float, energy: float, bass: float):
        """Formel 3: Rotierendes Kaleidoskop-Netz mit Bass-Zoom."""
        hue = (elapsed * 0.22) % 1.0
        arms = 10
        zoom = 1.0 + bass * 0.45 + energy * 0.25
        for ring in range(4):
            r = (60 + ring * 95 + (frame * 6) % 95) * zoom
            pts = []
            for i in range(arms):
                a = elapsed * (1.2 if ring % 2 == 0 else -1.2) + (math.tau * i / arms)
                pts.append((int(self.cx + math.cos(a) * r), int(self.cy + math.sin(a) * r)))
            pen = win32gui.CreatePen(
                win32con.PS_SOLID, 3, hsv_to_colorref((hue + ring * 0.16) % 1.0)
            )
            old_p = win32gui.SelectObject(dc, pen)
            win32gui.MoveToEx(dc, pts[-1][0], pts[-1][1])
            for px, py in pts:
                win32gui.LineTo(dc, px, py)
            win32gui.SelectObject(dc, old_p)
            win32gui.DeleteObject(pen)

    def formula_3_glitch_lattice(self, dc, frame: int, elapsed: float, energy: float, spike_val: float):
        """Formel 4: Sound-getriebene BitBlt-Slices + Neon-Rahmen."""
        hue = (elapsed * 0.35) % 1.0
        slices = int(4 + energy * 10 + spike_val * 8)
        for i in range(slices):
            sy = (frame * 27 + i * 79) % max(1, self.h - 32)
            sh = random.randint(10, 34)
            shift = int(math.sin(frame * 0.7 + i * 1.3) * (35 + energy * 130))
            win32gui.BitBlt(dc, shift, sy, self.w, sh, dc, 0, sy, win32con.SRCCOPY)

        # Pulsierender Raster-Rahmen
        pad = int(40 + energy * 120)
        old_b = win32gui.SelectObject(dc, win32gui.GetStockObject(win32con.NULL_BRUSH))
        pen = win32gui.CreatePen(win32con.PS_SOLID, 5, hsv_to_colorref(hue))
        old_p = win32gui.SelectObject(dc, pen)
        win32gui.Rectangle(dc, pad, pad, self.w - pad, self.h - pad)
        win32gui.SelectObject(dc, old_p)
        win32gui.SelectObject(dc, old_b)
        win32gui.DeleteObject(pen)

    def render(self, mem_dc, desktop_dc, frame: int, elapsed: float, dt: float):
        energy, bass, spike_val, f_idx = self.sample_audio(elapsed)
        hue = (elapsed * 0.2 + f_idx * 0.25) % 1.0

        # Bei Formelwechsel oder starkem Audio-Spike Schockwelle auslösen
        if f_idx != self.last_formula:
            self.last_formula = f_idx
            self.trigger_drop(hue, 0.95)
        elif spike_val > 0.58 and len(self.waves) < 5:
            self.trigger_drop(hue, spike_val)

        # Desktop-Basis holen und leichten Echo-Versatz bei Bässen anwenden
        win32gui.BitBlt(mem_dc, 0, 0, self.w, self.h, desktop_dc, 0, 0, win32con.SRCCOPY)
        if bass > 0.45:
            jitter = int((bass - 0.45) * 28)
            win32gui.BitBlt(
                mem_dc,
                random.randint(-jitter, jitter),
                random.randint(-jitter, jitter),
                self.w,
                self.h,
                mem_dc,
                0,
                0,
                win32con.SRCCOPY,
            )

        if f_idx == 0:
            self.formula_0_orbit_equalizer(mem_dc, frame, elapsed, energy, bass)
        elif f_idx == 1:
            self.formula_1_plasma_pulse(mem_dc, elapsed, energy, bass)
        elif f_idx == 2:
            self.formula_2_kaleido_tunnel(mem_dc, frame, elapsed, energy, bass)
        else:
            self.formula_3_glitch_lattice(mem_dc, frame, elapsed, energy, spike_val)

        self.draw_waves_and_sparks(mem_dc, dt)
        win32gui.BitBlt(desktop_dc, 0, 0, self.w, self.h, mem_dc, 0, 0, win32con.SRCCOPY)


def audio_loop(wav_path: str):
    playing = False
    try:
        while not stop_event.is_set():
            if is_paused():
                if playing:
                    winsound.PlaySound(None, winsound.SND_PURGE)
                    playing = False
                time.sleep(0.05)
                continue
            if not playing:
                winsound.PlaySound(
                    wav_path,
                    winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP,
                )
                playing = True
            time.sleep(0.05)
    finally:
        winsound.PlaySound(None, winsound.SND_PURGE)


def main():
    enable_dpi_awareness()
    if not show_warning_dialog():
        return

    wav_path, telem = bytebeat_with_telemetry(SOUND_SECONDS, formeln)

    w = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
    h = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
    desktop_dc = win32gui.GetDC(None)
    mem_dc = win32gui.CreateCompatibleDC(desktop_dc)
    bitmap = win32gui.CreateCompatibleBitmap(desktop_dc, w, h)
    old_bmp = win32gui.SelectObject(mem_dc, bitmap)

    engine = ReactiveEngine(w, h, telem)
    audio_thread = threading.Thread(target=audio_loop, args=(wav_path,), daemon=True)
    audio_thread.start()

    start = time.perf_counter()
    last = start
    frame = 0

    try:
        while not stop_event.is_set():
            now = time.perf_counter()
            dt = min(0.1, max(0.001, now - last))
            last = now

            poll_hotkeys(mem_dc, w, h)
            if stop_event.is_set():
                break

            if not is_paused():
                engine.render(mem_dc, desktop_dc, frame, now - start, dt)
                frame += 1

            time.sleep(FRAME_DELAY)
    finally:
        stop_event.set()
        winsound.PlaySound(None, winsound.SND_PURGE)
        audio_thread.join(timeout=1.0)
        win32gui.SelectObject(mem_dc, old_bmp)
        win32gui.DeleteObject(bitmap)
        win32gui.DeleteDC(mem_dc)
        win32gui.ReleaseDC(None, desktop_dc)
        clear_screen()


if __name__ == "__main__":
    main()
