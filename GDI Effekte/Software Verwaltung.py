import ctypes
import io
import math
import random
import struct
import threading
import time
import wave
import winsound
from ctypes import wintypes

# === EINSTELLUNGEN OBEN (V2) ===
DURATION_SEC = 4800000000000000000000000000000000000000765          # Gesamtlaufzeit in Sekunden (ohne .0)
SCENE_SEC = 3              # Wie lange jede der 16 Szenen läuft
MASTER_GAIN = 0.16         # Begrenzt den Gesamtpegel (0.05 = leise, 0.16 = moderat, max. 0.35)

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

SM_CXSCREEN = 0
SM_CYSCREEN = 1

SRCCOPY = 0x00CC0020
SRCINVERT = 0x00660046
NOTSRCCOPY = 0x00330008
PATINVERT = 0x005A0049
BLACKNESS = 0x00000042

RDW_INVALIDATE = 0x0001
RDW_ERASE = 0x0004
RDW_ALLCHILDREN = 0x0080
RDW_UPDATENOW = 0x0100

IDI_APPLICATION = 32512
IDI_ERROR = 32513
IDI_QUESTION = 32514
IDI_WARNING = 32515
IDI_INFORMATION = 32516
IDI_SHIELD = 32518

user32.GetDesktopWindow.restype = wintypes.HWND
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int

user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
user32.LoadIconW.restype = wintypes.HICON
user32.DrawIcon.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.HICON]
user32.DrawIcon.restype = wintypes.BOOL

user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.restype = wintypes.BOOL

user32.InvalidateRect.argtypes = [wintypes.HWND, wintypes.LPCVOID, wintypes.BOOL]
user32.InvalidateRect.restype = wintypes.BOOL

user32.RedrawWindow.argtypes = [wintypes.HWND, wintypes.LPCVOID, wintypes.HRGN, wintypes.UINT]
user32.RedrawWindow.restype = wintypes.BOOL

gdi32.BitBlt.argtypes = [
    wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
]
gdi32.BitBlt.restype = wintypes.BOOL

gdi32.StretchBlt.argtypes = [
    wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.DWORD,
]
gdi32.StretchBlt.restype = wintypes.BOOL

gdi32.PlgBlt.argtypes = [
    wintypes.HDC, ctypes.POINTER(wintypes.POINT),
    wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HBITMAP, ctypes.c_int, ctypes.c_int,
]
gdi32.PlgBlt.restype = wintypes.BOOL

gdi32.Ellipse.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
gdi32.Ellipse.restype = wintypes.BOOL

gdi32.SetROP2.argtypes = [wintypes.HDC, ctypes.c_int]
gdi32.SetROP2.restype = ctypes.c_int

gdi32.SetPixelV.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.COLORREF]
gdi32.SetPixelV.restype = wintypes.BOOL

gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.DeleteDC.restype = wintypes.BOOL

gdi32.CreateSolidBrush.argtypes = [wintypes.COLORREF]
gdi32.CreateSolidBrush.restype = wintypes.HBRUSH
gdi32.CreatePen.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.COLORREF]
gdi32.CreatePen.restype = wintypes.HPEN
gdi32.PatBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
gdi32.PatBlt.restype = wintypes.BOOL

R2_NOTXORPEN = 10
PS_SOLID = 0


def get_screen_size() -> tuple[int, int]:
    return user32.GetSystemMetrics(SM_CXSCREEN), user32.GetSystemMetrics(SM_CYSCREEN)


def _pcm16_wav(samples: list[float], sample_rate: int, gain: float = MASTER_GAIN) -> bytes:
    cap = min(max(gain, 0.0), 0.35)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            limited = math.tanh(s * 1.4) * cap
            frames.extend(struct.pack("<h", int(limited * 32767)))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


# === 8 MATHEMATISCHE SOUNDS (V2) ===

def make_memz_bytebeat(seconds: float = 2.4, sr: int = 8000) -> bytes:
    n = int(sr * seconds)
    out = [(((((t * (t >> 8 | t >> 9) & 46 & t >> 8) ^ (t & t >> 13 | t >> 6)) & 0xFF) / 127.5) - 1.0) for t in range(n)]
    return _pcm16_wav(out, sr)


def make_monoxide_scream(seconds: float = 2.1, sr: int = 11025) -> bytes:
    n = int(sr * seconds)
    out = [0.0] * n
    pc = pm = 0.0
    for i in range(n):
        p = i / max(1, n - 1)
        base = 260.0 + 780.0 * abs(math.sin(p * math.pi * 4))
        mod = 65.0 + 340.0 * (p ** 1.4)
        pm += 2.0 * math.pi * mod / sr
        pc += 2.0 * math.pi * (base + 3.2 * mod * math.sin(pm)) / sr
        sq = 1.0 if math.sin(pc) >= 0 else -1.0
        fade = min(1.0, i / (sr * 0.04), (n - i) / (sr * 0.05))
        out[i] = sq * (0.35 + 0.55 * math.sin(p * math.pi)) * fade
    return _pcm16_wav(out, sr)


def make_mercury_crush(seconds: float = 2.3, sr: int = 8000) -> bytes:
    n = int(sr * seconds)
    out = [0.0] * n
    for t in range(n):
        v = (((t >> 6 | t | t >> ((t >> 16) & 7)) * 10) + ((t >> 11) & 7)) & 0xFF
        gate = 1.0 if ((t // 1000) % 4) != 3 else 0.25
        out[t] = ((v / 127.5) - 1.0) * gate
    return _pcm16_wav(out, sr)


def make_bsod_arp(seconds: float = 1.8, sr: int = 11025) -> bytes:
    notes = [659.25, 783.99, 659.25, 523.25, 698.46, 587.33, 440.0, 659.25]
    n = int(sr * seconds)
    step = max(1, n // len(notes))
    phase = 0.0
    out = [0.0] * n
    for i in range(n):
        freq = notes[(i // step) % len(notes)]
        phase += 2.0 * math.pi * freq / sr
        env = 1.0 - ((i % step) / step) * 0.55
        out[i] = (1.0 if math.sin(phase) >= 0 else -1.0) * env * 0.85
    return _pcm16_wav(out, sr)


def make_xor_staircase(seconds: float = 2.2, sr: int = 8000) -> bytes:
    n = int(sr * seconds)
    out = [((((t * 5) & (t >> 7)) ^ ((t * 3) & (t >> 10))) & 0xFF) / 127.5 - 1.0 for t in range(n)]
    return _pcm16_wav(out, sr)


def make_bit_shredder(seconds: float = 2.0, sr: int = 8000) -> bytes:
    n = int(sr * seconds)
    out = [0.0] * n
    for t in range(n):
        v = ((t * ((t >> 9 | t >> 13) & 15)) ^ (t >> 4)) & 0xFF
        gate = 0.2 if (t % 2600) > 1900 else 1.0
        out[t] = ((v / 127.5) - 1.0) * gate
    return _pcm16_wav(out, sr)


def make_fm_bell_pulse(seconds: float = 1.9, sr: int = 11025) -> bytes:
    n = int(sr * seconds)
    out = [0.0] * n
    pc = pm = 0.0
    for i in range(n):
        p = i / max(1, n - 1)
        beat = 0.5 + 0.5 * math.sin(p * math.pi * 12)
        pm += 2.0 * math.pi * 310.0 / sr
        pc += 2.0 * math.pi * (520.0 + 280.0 * beat * math.sin(pm)) / sr
        out[i] = math.sin(pc) * (1.0 - 0.6 * p)
    return _pcm16_wav(out, sr)


def make_sub_throb(seconds: float = 2.1, sr: int = 11025) -> bytes:
    n = int(sr * seconds)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        p = i / max(1, n - 1)
        lfo = 0.5 + 0.5 * math.sin(p * math.pi * 8)
        freq = 75.0 + 130.0 * lfo
        phase += 2.0 * math.pi * freq / sr
        out[i] = math.tanh(math.sin(phase) * 2.2) * (0.4 + 0.6 * lfo)
    return _pcm16_wav(out, sr)


def sound_worker(stop_event: threading.Event) -> None:
    tracks = [
        make_memz_bytebeat(),
        make_xor_staircase(),
        make_monoxide_scream(),
        make_bit_shredder(),
        make_mercury_crush(),
        make_fm_bell_pulse(),
        make_bsod_arp(),
        make_sub_throb(),
    ]
    idx = 0
    while not stop_event.is_set():
        wav = tracks[idx % len(tracks)]
        idx += 1
        try:
            winsound.PlaySound(wav, winsound.SND_MEMORY)
        except RuntimeError:
            pass
        if idx % 4 == 0 and not stop_event.is_set():
            for f, d in [(520, 35), (690, 35), (440, 40)]:
                if stop_event.is_set():
                    break
                try:
                    winsound.Beep(f, d)
                except RuntimeError:
                    pass
        stop_event.wait(0.08)

    try:
        winsound.PlaySound(None, winsound.SND_PURGE)
    except RuntimeError:
        pass


# === 16 GDI-EFFEKTE (V2) ===

def fx_invert(hdc: int, w: int, h: int) -> None:
    gdi32.BitBlt(hdc, 0, 0, w, h, hdc, 0, 0, NOTSRCCOPY)


def fx_tunnel(hdc: int, w: int, h: int) -> None:
    px, py = max(10, w // 48), max(10, h // 48)
    gdi32.StretchBlt(hdc, px, py, w - 2 * px, h - 2 * py, hdc, 0, 0, w, h, SRCCOPY)


def fx_zoom_out_echo(hdc: int, w: int, h: int) -> None:
    gdi32.StretchBlt(hdc, -18, -10, w + 36, h + 20, hdc, 0, 0, w, h, SRCCOPY)


def fx_mirror_fold(hdc: int, w: int, h: int, phase: float) -> None:
    if int(phase) % 2 == 0:
        gdi32.StretchBlt(hdc, w, 0, -w, h, hdc, 0, 0, w, h, SRCCOPY)
    else:
        gdi32.StretchBlt(hdc, 0, h, w, -h, hdc, 0, 0, w, h, SRCCOPY)


def fx_melt(hdc: int, w: int, h: int) -> None:
    col_w = 22
    for _ in range(55):
        x = random.randrange(0, max(1, w - col_w), col_w)
        shift = random.choice([-24, -12, 12, 22, 36])
        if shift > 0:
            gdi32.BitBlt(hdc, x, shift, col_w, h - shift, hdc, x, 0, SRCCOPY)
        else:
            s = abs(shift)
            gdi32.BitBlt(hdc, x, 0, col_w, h - s, hdc, x, s, SRCCOPY)


def fx_xor_blocks(hdc: int, w: int, h: int) -> None:
    for _ in range(18):
        bw, bh = random.randint(80, 340), random.randint(50, 220)
        x, y = random.randint(0, max(0, w - bw)), random.randint(0, max(0, h - bh))
        gdi32.BitBlt(hdc, x, y, bw, bh, hdc, x, y, SRCINVERT)


def fx_checker_invert(hdc: int, w: int, h: int, phase: float) -> None:
    cell = 96
    ox = int(math.sin(phase) * 24)
    brush = gdi32.CreateSolidBrush(0xFFFFFF)
    old = gdi32.SelectObject(hdc, brush)
    for y in range(0, h, cell):
        for x in range((y // cell % 2) * cell, w, cell * 2):
            gdi32.PatBlt(hdc, x + ox, y, cell, cell, PATINVERT)
    gdi32.SelectObject(hdc, old)
    gdi32.DeleteObject(brush)


def fx_color_pulse(hdc: int, w: int, h: int, phase: float, tint_red: bool = False) -> None:
    r = int((math.sin(phase) * 0.5 + 0.5) * 255)
    g = 25 if tint_red else int((math.sin(phase + 2.09) * 0.5 + 0.5) * 255)
    b = 25 if tint_red else int((math.sin(phase + 4.18) * 0.5 + 0.5) * 255)
    brush = gdi32.CreateSolidBrush(r | (g << 8) | (b << 16))
    old = gdi32.SelectObject(hdc, brush)
    gdi32.PatBlt(hdc, 0, 0, w, h, PATINVERT)
    gdi32.SelectObject(hdc, old)
    gdi32.DeleteObject(brush)


def fx_wave(hdc: int, w: int, h: int, phase: float) -> None:
    band_h = 14
    for y in range(0, h, band_h):
        dx = int(math.sin(phase + y * 0.045) * 28)
        gdi32.BitBlt(hdc, dx, y, w, band_h, hdc, 0, y, SRCCOPY)


def fx_scanline_crt(hdc: int, w: int, h: int, phase: float) -> None:
    offset = int(phase * 3) % 8
    for y in range(offset, h, 8):
        gdi32.BitBlt(hdc, 0, y, w, 2, hdc, 0, y, BLACKNESS)


def fx_tear(hdc: int, w: int, h: int) -> None:
    mem_dc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    old = gdi32.SelectObject(mem_dc, bmp)
    gdi32.BitBlt(mem_dc, 0, 0, w, h, hdc, 0, 0, SRCCOPY)
    for _ in range(14):
        y, sh = random.randint(0, max(0, h - 44)), random.randint(14, 44)
        gdi32.BitBlt(hdc, random.randint(-70, 70), y, w, sh, mem_dc, 0, y, SRCCOPY)
    gdi32.SelectObject(mem_dc, old)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem_dc)


def fx_diag_skew(hdc: int, w: int, h: int, phase: float) -> None:
    band = 24
    for y in range(0, h, band):
        dx = int(((y / max(1, h)) * 90.0 * math.sin(phase)) % 120 - 60)
        gdi32.BitBlt(hdc, dx, y, w, band, hdc, 0, y, SRCCOPY)


def fx_plg_tilt(hdc: int, w: int, h: int, phase: float) -> None:
    shift = int(math.sin(phase) * 32)
    pts = (wintypes.POINT * 3)(
        wintypes.POINT(shift, 14),
        wintypes.POINT(w + shift, 0),
        wintypes.POINT(-shift, h - 14),
    )
    gdi32.PlgBlt(hdc, pts, hdc, 0, 0, w, h, None, 0, 0)


def fx_sierpinski(hdc: int, w: int, h: int, phase: float) -> None:
    corners = [(w // 2, int(h * 0.12)), (int(w * 0.15), int(h * 0.88)), (int(w * 0.85), int(h * 0.88))]
    x, y = w // 2, h // 2
    color = (
        int((math.sin(phase) * 0.5 + 0.5) * 255)
        | (int((math.sin(phase + 2.1) * 0.5 + 0.5) * 255) << 8)
        | (int((math.sin(phase + 4.2) * 0.5 + 0.5) * 255) << 16)
    )
    for _ in range(1200):
        cx, cy = random.choice(corners)
        x, y = (x + cx) // 2, (y + cy) // 2
        gdi32.SetPixelV(hdc, x, y, color)


def fx_polar_ring(hdc: int, w: int, h: int, phase: float) -> None:
    cx, cy = w // 2, h // 2
    old_rop = gdi32.SetROP2(hdc, R2_NOTXORPEN)
    pen = gdi32.CreatePen(PS_SOLID, 3, 0x00FFAA)
    old_pen = gdi32.SelectObject(hdc, pen)
    for k in range(1, 7):
        r = int((k * 75 + (phase * 35) % 90))
        gdi32.Ellipse(hdc, cx - r, cy - r, cx + r, cy + r)
    gdi32.SelectObject(hdc, old_pen)
    gdi32.DeleteObject(pen)
    gdi32.SetROP2(hdc, old_rop)


def fx_pixel_rain(hdc: int, w: int, h: int, phase: float) -> None:
    for _ in range(32):
        x = random.randint(0, max(0, w - 6))
        y = int((random.random() * h + phase * 120) % max(1, h - 40))
        col = random.choice([0x00FF00, 0xFFFF00, 0xFF00AA, 0x00FFFF])
        brush = gdi32.CreateSolidBrush(col)
        old = gdi32.SelectObject(hdc, brush)
        gdi32.PatBlt(hdc, x, y, 4, random.randint(18, 55), PATINVERT)
        gdi32.SelectObject(hdc, old)
        gdi32.DeleteObject(brush)


def fx_static_patches(hdc: int, w: int, h: int) -> None:
    for _ in range(34):
        bw, bh = random.randint(50, 220), random.randint(18, 72)
        x, y = random.randint(0, max(0, w - bw)), random.randint(0, max(0, h - bh))
        brush = gdi32.CreateSolidBrush(random.randint(0, 0xFFFFFF))
        old = gdi32.SelectObject(hdc, brush)
        gdi32.PatBlt(hdc, x, y, bw, bh, SRCINVERT)
        gdi32.SelectObject(hdc, old)
        gdi32.DeleteObject(brush)


def fx_icon_spray(hdc: int, w: int, h: int) -> None:
    icons = [IDI_ERROR, IDI_WARNING, IDI_INFORMATION, IDI_QUESTION, IDI_APPLICATION, IDI_SHIELD]
    for _ in range(16):
        hicon = user32.LoadIconW(None, ctypes.cast(random.choice(icons), wintypes.LPCWSTR))
        user32.DrawIcon(hdc, random.randint(0, max(0, w - 32)), random.randint(0, max(0, h - 32)), hicon)


def fx_cursor_icons(hdc: int) -> None:
    pt = wintypes.POINT()
    if user32.GetCursorPos(ctypes.byref(pt)):
        hicon = user32.LoadIconW(None, ctypes.cast(IDI_WARNING, wintypes.LPCWSTR))
        for _ in range(6):
            user32.DrawIcon(hdc, pt.x + random.randint(-56, 56), pt.y + random.randint(-56, 56), hicon)


def fx_icon_orbit(hdc: int, w: int, h: int, phase: float) -> None:
    pt = wintypes.POINT()
    cx, cy = (pt.x, pt.y) if user32.GetCursorPos(ctypes.byref(pt)) else (w // 2, h // 2)
    hicon = user32.LoadIconW(None, ctypes.cast(IDI_ERROR, wintypes.LPCWSTR))
    for i in range(8):
        ang = phase + (i * math.pi / 4.0)
        x = int(cx + math.cos(ang) * 110)
        y = int(cy + math.sin(ang) * 110)
        user32.DrawIcon(hdc, x, y, hicon)


def cleanup_desktop(hwnd: int) -> None:
    try:
        winsound.PlaySound(None, winsound.SND_PURGE)
    except RuntimeError:
        pass
    user32.InvalidateRect(None, None, True)
    user32.RedrawWindow(
        hwnd,
        None,
        None,
        RDW_INVALIDATE | RDW_ERASE | RDW_ALLCHILDREN | RDW_UPDATENOW,
    )


def run_demo(duration_sec: int = DURATION_SEC, scene_sec: int = SCENE_SEC) -> None:
    w, h = get_screen_size()
    hwnd = user32.GetDesktopWindow()
    hdc = user32.GetDC(hwnd) or user32.GetDC(None)

    stop_event = threading.Event()
    audio_thread = threading.Thread(target=sound_worker, args=(stop_event,), daemon=True)
    audio_thread.start()

    start = time.monotonic()
    frame = 0
    scene_span = max(1, scene_sec)

    try:
        while time.monotonic() - start < duration_sec:
            elapsed = time.monotonic() - start
            phase = elapsed * 7.0
            scene = int(elapsed // scene_span) % 16

            if scene == 0:
                fx_wave(hdc, w, h, phase)
                fx_cursor_icons(hdc)
            elif scene == 1:
                fx_melt(hdc, w, h)
                if frame % 5 == 0:
                    fx_icon_spray(hdc, w, h)
            elif scene == 2:
                fx_tunnel(hdc, w, h)
                if frame % 3 == 0:
                    fx_color_pulse(hdc, w, h, phase, tint_red=True)
            elif scene == 3:
                fx_mirror_fold(hdc, w, h, phase)
            elif scene == 4:
                fx_plg_tilt(hdc, w, h, phase)
                if frame % 4 == 0:
                    fx_tear(hdc, w, h)
            elif scene == 5:
                fx_sierpinski(hdc, w, h, phase)
                if frame % 6 == 0:
                    fx_xor_blocks(hdc, w, h)
            elif scene == 6:
                fx_polar_ring(hdc, w, h, phase)
                fx_icon_orbit(hdc, w, h, phase)
            elif scene == 7:
                fx_scanline_crt(hdc, w, h, phase)
                fx_pixel_rain(hdc, w, h, phase)
            elif scene == 8:
                fx_checker_invert(hdc, w, h, phase)
            elif scene == 9:
                fx_diag_skew(hdc, w, h, phase)
                if frame % 5 == 0:
                    fx_icon_spray(hdc, w, h)
            elif scene == 10:
                fx_static_patches(hdc, w, h)
                if frame % 4 == 0:
                    fx_invert(hdc, w, h)
            elif scene == 11:
                fx_zoom_out_echo(hdc, w, h)
                fx_cursor_icons(hdc)
            elif scene == 12:
                fx_color_pulse(hdc, w, h, phase * 1.4, tint_red=False)
                fx_melt(hdc, w, h)
            elif scene == 13:
                fx_pixel_rain(hdc, w, h, phase * 1.3)
                fx_xor_blocks(hdc, w, h)
            elif scene == 14:
                fx_polar_ring(hdc, w, h, phase * 1.2)
                fx_scanline_crt(hdc, w, h, phase)
            else:
                fx_tear(hdc, w, h)
                fx_tunnel(hdc, w, h)
                fx_icon_orbit(hdc, w, h, phase)

            frame += 1
            time.sleep(0.035)
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        if hdc:
            user32.ReleaseDC(hwnd, hdc)
        cleanup_desktop(hwnd)


if __name__ == "__main__":
    run_demo(DURATION_SEC, SCENE_SEC)
