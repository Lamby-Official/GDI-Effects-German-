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
LAUFZEIT_SEKUNDEN = 10000000000000000000000000000000  # praktisch unbegrenzt, Abbruch mit ESC
MUSIK = True  # Bytebeat-Sound an/aus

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
        "Wichtige Infos:\n"
        "• Das Skript macht kein System kaputt und löscht nichts.\n"
        "• Alle Effekte sind nur temporär auf dem Bildschirm.\n"
        "• Abbruch jederzeit mit der ESC-Taste.\n\n"
        "Möchtest du die Effekte jetzt starten?"
    )
    antwort = win32api.MessageBox(
        0,
        text,
        "Warnung – Visuelle Effekte",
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
    """Überlagert den Bildschirm mit einem zufälligen Farbton per PATINVERT."""
    farbe = win32api.RGB(
        random.randint(0, 255),
        random.randint(0, 255),
        random.randint(0, 255),
    )
    brush = win32gui.CreateSolidBrush(farbe)
    old_brush = win32gui.SelectObject(hdc, brush)
    try:
        win32gui.PatBlt(hdc, 0, 0, WIDTH, HEIGHT, win32con.PATINVERT)
    finally:
        win32gui.SelectObject(hdc, old_brush)
        win32gui.DeleteObject(brush)


def effekt_crt_scanlines(hdc, elapsed: float):
    """Erzeugt horizontale CRT-Streifen und leichten RGB/XOR-Versatz."""
    abstand = 8
    offset_phase = int(elapsed * 20) % abstand
    for y in range(offset_phase, HEIGHT, abstand):
        if y + 2 <= HEIGHT:
            win32gui.BitBlt(hdc, 0, y, WIDTH, 2, hdc, 0, y, win32con.SRCINVERT)

    # Zusätzlicher horizontaler Versatz eines zufälligen Bandes
    band_y = random.randint(0, max(1, HEIGHT - 60))
    band_h = random.randint(16, 55)
    shift_x = random.randint(-35, 35)
    if shift_x >= 0:
        win32gui.BitBlt(
            hdc, shift_x, band_y, WIDTH - shift_x, band_h, hdc, 0, band_y, win32con.SRCCOPY
        )
    else:
        win32gui.BitBlt(
            hdc, 0, band_y, WIDTH + shift_x, band_h, hdc, -shift_x, band_y, win32con.SRCCOPY
        )


def effekt_kaleidoskop(hdc):
    """Spiegelt einen großen Bildschirmausschnitt symmetrisch über die Mitte."""
    halb_w = max(120, WIDTH // 4)
    halb_h = max(120, HEIGHT // 4)
    cx = WIDTH // 2
    cy = HEIGHT // 2

    # Linke Hälfte nach rechts gespiegelt kopieren
    win32gui.StretchBlt(
        hdc,
        cx + halb_w,
        cy - halb_h,
        -halb_w,
        halb_h * 2,
        hdc,
        cx - halb_w,
        cy - halb_h,
        halb_w,
        halb_h * 2,
        win32con.SRCCOPY,
    )


def effekt_tunnel(hdc, intensitaet: float = 1.0):
    """Zieht den Bildschirminhalt nach innen oder außen für einen Tunnel-Effekt."""
    zoom_faktor = random.choice([0.025, -0.02]) * max(0.5, intensitaet)
    margin_x = int(WIDTH * zoom_faktor)
    margin_y = int(HEIGHT * zoom_faktor)

    dst_x = margin_x
    dst_y = margin_y
    dst_w = max(100, WIDTH - 2 * margin_x)
    dst_h = max(100, HEIGHT - 2 * margin_y)

    win32gui.StretchBlt(
        hdc,
        dst_x,
        dst_y,
        dst_w,
        dst_h,
        hdc,
        0,
        0,
        WIDTH,
        HEIGHT,
        win32con.SRCCOPY,
    )


def effekt_melt(hdc, intensitaet: float = 1.0):
    """Lässt vertikale Streifen wie geschmolzen nach unten gleiten."""
    anzahl = int(16 * intensitaet)
    for _ in range(max(4, anzahl)):
        w = random.randint(10, 44)
        x = random.randint(0, max(1, WIDTH - w))
        versatz_y = random.randint(8, max(12, int(34 * intensitaet)))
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


def effekt_wellen_streifen(hdc, elapsed: float):
    """Verschiebt horizontale Zeilen sinusförmig nach links und rechts."""
    streifen_hoehe = 16
    for y in range(0, HEIGHT, streifen_hoehe):
        h = min(streifen_hoehe, HEIGHT - y)
        dx = int(math.sin(elapsed * 9.0 + y * 0.035) * 32)
        if dx >= 0:
            win32gui.BitBlt(hdc, dx, y, WIDTH - dx, h, hdc, 0, y, win32con.SRCCOPY)
        else:
            win32gui.BitBlt(
                hdc, 0, y, WIDTH + dx, h, hdc, -dx, y, win32con.SRCCOPY
            )


def effekt_glitch_bloecke(hdc, intensitaet: float = 1.0):
    """Kopiert zufällige Rechtecke an andere Stellen und invertiert sie."""
    anzahl = int(9 * intensitaet)
    for _ in range(max(3, anzahl)):
        w = random.randint(70, 300)
        h = random.randint(70, 300)
        src_x = random.randint(0, max(1, WIDTH - w))
        src_y = random.randint(0, max(1, HEIGHT - h))
        dst_x = random.randint(0, max(1, WIDTH - w))
        dst_y = random.randint(0, max(1, HEIGHT - h))

        win32gui.BitBlt(
            hdc,
            dst_x,
            dst_y,
            w,
            h,
            hdc,
            src_x,
            src_y,
            win32con.SRCINVERT,
        )


def effekt_geometrie_blitze(hdc):
    """Zeichnet zufällige geometrische Formen mit invertierender XOR-Logik."""
    for _ in range(7):
        farbe = win32api.RGB(
            random.randint(0, 255),
            random.randint(0, 255),
            random.randint(0, 255),
        )
        brush = win32gui.CreateSolidBrush(farbe)
        pen = win32gui.CreatePen(win32con.PS_SOLID, 3, farbe)
        old_brush = win32gui.SelectObject(hdc, brush)
        old_pen = win32gui.SelectObject(hdc, pen)
        old_rop = win32gui.SetROP2(hdc, win32con.R2_XORPEN)

        try:
            x1 = random.randint(0, WIDTH)
            y1 = random.randint(0, HEIGHT)
            x2 = random.randint(0, WIDTH)
            y2 = random.randint(0, HEIGHT)
            left, right = min(x1, x2), max(x1, x2)
            top, bottom = min(y1, y2), max(y1, y2)

            modus = random.choice(["rect", "ellipse", "line"])
            if modus == "rect":
                win32gui.Rectangle(hdc, left, top, right, bottom)
            elif modus == "ellipse":
                win32gui.Ellipse(hdc, left, top, right, bottom)
            else:
                win32gui.MoveToEx(hdc, x1, y1)
                win32gui.LineTo(hdc, x2, y2)
        finally:
            win32gui.SetROP2(hdc, old_rop)
            win32gui.SelectObject(hdc, old_pen)
            win32gui.SelectObject(hdc, old_brush)
            win32gui.DeleteObject(pen)
            win32gui.DeleteObject(brush)


def phase_konfiguration(elapsed: float):
    """Bestimmt Tempo, Intensität und aktive Effekte je nach Zeit."""
    if elapsed < 30.0:
        return {
            "name": "Phase 1: CRT-Signal, Wellen & Kaleidoskop",
            "pause": 0.085,
            "intensitaet": 0.85,
            "pool": [
                effekt_crt_scanlines,
                effekt_wellen_streifen,
                effekt_kaleidoskop,
                effekt_glitch_bloecke,
                effekt_farb_blitz,
            ],
        }
    elif elapsed < 75.0:
        return {
            "name": "Phase 2: Melt, Tunnel & Invertierung",
            "pause": 0.06,
            "intensitaet": 1.15,
            "pool": [
                effekt_melt,
                effekt_tunnel,
                effekt_invertieren,
                effekt_kaleidoskop,
                effekt_glitch_bloecke,
                effekt_farb_blitz,
            ],
        }
    elif elapsed < 105.0:
        return {
            "name": "Phase 3: High-Tempo Strobe & XOR-Geometrie",
            "pause": 0.042,
            "intensitaet": 1.35,
            "pool": [
                effekt_invertieren,
                effekt_farb_blitz,
                effekt_geometrie_blitze,
                effekt_crt_scanlines,
                effekt_wellen_streifen,
                effekt_melt,
            ],
        }
    else:
        return {
            "name": "Phase 4: Ausklang & Symmetrie",
            "pause": 0.075,
            "intensitaet": 0.9,
            "pool": [
                effekt_kaleidoskop,
                effekt_tunnel,
                effekt_crt_scanlines,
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
                print("\nZeitlimit erreicht – beende sauber.")
                break

            if win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8000:
                print("\nVorzeitig abgebrochen durch ESC-Taste.")
                break

            cfg = phase_konfiguration(elapsed)
            if cfg["name"] != letzte_phase:
                letzte_phase = cfg["name"]
                print(f"\n[{int(elapsed)}s] {letzte_phase}")

            effekt = random.choice(cfg["pool"])

            if effekt in (effekt_crt_scanlines, effekt_wellen_streifen):
                effekt(hdc, elapsed)
            elif effekt in (effekt_tunnel, effekt_melt, effekt_glitch_bloecke):
                effekt(hdc, cfg["intensitaet"])
            else:
                effekt(hdc)

            if (jetzt - letzter_refresh) >= 3.0:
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
