import win32gui
import win32api
import win32con
import ctypes
import random
import math
import time
import threading
import winsound
import sys
import os
import tempfile
import wave

# DPI-Awareness aktivieren für echte Bildschirmkoordinaten
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        ctypes.windll.user32.SetProcessDPIAware()

SW = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
SH = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)

stop_event = threading.Event()
pause_event = threading.Event()

# Gemeinsames Intensitäts-Level (steigt kontinuierlich von 0.0 bis 1.0 an)
intensity_lock = threading.Lock()
intensity_level = 0.0

ICON_WARN = win32gui.LoadIcon(0, win32con.IDI_WARNING)
ICON_ERR = win32gui.LoadIcon(0, win32con.IDI_ERROR)
ICONS_ALL = [
    ICON_WARN,
    ICON_ERR,
    win32gui.LoadIcon(0, win32con.IDI_INFORMATION),
    win32gui.LoadIcon(0, win32con.IDI_QUESTION),
    win32gui.LoadIcon(0, win32con.IDI_APPLICATION),
    win32gui.LoadIcon(0, 32518),  # Shield-Icon
]

GLITCH_WORDS = [
    "MEMZ.EXE",
    "trats",
    "tniaP",
    "deltitnU",
    "ORANGE OVERDRIVE",
    "0xDEADBEEF",
    "GDI VORTEX",
    "MAXIMUM CHAOS",
]

DETAIL_SNIPPETS = [
    "how to code a virus in visual basic",
    "Google Search   Windows Internet Explorer",
    "1:33 AM   10/2/2017",
    "0x00401000  JMP EAX",
    "GDI32!BitBlt+0x1a4",
]


def get_intensity():
    with intensity_lock:
        return intensity_level


def set_intensity(val):
    global intensity_level
    with intensity_lock:
        intensity_level = max(0.0, min(1.0, val))


def is_paused():
    return pause_event.is_set()


def active_wait(seconds):
    """Wartet in kleinen Schritten und berücksichtigt ESC sowie Pause (F8)."""
    end_time = time.time() + seconds
    while not stop_event.is_set():
        while pause_event.is_set() and not stop_event.is_set():
            time.sleep(0.05)
        remaining = end_time - time.time()
        if remaining <= 0:
            break
        time.sleep(min(0.025, remaining))


def hotkey_listener():
    """Überwacht ESC (Beenden) und F8 (Pause/Fortsetzen)."""
    f8_was_down = False
    while not stop_event.is_set():
        if win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8000:
            stop_event.set()
            break

        f8_is_down = bool(win32api.GetAsyncKeyState(win32con.VK_F8) & 0x8000)
        if f8_is_down and not f8_was_down:
            if pause_event.is_set():
                pause_event.clear()
                print("[INFO] Effekte fortgesetzt (F8).")
            else:
                pause_event.set()
                print("[INFO] Effekte pausiert (F8). Erneut F8 zum Fortsetzen.")
        f8_was_down = f8_is_down
        time.sleep(0.025)


def intensity_controller():
    """
    Steigert die Gesamtintensität über 35 Sekunden stufenlos von 0.0 (harmloser Anfang)
    bis 1.0 (voller Overdrive).
    """
    duration = 35.0
    elapsed = 0.0
    last_phase = -1

    while not stop_event.is_set():
        if is_paused():
            time.sleep(0.05)
            continue

        lvl = min(1.0, elapsed / duration)
        set_intensity(lvl)

        # Phasen-Meldung in der Konsole ausgeben
        phase = int(lvl * 5)
        if phase != last_phase:
            labels = [
                "Phase 1/6: Harmloser Start (einzelne Cursor-Icons & Bytebeat)",
                "Phase 2/6: Erste Glitches & Scanlines",
                "Phase 3/6: Tunnel & Orange-Invertierung starten langsam",
                "Phase 4/6: Screen-Melt, Puzzle-Blöcke & Spiegelung",
                "Phase 5/6: Sinuswellen, Fake-Dialoge & Icon-Sturm",
                "Phase 6/6: MAXIMALER MEMZ-OVERDRIVE!",
            ]
            print(f"[{int(lvl * 100):3d}%] {labels[min(phase, 5)]}")
            last_phase = phase

        time.sleep(0.1)
        elapsed += 0.1


# ---------- Sound: Bytebeat (Stereo + Drums + Crossfade) ----------
RATE = 8000            # Abtastrate in Hz (klassisch für Bytebeat)
PHASE = 9              # Sekunden pro Formel
SOUND_SECONDS = 36     # Gesamtlänge der WAV (4 Formeln x 9 s), läuft danach in Schleife

def bytebeat(seconds, formulas):
    """Erzeugt eine WAV-Datei im Temp-Ordner und gibt den Pfad zurück."""
    samples = bytearray()
    for t in range(RATE * seconds):
        f = formulas[(t // (RATE * PHASE)) % len(formulas)]
        samples.append(f(t) & 255)
    pfad = os.path.join(tempfile.gettempdir(), "bytebeat_demo.wav")
    with wave.open(pfad, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(1)
        wf.setframerate(RATE)
        wf.writeframes(bytes(samples))
    return pfad

formeln = [
    lambda t: t * (t >> 5 | t >> 8) >> (t >> 16),
    lambda t: t * ((t >> 12 | t >> 8) & 63 & t >> 4),
    lambda t: (t * 5 & t >> 7) | (t * 3 & t >> 10),
    lambda t: int(t * (1 + (t >> 10 & 7)) * 0.5) ^ (t >> 6),
]

def effect_progressive_bytebeat():
    """Spielt den Bytebeat-Sound in Schleife. F8 pausiert, ESC beendet."""
    pfad = bytebeat(SOUND_SECONDS, formeln)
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
                    pfad,
                    winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP,
                )
                playing = True

            time.sleep(0.05)
    finally:
        winsound.PlaySound(None, winsound.SND_PURGE) 


# --- STUFE 1 (ab 0s): Ganz ruhiger Start ---

def effect_progressive_icons():
    """
    Startet mit 1 einzelnen Icon am Mauszeiger und steigert sich langsam zu einem
    rotierenden 6er-Ring + dichtem Warn-/Error-Icon-Teppich.
    """
    hdc = win32gui.GetDC(0)
    angle = 0.0
    try:
        while not stop_event.is_set():
            if is_paused():
                time.sleep(0.05)
                continue

            lvl = get_intensity()
            cx, cy = win32gui.GetCursorPos()

            if lvl < 0.15:
                # Am Anfang: Nur ein einzelnes Warn-Icon direkt am Mauszeiger
                win32gui.DrawIcon(hdc, cx - 16, cy - 16, ICON_WARN)
                active_wait(0.08)
            else:
                # Ring um die Maus wächst von 2 bis 6 Icons
                ring_count = 2 + int(lvl * 4)
                radius = int(30 + lvl * 30)
                for i in range(ring_count):
                    a = angle + i * (2 * math.pi / ring_count)
                    ix = int(cx + math.cos(a) * radius) - 16
                    iy = int(cy + math.sin(a) * radius) - 16
                    win32gui.DrawIcon(hdc, ix, iy, ICONS_ALL[i % len(ICONS_ALL)])

                # Zufällige Icons auf dem Screen nehmen mit lvl stark zu (0 bis 14 pro Tick)
                spam_count = int((lvl - 0.12) * 16)
                for _ in range(spam_count):
                    rx = random.randint(0, max(0, SW - 32))
                    ry = random.randint(0, max(0, SH - 32))
                    win32gui.DrawIcon(hdc, rx, ry, random.choice([ICON_WARN, ICON_ERR, ICON_WARN]))

                angle += 0.25 + lvl * 0.25
                active_wait(max(0.015, 0.06 - lvl * 0.045))
    finally:
        win32gui.ReleaseDC(0, hdc)


# --- STUFE 2 (ab 4s): Leichte Scanlines & kleine Glitches ---

def effect_progressive_scanlines():
    """Startet mit seltenen dünnen Linien und wird zu dichtem Scanline- & Rahmen-Flackern."""
    hdc = win32gui.GetDC(0)
    try:
        while not stop_event.is_set():
            if is_paused():
                time.sleep(0.05)
                continue

            lvl = get_intensity()
            repeats = 1 + int(lvl * 3)
            for _ in range(repeats):
                y = random.randint(0, max(0, SH - 4))
                brush = win32gui.CreateSolidBrush(random.choice([
                    win32api.RGB(255, 130, 0),
                    win32api.RGB(255, 200, 0),
                    win32api.RGB(0, 180, 255),
                ]))
                win32gui.FillRect(hdc, (0, y, SW, y + 2), brush)
                win32gui.DeleteObject(brush)

            if lvl > 0.35 and random.random() < lvl:
                rx = random.randint(10, max(11, SW - 180))
                ry = random.randint(10, max(11, SH - 100))
                rw = random.randint(80, 180)
                rh = random.randint(45, 100)
                frame_brush = win32gui.CreateSolidBrush(win32api.RGB(255, 110, 0))
                win32gui.FrameRect(hdc, (rx, ry, rx + rw, ry + rh), frame_brush)
                win32gui.DeleteObject(frame_brush)

            active_wait(max(0.025, 0.22 - lvl * 0.19))
    finally:
        win32gui.ReleaseDC(0, hdc)


# --- STUFE 3 (ab 8s): Tunnel & Blau/Orange-Invertierung ---

def effect_progressive_tunnel_orange():
    """
    Beginnt mit langsamem, sanftem Tunnel-Zoom und steigert sich zu schnellem
    Blau/Orange-Invertierungs-Tunnel.
    """
    hdc = win32gui.GetDC(0)
    step = 0
    try:
        win32gui.SetStretchBltMode(hdc, win32con.COLORONCOLOR)
        while not stop_event.is_set():
            if is_paused():
                time.sleep(0.05)
                continue

            lvl = get_intensity()
            # Rand wächst von sanften 1.5% auf starke 4.5%
            factor = 0.015 + lvl * 0.03
            mx = max(4, int(SW * factor))
            my = max(4, int(SH * factor))

            # Am Anfang nur normale Kopie, ab lvl > 0.35 Wechsel auf Blau/Orange-Invertierung
            if lvl > 0.35 and (step % 2 == 1):
                rop = win32con.NOTSRCCOPY
            else:
                rop = win32con.SRCCOPY

            win32gui.StretchBlt(
                hdc,
                mx,
                my,
                max(1, SW - 2 * mx),
                max(1, SH - 2 * my),
                hdc,
                0,
                0,
                SW,
                SH,
                rop,
            )

            # Ab lvl > 0.55 kommen kräftige Orange-Farbpulse dazu
            if lvl > 0.55 and (step % 3 == 0):
                brush = win32gui.CreateSolidBrush(win32api.RGB(255, 115, 0))
                old_brush = win32gui.SelectObject(hdc, brush)
                win32gui.PatBlt(hdc, 0, 0, SW, SH, win32con.PATINVERT)
                win32gui.SelectObject(hdc, old_brush)
                win32gui.DeleteObject(brush)

            step += 1
            active_wait(max(0.055, 0.28 - lvl * 0.22))
    finally:
        win32gui.ReleaseDC(0, hdc)


# --- STUFE 4 (ab 13s): Puzzle-Blöcke & Orange-Balken ---

def effect_progressive_puzzle_orange():
    """Startet mit kleinen Block-Verschiebungen und eskaliert zu großen invertierten Blöcken."""
    hdc = win32gui.GetDC(0)
    try:
        while not stop_event.is_set():
            if is_paused():
                time.sleep(0.05)
                continue

            lvl = get_intensity()
            max_w = max(80, int(SW * (0.12 + lvl * 0.25)))
            max_h = max(40, int(SH * (0.08 + lvl * 0.20)))
            bw = random.randint(60, max_w)
            bh = random.randint(30, max_h)

            sx = random.randint(0, max(0, SW - bw))
            sy = random.randint(0, max(0, SH - bh))
            dx = random.randint(0, max(0, SW - bw))
            dy = random.randint(0, max(0, SH - bh))

            rop = win32con.SRCCOPY if lvl < 0.5 else random.choice([win32con.SRCCOPY, win32con.NOTSRCCOPY])
            win32gui.BitBlt(hdc, dx, dy, bw, bh, hdc, sx, sy, rop)

            if lvl > 0.45:
                orange_brush = win32gui.CreateSolidBrush(win32api.RGB(255, 110, 0))
                old_brush = win32gui.SelectObject(hdc, orange_brush)
                bx = random.randint(0, max(0, SW - 120))
                by = random.randint(0, max(0, SH - 40))
                win32gui.PatBlt(
                    hdc,
                    bx,
                    by,
                    random.randint(120, max(121, int(SW * (0.2 + lvl * 0.35)))),
                    random.randint(15, 55),
                    win32con.PATINVERT,
                )
                win32gui.SelectObject(hdc, old_brush)
                win32gui.DeleteObject(orange_brush)

            active_wait(max(0.02, 0.16 - lvl * 0.14))
    finally:
        win32gui.ReleaseDC(0, hdc)


# --- STUFE 5 (ab 18s): Screen Melt ---

def effect_progressive_melt():
    """Startet mit langsamem Schmelzen und wird zu einem schnellen Pixel-Wasserfall."""
    hdc = win32gui.GetDC(0)
    try:
        while not stop_event.is_set():
            if is_paused():
                time.sleep(0.05)
                continue

            lvl = get_intensity()
            strips = 1 + int(lvl * 5)
            for _ in range(strips):
                if stop_event.is_set() or is_paused():
                    break
                x = random.randint(0, max(0, SW - 1))
                w = random.randint(14, int(35 + lvl * 65))
                y_offset = random.randint(6, int(15 + lvl * 32))
                if SH - y_offset > 0:
                    win32gui.BitBlt(hdc, x, y_offset, w, SH - y_offset, hdc, x, 0, win32con.SRCCOPY)

            active_wait(max(0.005, 0.03 - lvl * 0.025))
    finally:
        win32gui.ReleaseDC(0, hdc)


# --- STUFE 6 (ab 22s): Spiegelung (trats / tniaP) ---

def effect_progressive_mirror():
    """Spiegelt den Bildschirm erst selten horizontal, später schnell horizontal & vertikal."""
    hdc = win32gui.GetDC(0)
    mode = 0
    try:
        while not stop_event.is_set():
            if is_paused():
                time.sleep(0.05)
                continue

            lvl = get_intensity()
            if lvl < 0.78 or mode % 2 == 0:
                win32gui.StretchBlt(hdc, SW - 1, 0, -SW, SH, hdc, 0, 0, SW, SH, win32con.SRCCOPY)
            else:
                win32gui.StretchBlt(hdc, 0, SH - 1, SW, -SH, hdc, 0, 0, SW, SH, win32con.SRCCOPY)

            mode += 1
            active_wait(max(0.85, 2.6 - lvl * 1.7))
    finally:
        win32gui.ReleaseDC(0, hdc)


# --- STUFE 7 (ab 26s): Sinuswelle & Fake-Dialoge & Glitch-Texte ---

def effect_progressive_sine_wave():
    """Sinuswelle wächst von sanftem Wackeln zu starker Wellenverzerrung."""
    hdc = win32gui.GetDC(0)
    phase = 0.0
    try:
        while not stop_event.is_set():
            if is_paused():
                time.sleep(0.05)
                continue

            lvl = get_intensity()
            amp = 8 + lvl * 24
            for y in range(0, SH, 14):
                if stop_event.is_set() or is_paused():
                    break
                offset = int(math.sin(phase + y * 0.038) * amp)
                win32gui.BitBlt(hdc, offset, y, SW, 14, hdc, 0, y, win32con.SRCCOPY)

            phase += 0.35 + lvl * 0.25
            active_wait(max(0.018, 0.045 - lvl * 0.025))
    finally:
        win32gui.ReleaseDC(0, hdc)


def effect_progressive_dialogs_and_text():
    """Zeichnet im Finale Fake-Dialoge, Glitch-Wörter und Screenshot-Details über den Screen."""
    hdc = win32gui.GetDC(0)

    lf_big = win32gui.LOGFONT()
    lf_big.lfHeight = 32
    lf_big.lfWeight = win32con.FW_BOLD
    lf_big.lfFaceName = "Consolas"
    hfont_big = win32gui.CreateFontIndirect(lf_big)

    lf_small = win32gui.LOGFONT()
    lf_small.lfHeight = 16
    lf_small.lfWeight = win32con.FW_BOLD
    lf_small.lfFaceName = "Tahoma"
    hfont_small = win32gui.CreateFontIndirect(lf_small)

    old_font = win32gui.SelectObject(hdc, hfont_small)

    try:
        while not stop_event.is_set():
            if is_paused():
                time.sleep(0.05)
                continue

            lvl = get_intensity()

            # Fake-Dialog-Box
            bx = random.randint(20, max(21, SW - 250))
            by = random.randint(20, max(21, SH - 110))
            bw, bh = 225, 86

            gray_brush = win32gui.CreateSolidBrush(win32api.RGB(236, 233, 216))
            blue_brush = win32gui.CreateSolidBrush(win32api.RGB(0, 84, 227))
            orange_brush = win32gui.CreateSolidBrush(win32api.RGB(255, 120, 0))

            win32gui.FillRect(hdc, (bx, by, bx + bw, by + bh), gray_brush)
            win32gui.FillRect(hdc, (bx, by, bx + bw, by + 22), blue_brush)
            win32gui.FillRect(hdc, (bx + 150, by + 50, bx + 205, by + 74), orange_brush)

            win32gui.SelectObject(hdc, hfont_small)
            win32gui.SetBkMode(hdc, win32con.TRANSPARENT)
            win32gui.SetTextColor(hdc, win32api.RGB(255, 255, 255))
            win32gui.ExtTextOut(hdc, bx + 8, by + 3, 0, None, random.choice(["lol", "MEMZ", "0xFF"]))

            win32gui.SetTextColor(hdc, win32api.RGB(0, 0, 0))
            win32gui.ExtTextOut(hdc, bx + 12, by + 30, 0, None, "Still using this computer?")

            win32gui.SetTextColor(hdc, win32api.RGB(255, 255, 255))
            win32gui.ExtTextOut(hdc, bx + 166, by + 54, 0, None, "OK")

            win32gui.DeleteObject(gray_brush)
            win32gui.DeleteObject(blue_brush)
            win32gui.DeleteObject(orange_brush)

            # Ab 85% Intensität zusätzlich große Glitch-Wörter & Detail-Schnipsel
            if lvl > 0.85:
                win32gui.SelectObject(hdc, hfont_big)
                word = random.choice(GLITCH_WORDS)
                tx = random.randint(20, max(21, SW - 320))
                ty = random.randint(20, max(21, SH - 60))
                win32gui.SetTextColor(hdc, random.choice([
                    win32api.RGB(255, 115, 0),
                    win32api.RGB(0, 220, 255),
                    win32api.RGB(255, 220, 0),
                ]))
                win32gui.ExtTextOut(hdc, tx, ty, 0, None, word)

                win32gui.SelectObject(hdc, hfont_small)
                snippet = random.choice(DETAIL_SNIPPETS)
                sx = random.randint(20, max(21, SW - 340))
                sy = random.randint(20, max(21, SH - 40))
                win32gui.SetTextColor(hdc, win32api.RGB(255, 230, 140))
                win32gui.ExtTextOut(hdc, sx, sy, 0, None, snippet)

            active_wait(max(0.12, 0.45 - lvl * 0.3))
    finally:
        win32gui.SelectObject(hdc, old_font)
        win32gui.DeleteObject(hfont_big)
        win32gui.DeleteObject(hfont_small)
        win32gui.ReleaseDC(0, hdc)


def cleanup_screen():
    """Setzt den gesamten Desktop nach ESC sauber zurück."""
    win32gui.InvalidateRect(0, None, True)
    win32gui.UpdateWindow(0)


def main():
    print("MEMZ GDI PROGRESSIVE gestartet! Steigert sich über 35 Sekunden von ruhig bis Overdrive.")
    print("Steuerung: F8 = Pause/Weiter | ESC = Sofort beenden")

    result = win32api.MessageBox(
        0,
        "Startet die harmlose MEMZ-GDI-Show mit langsamer Steigerung:\n\n"
        "- Beginnt ganz ruhig (einzelnes Cursor-Icon & Bytebeat-Sound)\n"
        "- Steigert sich über 35 Sekunden immer weiter bis zum vollen Blau/Orange-Overdrive\n\n"
        "Steuerung:\n"
        "- F8: Pausieren / Fortsetzen\n"
        "- ESC: Sofort stoppen und Bildschirm zurücksetzen\n\n"
        "Starten?",
        "MEMZ GDI Progressive (Harmlos)",
        win32con.MB_YESNO | win32con.MB_ICONINFORMATION,
    )

    if result != win32con.IDYES:
        sys.exit(0)

    threading.Thread(target=hotkey_listener, daemon=True).start()
    threading.Thread(target=intensity_controller, daemon=True).start()

    # Gestaffelter Einstieg + kontinuierliche Intensitätssteigerung
    stages = [
        (0.0, effect_progressive_bytebeat),
        (0.0, effect_progressive_icons),
        (4.0, effect_progressive_scanlines),
        (8.0, effect_progressive_tunnel_orange),
        (13.0, effect_progressive_puzzle_orange),
        (18.0, effect_progressive_melt),
        (22.0, effect_progressive_mirror),
        (26.0, effect_progressive_sine_wave),
        (29.0, effect_progressive_dialogs_and_text),
    ]

    elapsed = 0.0
    stage_idx = 0

    try:
        while not stop_event.is_set():
            if is_paused():
                time.sleep(0.05)
                continue

            while stage_idx < len(stages) and elapsed >= stages[stage_idx][0]:
                threading.Thread(target=stages[stage_idx][1], daemon=True).start()
                stage_idx += 1

            time.sleep(0.05)
            elapsed += 0.05

    finally:
        stop_event.set()
        winsound.PlaySound(None, winsound.SND_PURGE)
        time.sleep(0.25)
        cleanup_screen()


if __name__ == "__main__":
    main()
