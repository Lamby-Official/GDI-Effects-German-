import ctypes
from ctypes import wintypes
import io
import math
import os
import random
import subprocess
import threading
import time
import wave

# ==========================================
# KONFIGURATION
# ==========================================
TARGET_EXE_NAME = "FreeRobux.exe"
ALWAYS_INVERT = True          # Dauerhaft invertierte Farben über den gesamten Screen
INVERT_MODE = "NOTSRCCOPY"      # "NOTSRCCOPY" oder "PATINVERT"
COLOR_INTENSITY = 0.75          # Stärke der bunten Overlays (0.0 - 1.0)
FRAME_DELAY = 0.025             # Pause zwischen den Frames (Sekunden)
# ==========================================

# DPI-Awareness aktivieren, damit GDI auf skalierten Displays den ganzen Bildschirm erfasst
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
winmm = ctypes.windll.winmm

HCURSOR = wintypes.HANDLE

# GDI / Win32 Konstanten
SM_CXSCREEN = 0
SM_CYSCREEN = 1
IDC_ARROW = 32512
IDI_WARNING = 32515
IDI_INFORMATION = 32516
IDI_ERROR = 32513
DI_NORMAL = 0x0003

VK_CONTROL = 0x11
VK_SHIFT = 0x10
VK_Q = 0x51

SRCCOPY = 0x00CC0020
NOTSRCCOPY = 0x00330008
PATINVERT = 0x005A0049
SRCINVERT = 0x00660046
PS_SOLID = 0
R2_XORPEN = 7
NULL_BRUSH = 5

SND_MEMORY = 0x0004
SND_ASYNC = 0x0001
SND_NODEFAULT = 0x0002
SND_PURGE = 0x0040

# Funktionssignaturen für 64-bit PyInstaller-Builds
user32.GetDesktopWindow.restype = wintypes.HWND
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
user32.LoadCursorW.restype = HCURSOR
user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
user32.LoadIconW.restype = wintypes.HICON
user32.DrawIconEx.argtypes = [
    wintypes.HDC,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HICON,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
    wintypes.HBRUSH,
    wintypes.UINT,
]
user32.DrawIconEx.restype = wintypes.BOOL
user32.InvalidateRect.argtypes = [wintypes.HWND, wintypes.LPCVOID, wintypes.BOOL]
user32.InvalidateRect.restype = wintypes.BOOL


class CURSORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hCursor", HCURSOR),
        ("ptScreenPos", wintypes.POINT),
    ]


user32.GetCursorInfo.argtypes = [ctypes.POINTER(CURSORINFO)]
user32.GetCursorInfo.restype = wintypes.BOOL

gdi32.BitBlt.argtypes = [
    wintypes.HDC,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HDC,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.DWORD,
]
gdi32.BitBlt.restype = wintypes.BOOL
gdi32.StretchBlt.argtypes = [
    wintypes.HDC,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HDC,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.DWORD,
]
gdi32.StretchBlt.restype = wintypes.BOOL
gdi32.PatBlt.argtypes = [
    wintypes.HDC,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.DWORD,
]
gdi32.PatBlt.restype = wintypes.BOOL
gdi32.CreateSolidBrush.argtypes = [wintypes.DWORD]
gdi32.CreateSolidBrush.restype = wintypes.HBRUSH
gdi32.GetStockObject.argtypes = [ctypes.c_int]
gdi32.GetStockObject.restype = wintypes.HGDIOBJ
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.CreatePen.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.DWORD]
gdi32.CreatePen.restype = wintypes.HPEN
gdi32.SetROP2.argtypes = [wintypes.HDC, ctypes.c_int]
gdi32.SetROP2.restype = ctypes.c_int
gdi32.Ellipse.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
gdi32.Ellipse.restype = wintypes.BOOL
gdi32.Rectangle.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
gdi32.Rectangle.restype = wintypes.BOOL
gdi32.SetBkMode.argtypes = [wintypes.HDC, ctypes.c_int]
gdi32.SetBkMode.restype = ctypes.c_int
gdi32.SetTextColor.argtypes = [wintypes.HDC, wintypes.DWORD]
gdi32.SetTextColor.restype = wintypes.DWORD
gdi32.TextOutW.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.LPCWSTR, ctypes.c_int]
gdi32.TextOutW.restype = wintypes.BOOL

winmm.PlaySoundW.argtypes = [ctypes.c_void_p, wintypes.HMODULE, wintypes.DWORD]
winmm.PlaySoundW.restype = wintypes.BOOL


def rgb_to_colorref(r: int, g: int, b: int) -> int:
    """Windows COLORREF ist 0x00BBGGRR."""
    return ((b & 0xFF) << 16) | ((g & 0xFF) << 8) | (r & 0xFF)


def hsv_to_colorref(h: float, s: float, v: float) -> int:
    h = h % 1.0
    i = int(h * 6.0)
    f = (h * 6.0) - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    sector = i % 6
    if sector == 0:
        r, g, b = v, t, p
    elif sector == 1:
        r, g, b = q, v, p
    elif sector == 2:
        r, g, b = p, v, t
    elif sector == 3:
        r, g, b = p, q, v
    elif sector == 4:
        r, g, b = t, p, v
    else:
        r, g, b = v, p, q
    return rgb_to_colorref(int(r * 255), int(g * 255), int(b * 255))


def panic_exit_requested() -> bool:
    """Notausgang: Strg + Umschalt + Q."""
    ctrl = bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
    shift = bool(user32.GetAsyncKeyState(VK_SHIFT) & 0x8000)
    q_key = bool(user32.GetAsyncKeyState(VK_Q) & 0x8000)
    return ctrl and shift and q_key


def kill_target_process():
    """Schließt FreeRobux.exe über taskkill (falls vorhanden)."""
    try:
        subprocess.run(
            ["taskkill", "/F", "/IM", TARGET_EXE_NAME],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    except Exception:
        pass


def hotkey_watch_worker(stop_event):
    """Überwacht Strg+Umschalt+Q und signalisiert sauberes Beenden."""
    while not stop_event.is_set():
        if panic_exit_requested():
            stop_event.set()
            break
        time.sleep(0.02)


def generate_bytebeat_wav(func, duration_sec=6, sample_rate=8000):
    total_samples = int(duration_sec * sample_rate)
    pcm = bytearray(total_samples)
    for t in range(total_samples):
        pcm[t] = func(t) & 0xFF

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(1)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))
    return buf.getvalue()


def play_bytebeat_loop(stop_event):
    patterns = [
        lambda t: (t * (t >> 8 | t >> 9) & 46 & t >> 8) ^ (t & t >> 13 | t >> 6),
        lambda t: t * ((t >> 12 | t >> 8) & 63 & t >> 4),
        lambda t: ((t * 5 & t >> 7) | (t * 3 & t >> 10)) + (t >> 4 & 31),
    ]
    wav_buffers = [
        ctypes.create_string_buffer(generate_bytebeat_wav(p, duration_sec=6, sample_rate=8000))
        for p in patterns
    ]
    idx = 0

    while not stop_event.is_set():
        buf = wav_buffers[idx % len(wav_buffers)]
        idx += 1
        try:
            winmm.PlaySoundW(
                ctypes.cast(buf, ctypes.c_void_p),
                None,
                SND_MEMORY | SND_ASYNC | SND_NODEFAULT,
            )
        except Exception:
            pass

        for _ in range(60):
            if stop_event.is_set():
                break
            time.sleep(0.1)

    try:
        winmm.PlaySoundW(None, None, SND_PURGE)
    except Exception:
        pass


def get_current_cursor(fallback_cursor):
    ci = CURSORINFO()
    ci.cbSize = ctypes.sizeof(CURSORINFO)
    if user32.GetCursorInfo(ctypes.byref(ci)) and ci.hCursor:
        return ci.hCursor
    return fallback_cursor


def cursor_every_second_worker(stop_event, fallback_cursor, width, height):
    """Jede Sekunde genau 10 neue Mauszeiger um die aktuelle Cursor-Position zeichnen."""
    hwnd_desktop = user32.GetDesktopWindow()
    hdc = user32.GetDC(hwnd_desktop)
    pt = wintypes.POINT()
    tick = 0

    try:
        while not stop_event.is_set():
            next_tick = time.monotonic() + 1.0
            if user32.GetCursorPos(ctypes.byref(pt)):
                hcursor = get_current_cursor(fallback_cursor)
                base_angle = tick * 0.65
                for i in range(10):
                    if stop_event.is_set():
                        break
                    angle = base_angle + (2.0 * math.pi * i / 10.0)
                    radius = 24 + (i * 12)
                    dx = int(math.cos(angle) * radius) + random.randint(-12, 12)
                    dy = int(math.sin(angle) * radius) + random.randint(-12, 12)
                    x = max(0, min(width - 1, pt.x + dx))
                    y = max(0, min(height - 1, pt.y + dy))
                    user32.DrawIconEx(hdc, x, y, hcursor, 0, 0, 0, 0, DI_NORMAL)
            tick += 1

            while not stop_event.is_set():
                remaining = next_tick - time.monotonic()
                if remaining <= 0:
                    break
                time.sleep(min(0.05, remaining))
    finally:
        user32.ReleaseDC(hwnd_desktop, hdc)


def apply_permanent_invert(hdc_screen, width, height):
    """Hält die Farben auf dem gesamten Bildschirm dauerhaft invertiert."""
    if not ALWAYS_INVERT:
        return
    if INVERT_MODE == "PATINVERT":
        gdi32.PatBlt(hdc_screen, 0, 0, width, height, PATINVERT)
    else:
        gdi32.BitBlt(hdc_screen, 0, 0, width, height, hdc_screen, 0, 0, NOTSRCCOPY)


def effect_screen_melt(hdc_screen, width, height):
    col_w = 18
    for _ in range(26):
        x = random.randint(0, max(0, width - col_w))
        drop = random.randint(10, 44)
        gdi32.BitBlt(hdc_screen, x, drop, col_w, max(1, height - drop), hdc_screen, x, 0, SRCCOPY)


def effect_tunnel_zoom(hdc_screen, width, height):
    inset_x = 24
    inset_y = 16
    gdi32.StretchBlt(
        hdc_screen,
        inset_x,
        inset_y,
        max(1, width - inset_x * 2),
        max(1, height - inset_y * 2),
        hdc_screen,
        0,
        0,
        width,
        height,
        SRCCOPY,
    )


def effect_invert_pulse(hdc_screen, width, height, tick):
    if tick % 3 == 0:
        gdi32.PatBlt(hdc_screen, 0, 0, width, height, PATINVERT)
    else:
        gdi32.BitBlt(hdc_screen, 0, 0, width, height, hdc_screen, 0, 0, SRCINVERT)


def effect_icon_stamp_comedy(hdc_screen, width, height, tick, icons):
    jokes = [
        "404: Mauszeiger nicht gefunden (nimm einen der 10 neuen)",
        "Bitte nicht pusten, der Desktop schmilzt",
        "Notausgang: Strg + Umschalt + Q",
        "Kein Bug, das ist Retro-Art-Direktion",
    ]
    for _ in range(6):
        icon = random.choice(icons)
        x = random.randint(0, max(0, width - 32))
        y = random.randint(0, max(0, height - 32))
        user32.DrawIconEx(hdc_screen, x, y, icon, 0, 0, 0, 0, DI_NORMAL)

    gdi32.SetBkMode(hdc_screen, 1)
    old_rop = gdi32.SetROP2(hdc_screen, R2_XORPEN)
    gdi32.SetTextColor(hdc_screen, hsv_to_colorref((tick * 0.03) % 1.0, 1.0, 1.0))
    msg = jokes[(tick // 12) % len(jokes)]
    tx = int((width * 0.15) + abs(math.sin(tick * 0.12)) * (width * 0.45))
    ty = int((height * 0.2) + abs(math.cos(tick * 0.09)) * (height * 0.55))
    gdi32.TextOutW(hdc_screen, tx, ty, msg, len(msg))
    gdi32.SetROP2(hdc_screen, old_rop)


def effect_rgb_hue_shift(hdc_screen, width, height, tick):
    color = hsv_to_colorref((tick * 0.025) % 1.0, 0.95, COLOR_INTENSITY)
    brush = gdi32.CreateSolidBrush(color)
    old_brush = gdi32.SelectObject(hdc_screen, brush)
    bx = random.randint(0, max(0, width - 260))
    by = random.randint(0, max(0, height - 180))
    gdi32.PatBlt(hdc_screen, bx, by, 260, 180, PATINVERT)
    gdi32.SelectObject(hdc_screen, old_brush)
    gdi32.DeleteObject(brush)


def effect_neon_chroma_scanlines(hdc_screen, width, height, tick):
    """Horizontale Farbversätze und Neon-Balken für einen kaputten CRT-Look."""
    shift_x = int(math.sin(tick * 0.35) * 28)
    for i in range(6):
        y = (tick * 37 + i * (height // 6)) % max(1, height - 24)
        h = random.randint(8, 24)
        color = hsv_to_colorref((tick * 0.04 + i * 0.17) % 1.0, 1.0, COLOR_INTENSITY)
        brush = gdi32.CreateSolidBrush(color)
        old_brush = gdi32.SelectObject(hdc_screen, brush)
        gdi32.PatBlt(hdc_screen, 0, y, width, h, PATINVERT)
        gdi32.SelectObject(hdc_screen, old_brush)
        gdi32.DeleteObject(brush)
        gdi32.BitBlt(hdc_screen, shift_x, y, width, h, hdc_screen, 0, y, SRCINVERT)


def effect_prism_glitch_tiles(hdc_screen, width, height, tick):
    """Bunte Kacheln, die sich gegenseitig mit XOR/SRCINVERT überlagern."""
    for i in range(5):
        w = random.randint(90, 280)
        h = random.randint(60, 200)
        x = random.randint(0, max(0, width - w))
        y = random.randint(0, max(0, height - h))
        dx = random.randint(-30, 30)
        dy = random.randint(-20, 20)
        gdi32.BitBlt(
            hdc_screen,
            max(0, min(width - w, x + dx)),
            max(0, min(height - h, y + dy)),
            w,
            h,
            hdc_screen,
            x,
            y,
            SRCINVERT,
        )
        color = hsv_to_colorref((tick * 0.06 + i * 0.22) % 1.0, 1.0, COLOR_INTENSITY)
        pen = gdi32.CreatePen(PS_SOLID, 3, color)
        old_pen = gdi32.SelectObject(hdc_screen, pen)
        old_brush = gdi32.SelectObject(hdc_screen, gdi32.GetStockObject(NULL_BRUSH))
        old_rop = gdi32.SetROP2(hdc_screen, R2_XORPEN)
        gdi32.Rectangle(hdc_screen, x, y, x + w, y + h)
        gdi32.SetROP2(hdc_screen, old_rop)
        gdi32.SelectObject(hdc_screen, old_brush)
        gdi32.SelectObject(hdc_screen, old_pen)
        gdi32.DeleteObject(pen)


def effect_plasma_orbit_rings(hdc_screen, width, height, tick):
    """Wandernde Regenbogen-Ringe über den gesamten Desktop."""
    old_rop = gdi32.SetROP2(hdc_screen, R2_XORPEN)
    old_brush = gdi32.SelectObject(hdc_screen, gdi32.GetStockObject(NULL_BRUSH))
    for i in range(4):
        angle = tick * 0.08 + i * 1.57
        cx = int(width * 0.5 + math.cos(angle) * (width * 0.28))
        cy = int(height * 0.5 + math.sin(angle * 1.3) * (height * 0.24))
        radius = 45 + ((tick * 4 + i * 35) % 140)
        color = hsv_to_colorref((tick * 0.02 + i * 0.25) % 1.0, 1.0, COLOR_INTENSITY)
        pen = gdi32.CreatePen(PS_SOLID, 4, color)
        old_pen = gdi32.SelectObject(hdc_screen, pen)
        gdi32.Ellipse(hdc_screen, cx - radius, cy - radius, cx + radius, cy + radius)
        gdi32.SelectObject(hdc_screen, old_pen)
        gdi32.DeleteObject(pen)
    gdi32.SelectObject(hdc_screen, old_brush)
    gdi32.SetROP2(hdc_screen, old_rop)


def effect_cursor_circus(hdc_screen, tick, fallback_cursor):
    pt = wintypes.POINT()
    if not user32.GetCursorPos(ctypes.byref(pt)):
        return

    color = hsv_to_colorref((tick * 0.05) % 1.0, 1.0, 1.0)
    pen = gdi32.CreatePen(PS_SOLID, 2, color)
    old_pen = gdi32.SelectObject(hdc_screen, pen)
    old_rop = gdi32.SetROP2(hdc_screen, R2_XORPEN)
    for r in (20, 42, 68):
        gdi32.Ellipse(hdc_screen, pt.x - r, pt.y - r, pt.x + r, pt.y + r)
    gdi32.SetROP2(hdc_screen, old_rop)
    gdi32.SelectObject(hdc_screen, old_pen)
    gdi32.DeleteObject(pen)

    user32.DrawIconEx(hdc_screen, pt.x + 16, pt.y + 16, fallback_cursor, 0, 0, 0, 0, DI_NORMAL)


def run_gdi_comedy_loop():
    """Läuft bis Strg+Umschalt+Q gedrückt wird, mit dauerhaft invertierten Farben."""
    width = user32.GetSystemMetrics(SM_CXSCREEN)
    height = user32.GetSystemMetrics(SM_CYSCREEN)

    hwnd_desktop = user32.GetDesktopWindow()
    hdc_screen = user32.GetDC(hwnd_desktop)

    fallback_cursor = user32.LoadCursorW(None, ctypes.cast(IDC_ARROW, wintypes.LPCWSTR))
    icons = [
        user32.LoadIconW(None, ctypes.cast(IDI_WARNING, wintypes.LPCWSTR)),
        user32.LoadIconW(None, ctypes.cast(IDI_INFORMATION, wintypes.LPCWSTR)),
        user32.LoadIconW(None, ctypes.cast(IDI_ERROR, wintypes.LPCWSTR)),
    ]

    stop_event = threading.Event()
    hotkey_thread = threading.Thread(target=hotkey_watch_worker, args=(stop_event,), daemon=True)
    audio_thread = threading.Thread(target=play_bytebeat_loop, args=(stop_event,), daemon=True)
    cursor_thread = threading.Thread(
        target=cursor_every_second_worker,
        args=(stop_event, fallback_cursor, width, height),
        daemon=True,
    )

    hotkey_thread.start()
    audio_thread.start()
    cursor_thread.start()

    tick = 0
    try:
        while not stop_event.is_set():
            if panic_exit_requested():
                stop_event.set()
                break

            phase = (tick // 35) % 8
            if phase == 0:
                effect_screen_melt(hdc_screen, width, height)
            elif phase == 1:
                effect_tunnel_zoom(hdc_screen, width, height)
            elif phase == 2:
                effect_invert_pulse(hdc_screen, width, height, tick)
            elif phase == 3:
                effect_rgb_hue_shift(hdc_screen, width, height, tick)
            elif phase == 4:
                effect_icon_stamp_comedy(hdc_screen, width, height, tick, icons)
            elif phase == 5:
                effect_neon_chroma_scanlines(hdc_screen, width, height, tick)
            elif phase == 6:
                effect_prism_glitch_tiles(hdc_screen, width, height, tick)
            else:
                effect_plasma_orbit_rings(hdc_screen, width, height, tick)

            effect_cursor_circus(hdc_screen, tick, fallback_cursor)

            # Nach den Effekten den gesamten Screen wieder in die invertierte Lage ziehen
            apply_permanent_invert(hdc_screen, width, height)

            tick += 1
            time.sleep(FRAME_DELAY)
    finally:
        stop_event.set()
        hotkey_thread.join(timeout=1.0)
        cursor_thread.join(timeout=1.0)
        audio_thread.join(timeout=1.0)
        try:
            winmm.PlaySoundW(None, None, SND_PURGE)
        except Exception:
            pass
        user32.ReleaseDC(hwnd_desktop, hdc_screen)
        user32.InvalidateRect(None, None, True)
        if os.path.basename(os.sys.executable).lower() != TARGET_EXE_NAME.lower():
            kill_target_process()


if __name__ == "__main__":
    run_gdi_comedy_loop()