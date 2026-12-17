import ctypes
import math
import os
import random
import tempfile
import time
import wave
import winsound
import win32api
import win32con
import win32gui

# DPI-Skalierung aktivieren, damit die echte Bildschirmauflösung erfasst wird
try:
    ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass

WIDTH = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
HEIGHT = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
LAUFZEIT_SEKUNDEN = 120.0  # Feste Zeitbegrenzung: 2 Minuten
MUSIK = True  # Bytebeat-Sound an/aus

NEON_FARBEN = [
    win32api.RGB(0, 255, 255),    # Cyan
    win32api.RGB(255, 0, 180),    # Magenta
    win32api.RGB(120, 255, 40),   # Neon-Grün
    win32api.RGB(255, 190, 0),    # Goldgelb
    win32api.RGB(140, 80, 255),   # Elektro-Violett
    win32api.RGB(255, 50, 50),    # Signal-Rot
]

# ================= SOUND: BYTEBEAT =================
RATE = 8000            # Abtastrate in Hz (klassisch für Bytebeat)
PHASE = 9              # Sekunden pro Formel
SOUND_SECONDS = 36     # 4 Formeln x 9 s, läuft danach in Schleife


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


def sound_starten():
    """Erzeugt die WAV und spielt sie asynchron in Endlosschleife."""
    pfad = bytebeat(SOUND_SECONDS, formeln)
    winsound.PlaySound(
        pfad, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP
    )


def sound_stoppen():
    winsound.PlaySound(None, winsound.SND_PURGE)


# ================= WARNUNG =================
def warnfenster_anzeigen() -> bool:
    """Zeigt ein eigenes Warnfenster an und gibt True zurück, wenn gestartet wird."""
    text = (
        "WARNUNG – VISUELLE / EPILEPSIE-EFFEKTE\n\n"
        "Dieses Skript erzeugt schnelle Lichtblitze, starke Kontrastwechsel "
        "und flackernde Muster, dazu laute Bytebeat-Musik.\n"
        "Bei photosensitiver Epilepsie oder Lichtempfindlichkeit kann dies "
        "Anfälle oder Unwohlsein auslösen.\n\n"
        "Wichtige Hinweise:\n"
        "• Das Skript macht kein System kaputt und löscht nichts.\n"
        "• Alle Effekte sind nur temporär auf dem Bildschirm.\n"
        "• Feste Laufzeit: 2 Minuten (120 Sekunden).\n"
        "• Sofortiger Abbruch jederzeit mit ESC oder Strg + C.\n\n"
        "Möchtest du die Effekte jetzt starten?"
    )
    antwort = win32api.MessageBox(
        0,
        text,
        "Warnung – Visuelle Effekte (2 Min.)",
        win32con.MB_YESNO | win32con.MB_ICONWARNING | win32con.MB_TOPMOST,
    )
    return antwort == win32con.IDYES


def bildschirm_auffrischen():
    """Erzwingt ein Neuzeichnen des Desktops, damit Effekte nicht dauerhaft festkleben."""
    try:
        desktop_hwnd = win32gui.GetDesktopWindow()
        win32gui.InvalidateRect(0, None, True)
        if desktop_hwnd:
            try:
                win32gui.UpdateWindow(desktop_hwnd)
            except win32gui.error:
                pass
        win32gui.RedrawWindow(
            0,
            None,
            None,
            win32con.RDW_INVALIDATE | win32con.RDW_ALLCHILDREN | win32con.RDW_UPDATENOW,
        )
    except win32gui.error:
        pass


# ================= EFFEKTE =================
def effekt_invertieren(hdc):
    """Invertiert den gesamten Bildschirm."""
    win32gui.PatBlt(hdc, 0, 0, WIDTH, HEIGHT, win32con.PATINVERT)


def effekt_farb_blitz(hdc):
    """Überlagert den Bildschirm mit einer kräftigen Neonfarbe per PATINVERT."""
    farbe = random.choice(NEON_FARBEN)
    brush = win32gui.CreateSolidBrush(farbe)
    old_brush = win32gui.SelectObject(hdc, brush)
    try:
        win32gui.PatBlt(hdc, 0, 0, WIDTH, HEIGHT, win32con.PATINVERT)
    finally:
        win32gui.SelectObject(hdc, old_brush)
        win32gui.DeleteObject(brush)


def effekt_kaleidoskop_quad(hdc):
    """Spiegelt einen zentralen Quadranten in alle vier Richtungen."""
    qw = max(140, min(WIDTH // 4, 480))
    qh = max(140, min(HEIGHT // 4, 360))
    cx = WIDTH // 2
    cy = HEIGHT // 2

    # Basis-Quadrant oben links
    x0 = cx - qw
    y0 = cy - qh

    # Rechts spiegeln
    win32gui.StretchBlt(hdc, cx + qw, y0, -qw, qh, hdc, x0, y0, qw, qh, win32con.SRCCOPY)
    # Unten links spiegeln
    win32gui.StretchBlt(hdc, x0, cy + qh, qw, -qh, hdc, x0, y0, qw, qh, win32con.SRCCOPY)
    # Unten rechts spiegeln
    win32gui.StretchBlt(
        hdc, cx + qw, cy + qh, -qw, -qh, hdc, x0, y0, qw, qh, win32con.SRCCOPY
    )


def effekt_zoom_puls(hdc, elapsed: float):
    """Zoomt den Bildschirminhalt harmonisch mit einer Sinuswelle."""
    welle = math.sin(elapsed * 4.5)
    zoom = 0.022 * welle
    margin_x = int(WIDTH * zoom)
    margin_y = int(HEIGHT * zoom)

    dst_x = margin_x
    dst_y = margin_y
    dst_w = max(120, WIDTH - 2 * margin_x)
    dst_h = max(120, HEIGHT - 2 * margin_y)

    win32gui.StretchBlt(
        hdc, dst_x, dst_y, dst_w, dst_h, hdc, 0, 0, WIDTH, HEIGHT, win32con.SRCCOPY
    )


def effekt_chromatic_glitch(hdc, intensitaet: float = 1.0):
    """Erzeugt versetzte Glitch-Bänder und invertierte Blöcke mit sauberem Puffer."""
    mem_dc = win32gui.CreateCompatibleDC(hdc)
    bitmap = win32gui.CreateCompatibleBitmap(hdc, WIDTH, HEIGHT)
    old_bmp = win32gui.SelectObject(mem_dc, bitmap)

    try:
        # Aktuellen Bildschirminhalt einmalig in den Speicherpuffer kopieren
        win32gui.BitBlt(mem_dc, 0, 0, WIDTH, HEIGHT, hdc, 0, 0, win32con.SRCCOPY)

        baender = int(6 * intensitaet)
        for _ in range(max(2, baender)):
            h = random.randint(14, 52)
            y = random.randint(0, max(1, HEIGHT - h))
            dx = random.randint(-45, 45)
            win32gui.BitBlt(hdc, dx, y, WIDTH, h, mem_dc, 0, y, win32con.SRCCOPY)

        bloecke = int(5 * intensitaet)
        for _ in range(max(2, bloecke)):
            w = random.randint(80, 260)
            h = random.randint(60, 200)
            sx = random.randint(0, max(1, WIDTH - w))
            sy = random.randint(0, max(1, HEIGHT - h))
            dx = random.randint(0, max(1, WIDTH - w))
            dy = random.randint(0, max(1, HEIGHT - h))
            win32gui.BitBlt(hdc, dx, dy, w, h, mem_dc, sx, sy, win32con.SRCINVERT)
    finally:
        win32gui.SelectObject(mem_dc, old_bmp)
        win32gui.DeleteObject(bitmap)
        win32gui.DeleteDC(mem_dc)


def effekt_wellen_streifen(hdc, elapsed: float):
    """Verschiebt horizontale Zeilen sinusförmig für einen Wasser-/Signalwellen-Effekt."""
    streifen_hoehe = 14
    for y in range(0, HEIGHT, streifen_hoehe):
        h = min(streifen_hoehe, HEIGHT - y)
        dx = int(math.sin(elapsed * 10.0 + y * 0.04) * 34)
        if dx >= 0:
            win32gui.BitBlt(hdc, dx, y, WIDTH - dx, h, hdc, 0, y, win32con.SRCCOPY)
        else:
            win32gui.BitBlt(hdc, 0, y, WIDTH + dx, h, hdc, -dx, y, win32con.SRCCOPY)


def effekt_melt(hdc, intensitaet: float = 1.0):
    """Lässt vertikale Streifen wie geschmolzen nach unten gleiten."""
    anzahl = int(15 * intensitaet)
    for _ in range(max(4, anzahl)):
        w = random.randint(10, 40)
        x = random.randint(0, max(1, WIDTH - w))
        versatz_y = random.randint(8, max(12, int(36 * intensitaet)))
        if HEIGHT > versatz_y + 10:
            win32gui.BitBlt(
                hdc,
                x,
                versatz_y,
                w,
                HEIGHT - versatz_y,
                hdc,
                x,
                0,
                win32con.SRCCOPY,
            )


def effekt_neon_ringe_und_strahlen(hdc, elapsed: float):
    """Zeichnet pulsierende Ringe und Strahlen um die Bildschirmmitte im XOR-Modus."""
    cx = WIDTH // 2
    cy = HEIGHT // 2
    farbe = random.choice(NEON_FARBEN)
    pen = win32gui.CreatePen(win32con.PS_SOLID, 3, farbe)
    null_brush = win32gui.GetStockObject(win32con.NULL_BRUSH)
    old_pen = win32gui.SelectObject(hdc, pen)
    old_brush = win32gui.SelectObject(hdc, null_brush)
    old_rop = win32gui.SetROP2(hdc, win32con.R2_XORPEN)

    try:
        basis_radius = int(60 + (math.sin(elapsed * 6.0) + 1.0) * 140)
        for i in range(3):
            r = basis_radius + i * 55
            win32gui.Ellipse(hdc, cx - r, cy - r, cx + r, cy + r)

        # Rotierende Strahlen
        strahlen = 8
        winkel_offset = elapsed * 2.5
        laenge = max(WIDTH, HEIGHT) // 2
        for k in range(strahlen):
            winkel = winkel_offset + (2 * math.pi * k / strahlen)
            ex = int(cx + math.cos(winkel) * laenge)
            ey = int(cy + math.sin(winkel) * laenge)
            win32gui.MoveToEx(hdc, cx, cy)
            win32gui.LineTo(hdc, ex, ey)
    finally:
        win32gui.SetROP2(hdc, old_rop)
        win32gui.SelectObject(hdc, old_brush)
        win32gui.SelectObject(hdc, old_pen)
        win32gui.DeleteObject(pen)


def effekt_scanline_strobe(hdc, elapsed: float):
    """Erzeugt schnelle horizontale Rasterlinien."""
    abstand = 6
    start_y = int(elapsed * 30) % abstand
    for y in range(start_y, HEIGHT, abstand):
        if y + 2 <= HEIGHT:
            win32gui.BitBlt(hdc, 0, y, WIDTH, 2, hdc, 0, y, win32con.SRCINVERT)


def phase_konfiguration(elapsed: float):
    """Bestimmt Tempo, Intensität und aktive Effekte über 120 Sekunden."""
    if elapsed < 30.0:
        return {
            "name": "Phase 1: Glitch-Bänder, Wellen & Kaleidoskop",
            "pause": 0.08,
            "intensitaet": 0.85,
            "pool": [
                effekt_chromatic_glitch,
                effekt_wellen_streifen,
                effekt_kaleidoskop_quad,
                effekt_zoom_puls,
            ],
        }
    elif elapsed < 75.0:
        return {
            "name": "Phase 2: Melt, Zoom-Puls & Neon-Ringe",
            "pause": 0.058,
            "intensitaet": 1.15,
            "pool": [
                effekt_melt,
                effekt_zoom_puls,
                effekt_neon_ringe_und_strahlen,
                effekt_chromatic_glitch,
                effekt_farb_blitz,
            ],
        }
    elif elapsed < 105.0:
        return {
            "name": "Phase 3: High-Tempo Strobe, Invert & Vektoren",
            "pause": 0.04,
            "intensitaet": 1.35,
            "pool": [
                effekt_invertieren,
                effekt_farb_blitz,
                effekt_scanline_strobe,
                effekt_neon_ringe_und_strahlen,
                effekt_wellen_streifen,
                effekt_melt,
            ],
        }
    else:
        return {
            "name": "Phase 4: Finale – Symmetrie & Harmonischer Ausklang",
            "pause": 0.075,
            "intensitaet": 0.9,
            "pool": [
                effekt_kaleidoskop_quad,
                effekt_zoom_puls,
                effekt_scanline_strobe,
                effekt_farb_blitz,
            ],
        }


def main():
    if not warnfenster_anzeigen():
        print("Start im Warnfenster abgebrochen.")
        return

    print("Bestätigt. Start in 2 Sekunden... (Abbruch jederzeit mit ESC oder Strg+C)")
    time.sleep(2)

    if MUSIK:
        sound_starten()  # WAV erzeugen (ca. 1 s) und Loop starten

    hdc = win32gui.GetDC(0)
    startzeit = time.monotonic()  # Timer erst nach dem Erzeugen der WAV
    letzter_refresh = startzeit
    letzte_phase = ""

    try:
        while True:
            jetzt = time.monotonic()
            elapsed = jetzt - startzeit
            verbleibend = LAUFZEIT_SEKUNDEN - elapsed

            if verbleibend <= 0:
                print("\nZeitlimit von 2 Minuten (120s) erreicht – beende sauber.")
                break

            if win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8000:
                print("\nVorzeitig abgebrochen durch ESC-Taste.")
                break

            cfg = phase_konfiguration(elapsed)
            if cfg["name"] != letzte_phase:
                letzte_phase = cfg["name"]
                print(f"\n[{int(elapsed)}s / 120s] {letzte_phase}")

            effekt = random.choice(cfg["pool"])

            if effekt in (
                effekt_zoom_puls,
                effekt_wellen_streifen,
                effekt_neon_ringe_und_strahlen,
                effekt_scanline_strobe,
            ):
                effekt(hdc, elapsed)
            elif effekt in (effekt_chromatic_glitch, effekt_melt):
                effekt(hdc, cfg["intensitaet"])
            else:
                effekt(hdc)

            if (jetzt - letzter_refresh) >= 2.8:
                bildschirm_auffrischen()
                letzter_refresh = jetzt

            schlaf = min(
                cfg["pause"],
                max(0.0, LAUFZEIT_SEKUNDEN - (time.monotonic() - startzeit)),
            )
            if schlaf > 0:
                time.sleep(schlaf)

    except KeyboardInterrupt:
        print("\nVorzeitig abgebrochen durch Strg+C.")
    finally:
        sound_stoppen()
        win32gui.ReleaseDC(0, hdc)
        bildschirm_auffrischen()
        gesamtdauer = min(LAUFZEIT_SEKUNDEN, time.monotonic() - startzeit)
        print(f"Fertig nach {gesamtdauer:.1f} Sekunden. Bildschirm zurückgesetzt.")


if __name__ == "__main__":
    main()
