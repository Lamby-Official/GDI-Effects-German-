# pip install pywin32
import ctypes, random, time, math, threading, winsound
import os, tempfile, wave
import win32gui, win32api, win32con
from ctypes import wintypes

ctypes.windll.user32.SetProcessDPIAware()
gdi32 = ctypes.windll.gdi32
user32 = ctypes.windll.user32
user32.LoadCursorW.restype = ctypes.c_void_p
user32.CopyImage.restype = ctypes.c_void_p
user32.CopyImage.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int,
                             ctypes.c_int, ctypes.c_uint]
user32.SetSystemCursor.argtypes = [ctypes.c_void_p, ctypes.c_uint]

# ================= EINSTELLUNGEN =================
MUSIK = True               # Bytebeat-Sound an/aus
MAUS_ZITTERN = True        # Mauszeiger zittert (nur im Chaos)
MAUS_SPUR = True           # Icon-Spur um den Mauszeiger (nur im Chaos)
MAUS_CURSOR_TAUSCH = True  # Zeiger-Form wechselt (nur im Chaos, wird am Ende zurückgesetzt)
GESAMT_DAUER = 1000
CHAOS_START = 70           # muss zur letzten Phase in PHASEN passen

# ================= WARNUNG =================
MB_YESNOCANCEL = 0x03
MB_ICONWARNING = 0x30
MB_TOPMOST = 0x40000
IDYES, IDNO = 6, 7

WARNTEXT = (
    "⚠ EPILEPSIE-WARNUNG ⚠\n\n"
    "Dieses Programm zeigt sehr schnelle, bunte und flackernde Bildschirmeffekte,\n"
    "dazu Musik und im Finale einen zitternden Mauszeiger.\n"
    "Bei Epilepsie oder Lichtempfindlichkeit bitte NICHT starten!\n\n"
    "Du musst keine 5 Stunden eine VM einrichten - es ist keine Malware.\n"
    "Es ändert nichts am System und ist nach der Laufzeit von selbst vorbei.\n"
    "JA = Volle Effekte (mit Flackern)\n"
    "NEIN = Effekte ohne Flackern (Epilepsie-schonender)\n"
    "ABBRECHEN = Beenden"
)
antwort = user32.MessageBoxW(0, WARNTEXT, "Epilepsie-Warnung",
                             MB_YESNOCANCEL | MB_ICONWARNING | MB_TOPMOST)
if antwort not in (IDYES, IDNO):
    raise SystemExit
BLITZ = (antwort == IDYES)

w = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
h = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
hdc = win32gui.GetDC(0)

ICONS = [win32gui.LoadIcon(0, i) for i in
         (win32con.IDI_ERROR, win32con.IDI_WARNING, win32con.IDI_INFORMATION,
          win32con.IDI_QUESTION, win32con.IDI_APPLICATION)]

# ================= HELFER =================
def esc():
    return win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8000

def rgb():
    return win32api.RGB(random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))

def hue(t):
    r = int(127 + 127 * math.sin(t / 10.0))
    g = int(127 + 127 * math.sin(t / 10.0 + 2.1))
    b = int(127 + 127 * math.sin(t / 10.0 + 4.2))
    return win32api.RGB(r, g, b)

def mit_brush(func, farbe=None):
    b = win32gui.CreateSolidBrush(farbe if farbe is not None else rgb())
    old = win32gui.SelectObject(hdc, b)
    func()
    win32gui.SelectObject(hdc, old)
    win32gui.DeleteObject(b)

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
    winsound.PlaySound(pfad, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)


def sound_stoppen():
    winsound.PlaySound(None, winsound.SND_PURGE)

# ================= MAUS =================
CURSOR_IDS = [32515, 32514, 32648, 32651, 32646, 32513]
OCR_NORMAL = 32512
SPI_SETCURSORS = 0x0057

def maus_zittern(t, I):
    x, y = win32api.GetCursorPos()
    amp = 1 + int(7 * I)
    dx = int(math.sin(t / 3.0) * amp) + random.randint(-amp, amp)
    dy = int(math.cos(t / 4.0) * amp) + random.randint(-amp, amp)
    win32api.SetCursorPos((max(0, min(w - 1, x + dx)), max(0, min(h - 1, y + dy))))

def maus_spur():
    mx, my = win32api.GetCursorPos()
    for _ in range(4):
        win32gui.DrawIcon(hdc, mx + random.randint(-70, 70), my + random.randint(-70, 70),
                          random.choice(ICONS))

def cursor_tauschen():
    try:
        quelle = user32.LoadCursorW(None, random.choice(CURSOR_IDS))
        kopie = user32.CopyImage(quelle, 2, 0, 0, 0)
        user32.SetSystemCursor(kopie, OCR_NORMAL)
    except Exception:
        pass

def cursor_zuruecksetzen():
    user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, 0)

# ================= EFFEKTE =================
def melt():
    for _ in range(25):
        x = random.randint(0, w - 120)
        win32gui.BitBlt(hdc, x, random.randint(2, 16), random.randint(20, 120), h,
                        hdc, x, 0, win32con.SRCCOPY)

def tunnel():
    win32gui.StretchBlt(hdc, 15, 15, w - 30, h - 30, hdc, 0, 0, w, h, win32con.SRCCOPY)

def zoom_raus():
    win32gui.StretchBlt(hdc, -25, -25, w + 50, h + 50, hdc, 0, 0, w, h, win32con.SRCCOPY)

def wellen(t):
    for y in range(0, h, 6):
        dx = int(math.sin((y + t * 2) / 22.0) * 18)
        win32gui.BitBlt(hdc, dx, y, w, 6, hdc, 0, y, win32con.SRCCOPY)

def wellen_v(t):
    for x in range(0, w, 6):
        dy = int(math.sin((x + t * 2) / 18.0) * 18)
        win32gui.BitBlt(hdc, x, dy, 6, h, hdc, x, 0, win32con.SRCCOPY)

def shake():
    win32gui.BitBlt(hdc, random.randint(-20, 20), random.randint(-20, 20),
                    w, h, hdc, 0, 0, win32con.SRCCOPY)

def regenbogen_balken(t):
    bh = 40
    for i in range(0, h, bh):
        def f(): win32gui.PatBlt(hdc, 0, i, w, bh, win32con.PATINVERT)
        mit_brush(f, hue(t + i / 6))

def regenbogen_saeulen(t):
    bw = 60
    for i in range(0, w, bw):
        def f(): win32gui.PatBlt(hdc, i, 0, bw, h, win32con.PATINVERT)
        mit_brush(f, hue(t + i / 8))

def farb_kachel():
    for _ in range(10):
        x, y = random.randint(0, w), random.randint(0, h)
        bw, bh = random.randint(50, 450), random.randint(50, 450)
        def f(): win32gui.PatBlt(hdc, x, y, bw, bh, win32con.PATINVERT)
        mit_brush(f)

def vollfarbe_puls(t):
    def f(): win32gui.PatBlt(hdc, 0, 0, w, h, win32con.PATINVERT)
    mit_brush(f, hue(t))

def block_tausch():
    for _ in range(8):
        bw, bh = random.randint(100, 450), random.randint(100, 350)
        sx, sy = random.randint(0, w - bw), random.randint(0, h - bh)
        dx, dy = random.randint(0, w - bw), random.randint(0, h - bh)
        win32gui.BitBlt(hdc, dx, dy, bw, bh, hdc, sx, sy, win32con.SRCCOPY)

def kacheln_spiegel():
    win32gui.StretchBlt(hdc, w, 0, -w, h, hdc, 0, 0, w, h, win32con.SRCCOPY)

def formen(t):
    for _ in range(8):
        x, y, s = random.randint(0, w), random.randint(0, h), random.randint(30, 300)
        k = random.random()
        def f():
            if k < 0.35: win32gui.Ellipse(hdc, x, y, x + s, y + s)
            elif k < 0.7: win32gui.Rectangle(hdc, x, y, x + s, y + s)
            else: win32gui.RoundRect(hdc, x, y, x + s, y + s, 50, 50)
        mit_brush(f, hue(t + x))

def kreise_pulse(t):
    cx, cy = w // 2, h // 2
    for k in range(4):
        r = ((t * 7) + k * 150) % max(w, h)
        pen = win32gui.CreatePen(win32con.PS_SOLID, 10, hue(t + k * 20))
        old = win32gui.SelectObject(hdc, pen)
        nb = win32gui.SelectObject(hdc, win32gui.GetStockObject(win32con.NULL_BRUSH))
        win32gui.Ellipse(hdc, cx - r, cy - r, cx + r, cy + r)
        win32gui.SelectObject(hdc, nb)
        win32gui.SelectObject(hdc, old)
        win32gui.DeleteObject(pen)

def spirale(t):
    cx, cy = w // 2, h // 2
    for i in range(80):
        a = t / 8.0 + i * 0.35
        r = i * 9
        x, y = int(cx + math.cos(a) * r), int(cy + math.sin(a) * r)
        def f(): win32gui.Ellipse(hdc, x - 14, y - 14, x + 14, y + 14)
        mit_brush(f, hue(t + i * 4))

def icons():
    for _ in range(10):
        win32gui.DrawIcon(hdc, random.randint(0, w), random.randint(0, h), random.choice(ICONS))

def rotation(grad):
    a = math.radians(grad)
    cx, cy = w / 2, h / 2
    def p(x, y):
        dx, dy = x - cx, y - cy
        return wintypes.POINT(int(cx + dx * math.cos(a) - dy * math.sin(a)),
                              int(cy + dx * math.sin(a) + dy * math.cos(a)))
    pts = (wintypes.POINT * 3)(p(0, 0), p(w, 0), p(0, h))
    gdi32.PlgBlt(hdc, pts, hdc, 0, 0, w, h, None, 0, 0)

def rgb_shift():
    dx = random.randint(-14, 14)
    win32gui.BitBlt(hdc, dx, 0, w, h, hdc, 0, 0, win32con.SRCINVERT)
    win32gui.BitBlt(hdc, 0, 0, w, h, hdc, dx, 0, win32con.SRCINVERT)

def pixel_regen():
    for _ in range(500):
        win32gui.SetPixel(hdc, random.randint(0, w - 1), random.randint(0, h - 1), rgb())

def schachbrett():
    g = 120
    off = random.randint(0, g)
    for ix in range(-1, w // g + 1):
        for iy in range(-1, h // g + 1):
            if (ix + iy) % 2 == 0:
                win32gui.PatBlt(hdc, ix * g + off, iy * g + off, g, g, win32con.DSTINVERT)

def invert():
    win32gui.PatBlt(hdc, 0, 0, w, h, win32con.DSTINVERT)

def text_spam():
    win32gui.SetBkMode(hdc, win32con.TRANSPARENT)
    for _ in range(3):
        win32gui.SetTextColor(hdc, rgb())
        x, y = random.randint(0, w - 300), random.randint(0, h - 60)
        win32gui.DrawText(hdc, random.choice(["KEINE MALWARE", "LOL", "???", "GLITCH", "bunt!"]),
                          -1, (x, y, x + 400, y + 70), 0)

# ================= ABLAUF =================
PHASEN = [(10, "a"), (25, "b"), (40, "c"), (55, "d"), (CHAOS_START, "e"), (999, "f")]

try:
    if MUSIK:
        sound_starten()          # WAV erzeugen (ca. 1 s) und Loop starten
    start = time.time()          # Timer erst NACH dem Erzeugen, damit Sound & Optik passen
    t = 0
    while not esc():
        el = time.time() - start
        if el > GESAMT_DAUER:
            break
        p = next(n for limit, n in PHASEN if el < limit)

        if p == "a":      # Aufwärmen
            melt(); regenbogen_balken(t)
            if t % 40 == 0: tunnel()
            if t % 60 == 0: icons()

        elif p == "b":    # Wellen + Farben
            wellen(t); wellen_v(t); regenbogen_saeulen(t)
            if t % 15 == 0: block_tausch()

        elif p == "c":    # Spirale / Kreise
            spirale(t); kreise_pulse(t); shake()
            if t % 10 == 0: farb_kachel()
            if t % 20 == 0: zoom_raus()

        elif p == "d":    # Rotation / Tunnel
            rotation(math.sin(t / 10.0) * 3.5); tunnel(); formen(t)
            if t % 8 == 0: rgb_shift()
            if t % 20 == 0: kacheln_spiegel()
            if t % 25 == 0: text_spam()

        elif p == "e":    # Monoxide-Look
            farb_kachel(); block_tausch(); pixel_regen(); regenbogen_balken(t)
            wellen(t)
            if t % 6 == 0: vollfarbe_puls(t)
            if BLITZ and t % 12 == 0: schachbrett()

        else:             # CHAOS-Finale
            shake(); melt(); formen(t); spirale(t); icons(); farb_kachel()
            rotation(random.uniform(-5, 5)); tunnel(); wellen_v(t)
            if t % 5 == 0: vollfarbe_puls(t)
            if t % 20 == 0: text_spam()
            if BLITZ and t % 25 == 0:
                invert(); time.sleep(0.03); invert()

        # ---- Maus-Effekte nur im Chaos-Finale ----
        if el > CHAOS_START:
            Im = min(1.0, (el - CHAOS_START) / max(1, GESAMT_DAUER - CHAOS_START))
            if MAUS_ZITTERN and t % 2 == 0: maus_zittern(t, Im)
            if MAUS_SPUR: maus_spur()
            if MAUS_CURSOR_TAUSCH and t % 40 == 0: cursor_tauschen()

        t += 1
        time.sleep(0.002)   # winziger Sleep, damit ESC zuverlässig reagiert
finally:
    sound_stoppen()
    cursor_zuruecksetzen()   # Mauszeiger wieder normal
    win32gui.ReleaseDC(0, hdc)
    win32gui.InvalidateRect(0, None, True)
    win32gui.RedrawWindow(0, None, None,
        win32con.RDW_INVALIDATE | win32con.RDW_ERASE |
        win32con.RDW_ALLCHILDREN | win32con.RDW_UPDATENOW)
    user32.MessageBoxW(0, "Das war nur ein harmloser Bildschirm-Streich. "
                          "Dein PC ist in Ordnung! 😄", "Fertig", 0x40 | MB_TOPMOST)
