# AutoLight - hafif RGB kontrol uygulaması (OpenRGB motoru içinde gömülü gelir)
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox, font as tkfont
import threading, time, math, colorsys, os, sys, subprocess, random, json, ctypes
from types import SimpleNamespace

from openrgb import OpenRGBClient
from openrgb.utils import RGBColor
try: from pynput import keyboard, mouse
except Exception: keyboard = mouse = None
try:
    import pystray
    from PIL import Image, ImageDraw
except Exception: pystray = None
AUDIO = {"ok": False}  # sese duyarlı mod için (pycaw gerekir)
try:
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
    from comtypes import CLSCTX_ALL, CoInitialize
    AUDIO["ok"] = True
except Exception: pass

APP = "AutoLight"
BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
DATA = os.path.join(os.environ.get("APPDATA", BASE), APP)
try: os.makedirs(DATA, exist_ok=True)
except Exception: DATA = BASE
APP_VERSION = "1.1.0"
import safety, winint
from safety import log
from kblayout import FULL, ALIAS, DISP, detect
safety.setup(DATA)
CFG = os.path.join(DATA, "settings.json")
NOWIN = 0x08000000
BG, PANEL, CARD, SEL = "#0d0f1a", "#141829", "#1c2138", "#2a2f55"
ACC, FG, MUTED, OKC, BADC = "#7c5cff", "#e8e9f5", "#8a8fb0", "#7be0a0", "#ff7a8a"
DIRS = ["Soldan Sağa", "Sağdan Sola", "Ortadan İki Yana", "Kenarlardan Ortaya"]
EFFECTS = ["Sabit", "Nefes", "Yanıp Sönme", "Gökkuşağı", "Renkli Dalga", "Renk Geçişi", "Döngü Yanma",
           "Tuş Dalgası", "Tıklama Tepkisi", "Sese Duyarlı", "Kapalı"]
AFK_EFFECTS = ["Yanıp Sönme", "Nefes", "Döngü Yanma", "Gökkuşağı", "Renkli Dalga", "Renk Geçişi", "Sabit", "Kapalı"]
AFK_FIELDS = ("on", "timeout", "effect", "color", "color2", "direction", "bright", "speed", "width")
AUDIO_MODES = ["Parlaklık", "Renk Değişimi", "Yanıp Sönme", "Seviye Çubuğu"]
# efektin hangi kontrolleri kullandığı (diğerleri maskelenir)
USES = {"Sabit": ("color",), "Nefes": ("color", "speed"), "Yanıp Sönme": ("color", "speed"),
        "Gökkuşağı": ("dir", "speed", "width"), "Renkli Dalga": ("color", "dir", "speed", "width"),
        "Renk Geçişi": ("color", "color2", "dir", "speed", "width"), "Döngü Yanma": ("color", "dir", "speed", "width"),
        "Tuş Dalgası": ("color", "speed", "width"), "Tıklama Tepkisi": ("color", "color2"),
        "Sese Duyarlı": ("color", "dir"), "Kapalı": ()}
ZONES = ("Sol", "Orta", "Sağ")
PRESETS = [("#ff1e1e", (255, 30, 30)), ("#ff7800", (255, 120, 0)), ("#ffdc00", (255, 220, 0)), ("#00ff5a", (0, 255, 90)),
           ("#00dcff", (0, 220, 255)), ("#1e50ff", (30, 80, 255)), ("#963cff", (150, 60, 255)), ("#ffffff", (255, 255, 255))]
CATS = {"keyboard": "Klavye", "keypad": "Klavye", "mouse": "Mouse", "mousemat": "Mouse", "headset": "Kulaklık",
        "headset_stand": "Kulaklık", "speaker": "Kulaklık", "microphone": "Kulaklık",
        "cooler": "Fan", "case": "Fan", "ledstrip": "Fan"}
CAT_TITLES = {"Klavye": "KLAVYE", "Mouse": "MOUSE", "Kulaklık": "KULAKLIK", "Fan": "FAN / SOĞUTUCU", "Diğer": "DİĞER AYGITLAR"}
FIELDS = ("on", "effect", "color", "color2", "bright", "speed", "width", "direction", "audio_mode", "sens", "zones", "keys")

VKX, VKY = FULL.X, FULL.Y
SPECIAL = {"space": "Space", "enter": "Enter", "backspace": "Back", "tab": "Tab", "caps_lock": "Caps", "shift": "LShift",
           "shift_l": "LShift", "shift_r": "RShift", "ctrl": "LCtrl", "ctrl_l": "LCtrl", "ctrl_r": "RCtrl", "alt": "LAlt",
           "alt_l": "LAlt", "alt_r": "RAlt", "alt_gr": "RAlt", "cmd": "LWin", "cmd_l": "LWin", "cmd_r": "RWin", "esc": "Esc", "menu": "Menu"}

SPECIAL.update({"insert": "Ins", "delete": "Del", "home": "Home", "end": "End", "page_up": "PgUp", "page_down": "PgDn",
                "up": "Up", "down": "Down", "left": "Left", "right": "Right", "num_lock": "NumLk",
                "print_screen": "PrtSc", "scroll_lock": "ScrLk", "pause": "Pause"})
GROUPS = {"WASD": list("WASD"), "Oklar": ["Up", "Left", "Down", "Right"], "F Tuşları": [f"F{i}" for i in range(1, 13)],
          "Rakamlar": list("1234567890"), "Tümü": None}
ripples, clicks, rlock, pressed = [], [], threading.Lock(), set()
held, flash, S = set(), {}, {"raw": 0.0}  # fiziksel basılı tuşlar (sanal klavyeye yansır), ses seviyesi
last_input = time.time()


def hsv(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (r * 255, g * 255, b * 255)


def hx(c): return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in c)
def blend(c): return tuple(min(255, a * .85 + b * .25) for a, b in zip(c, (124, 92, 255)))


def phase(x, dr):  # yöne göre konum: efekt p arttıkça ilerler
    if dr == "Sağdan Sola": return 1 - x
    if dr == "Ortadan İki Yana": return abs(x - .5) * 2
    if dr == "Kenarlardan Ortaya": return 1 - abs(x - .5) * 2
    return x


def vk_label(key):
    ch = getattr(key, "char", None)
    if ch and len(ch) == 1:
        u = ch.upper()
        return u if u in VKX else None
    n = getattr(key, "name", None)
    if n in SPECIAL: return SPECIAL[n]
    if n and n[0] == "f" and n[1:].isdigit() and n.upper() in VKX: return n.upper()
    return None


def lower_priority():  # oyun performansını etkilememesi için düşük öncelik
    try:
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
    except Exception: pass


class _LII(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def idle_seconds():  # tüm sistemde (klavye+mouse) son girdiden beri geçen süre
    try:
        li = _LII(); li.cbSize = ctypes.sizeof(li)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li))
        return ((ctypes.windll.kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000
    except Exception:
        return time.time() - last_input


def sh(*a):
    try: return subprocess.run(a, capture_output=True, creationflags=NOWIN).returncode == 0
    except Exception: return False


def en(w, ok):
    if isinstance(w, ttk.Widget): w.state(["!disabled" if ok else "disabled"])
    else: w.config(state="normal" if ok else "disabled")


class Dev:
    def __init__(self, d, key, saved):
        self.d, self.n, self.key = d, len(d.leds), key
        try: self.tname = d.type.name.lower()
        except Exception: self.tname = ""
        self.cat = CATS.get(self.tname, "Diğer")
        self.on, self.effect = True, "Gökkuşağı"
        self.color, self.color2 = (124, 92, 255), (0, 200, 255)
        self.bright, self.speed, self.width = 100, 50, 30
        self.direction, self.audio_mode, self.sens = DIRS[0], AUDIO_MODES[0], 50
        self.zones, self.keys = {}, {}
        try:
            for k, v in saved.get(key, {}).items():
                if k not in FIELDS: continue
                if k in ("color", "color2"): v = tuple(v)
                elif k in ("zones", "keys"): v = {a: tuple(b) for a, b in v.items()}
                setattr(self, k, v)
        except Exception: pass
        self.supported, self.matrix, self.last, self.lastt = True, "", None, 0
        self.ver, self.frame, self.keymap, self.ledlabel = 0, None, {}, {}
        self.kl, self.dim, self.fail = FULL, set(), 0
        try:
            names = [m.name.lower() for m in d.modes]
            self.modes = [m.name for m in d.modes]
            if "direct" in names: d.set_mode("direct")
            elif "custom" in names: d.set_mode("custom")
            else: self.supported = False
        except Exception:
            self.supported, self.modes = False, []
        self.sanitize()
        self.pos = self.layout()
        if self.supported and self.effect not in self.effects(): self.effect = "Sabit"

    def touch(self): self.ver += 1

    def sanitize(self):  # bozuk/eksik ayar değerlerini güvenli varsayılana döndür
        def num(v, dflt):
            try: return max(1, min(100, int(v)))
            except Exception: return dflt
        def col(v, dflt):
            try:
                c = tuple(max(0, min(255, int(x))) for x in v)
                return c if len(c) == 3 else dflt
            except Exception: return dflt
        self.on = bool(self.on)
        self.bright, self.speed, self.width, self.sens = num(self.bright, 100), num(self.speed, 50), num(self.width, 30), num(self.sens, 50)
        self.color, self.color2 = col(self.color, (124, 92, 255)), col(self.color2, (0, 200, 255))
        if self.direction not in DIRS: self.direction = DIRS[0]
        if self.audio_mode not in AUDIO_MODES: self.audio_mode = AUDIO_MODES[0]
        if self.effect not in EFFECTS: self.effect = "Sabit"
        z = self.zones if isinstance(self.zones, dict) else {}
        self.zones = {a: col(b, None) for a, b in z.items() if a in ZONES and col(b, None)}
        k = self.keys if isinstance(self.keys, dict) else {}
        self.keys = {a: col(b, None) for a, b in k.items() if isinstance(a, str) and col(b, None)}

    def layout(self):
        pos = [(i / max(1, self.n - 1), 0.5) for i in range(self.n)]
        try:
            for z in self.d.zones:
                mm = getattr(z, "matrix_map", None)
                if not mm: continue
                h, w = len(mm), len(mm[0])
                self.matrix = f"{w}x{h}"
                for r, row in enumerate(mm):
                    for c, idx in enumerate(row):
                        if idx is None: continue
                        try: gid = z.leds[idx].id
                        except Exception: gid = idx
                        if gid < self.n: pos[gid] = (c / max(1, w - 1), r / max(1, h - 1))
        except Exception: pass
        if self.cat == "Klavye":  # LED adlarını sanal klavye tuşlarıyla eşleştir + boyutu otomatik algıla
            try:
                for i, led in enumerate(self.d.leds):
                    a = str(getattr(led, "name", "")).lower().strip()
                    if a.startswith("key:"): a = a[4:].strip()
                    vid = ALIAS.get(a) or ALIAS.get(a.split(" (")[0])
                    if vid and vid not in self.keymap: self.keymap[vid], self.ledlabel[i] = i, vid
                self.kl = detect(self.keymap, self.n)
                if any(v not in self.kl.X for v in self.keymap): self.kl = FULL
                for i, vid in self.ledlabel.items(): pos[i] = (self.kl.X[vid], self.kl.Y[vid])
                if len(self.keymap) >= 30: self.dim = {k["id"] for k in self.kl.keys if k["id"] not in self.keymap}
            except Exception: log.exception("Klavye düzeni algılanamadı")
        return pos

    def effects(self):
        if not self.supported: return []
        e = ["Sabit", "Nefes", "Yanıp Sönme", "Gökkuşağı"]
        if self.n > 1: e += ["Renkli Dalga", "Renk Geçişi", "Döngü Yanma"]
        if self.cat == "Klavye" and self.n > 1: e.append("Tuş Dalgası")
        if self.cat == "Mouse": e.append("Tıklama Tepkisi")
        if AUDIO["ok"]: e.append("Sese Duyarlı")
        return e + ["Kapalı"]

    def caps(self):  # destek maskesi: (özellik, destekleniyor mu, not)
        ok, multi, kb = self.supported, self.n > 1, self.cat == "Klavye"
        nod = "doğrudan/özel mod yok"
        def c(name, cond, why): return (name, ok and cond, "" if ok and cond else (nod if not ok else why))
        return [c("Renk seçimi", True, ""), c("Parlaklık", True, ""), c("Hız", True, ""),
                c("Gökkuşağı / renk döngüsü", True, ""),
                c("Dalgalanma / kalınlık", multi, "tek LED"), c("Yön (soldan sağa, ortadan iki yana...)", multi, "tek LED"),
                c("2 renk geçişi", multi, "tek LED"), c("Döngü yanma", multi, "tek LED"),
                c("Bölgesel renk", kb and multi, "klavye değil"),
                c("Tuş bazlı renk", kb and bool(self.keymap), "klavye değil" if not kb else "LED adları tuşlarla eşleşmedi"),
                c("Tuş basma tepkisi", kb and multi, "klavye değil"),
                c("Tıklama tepkisi", self.cat == "Mouse", "mouse değil"),
                c("Sese duyarlı", AUDIO["ok"], "pycaw kurulu değil")]

    def ctx(self, t, afk=None):
        s = afk or self
        with rlock: rp, cl = list(ripples), list(clicks)
        X = self.kl.X
        rp = [(X.get(lb, fx) if lb else fx, t0) for lb, fx, t0 in rp]
        return SimpleNamespace(s=s, afk=afk is not None, t=t, b=s.bright / 100, sp=max(0.05, s.speed / 50),
                               w=max(0.05, s.width / 100), effect=s.effect, color=s.color, color2=s.color2,
                               dr=s.direction, rp=rp, cl=cl, lvl=min(1.0, S["raw"] * self.sens / 20))

    def pix(self, c, x, y, label=None):
        if not self.on or c.effect == "Kapalı": return (0, 0, 0)
        e, t, sp, w, col, p = c.effect, c.t, c.sp, c.w, c.color, phase(x, c.dr)
        v = None
        if not c.afk:  # AFK dışında tuş/bölge renkleri efektin üstüne biner
            if label in self.keys: v = self.keys[label]
            else: v = self.zones.get(ZONES[0 if x < .34 else 1 if x < .67 else 2])
        if v is not None: pass
        elif e == "Sabit": v = col
        elif e == "Yanıp Sönme":
            k = 1.0 if math.sin(t * sp * 4) > 0 else 0.0
            v = [a * k for a in col]
        elif e == "Nefes":
            k = (math.sin(t * sp * 2) + 1) / 2
            v = [a * k for a in col]
        elif e == "Gökkuşağı": v = hsv(p * (0.3 + w * 2) - t * 0.2 * sp)
        elif e == "Renkli Dalga":
            k = ((math.sin(p * 6.283 / (w * 1.5 + 0.1) - t * 3 * sp) + 1) / 2) ** 2
            v = [a * k for a in col]
        elif e == "Renk Geçişi":
            k = (math.sin(p * 6.283 / (w * 1.5 + 0.1) - t * 2 * sp) + 1) / 2
            v = [a + (b - a) * k for a, b in zip(col, c.color2)]
        elif e == "Döngü Yanma":
            k = max(0, 1 - abs(p - (t * sp * .35) % 1) / (w * .5 + .05))
            v = [a * (.05 + .95 * k) for a in col]
        elif e == "Tuş Dalgası":
            v = [a * .08 for a in col]
            for x0, t0 in c.rp:
                age = t - t0
                k = max(0, 1 - abs(abs(x - x0) - age * sp * .8) / (w * .5 + .02)) * max(0, 1 - age / 2.5)
                v = [a + b * k for a, b in zip(v, col)]
        elif e == "Tıklama Tepkisi":
            k = max([0] + [1 - (t - t0) / .7 for t0 in c.cl if t - t0 < .7])
            v = [a * .3 + b * k for a, b in zip(col, c.color2)]
        elif e == "Sese Duyarlı":
            L, m = c.lvl, self.audio_mode
            if m == "Renk Değişimi": v = hsv(.6 - L * .6, 1, .15 + .85 * L)
            elif m == "Yanıp Sönme": v = [a * (1 if L > .35 else .03) for a in col]
            elif m == "Seviye Çubuğu": v = [a * (1 if p <= L else .04) for a in col]
            else: v = [a * (.05 + .95 * L) for a in col]
        else: v = col
        return tuple(int(min(255, max(0, a * c.b))) for a in v)

    def render(self, t, afk=None):
        c = self.ctx(t, afk)
        self.frame = [self.pix(c, x, y, self.ledlabel.get(i)) for i, (x, y) in enumerate(self.pos)]
        return [RGBColor(*f) for f in self.frame]


class LiveLogo(tk.Canvas):  # LED durumuna (renk + parlaklık) tepki veren canlı logo
    TXT = "AutoLight"
    def __init__(self, master, size=22, bg=BG):
        self.f = tkfont.Font(family="Segoe UI", size=size, weight="bold")
        w, h = self.f.measure(self.TXT) + 8, self.f.metrics("linespace") + 12
        super().__init__(master, width=w, height=h, bg=bg, highlightthickness=0)
        self.lw, self.lh = w, h
        self.ids = [self.create_text(4 + self.f.measure(self.TXT[:i]), 4, text=ch, anchor="nw", font=self.f, fill=ACC) for i, ch in enumerate(self.TXT)]
        self.bar = self.create_line(4, h - 5, w - 4, h - 5, width=3, fill=ACC, capstyle="round")

    def paint(self, cols, br):
        for i, c in zip(self.ids, cols): self.itemconfig(i, fill=hx(blend(c)))
        avg = tuple(sum(c[j] for c in cols) / len(cols) for j in range(3))
        self.coords(self.bar, 4, self.lh - 5, 4 + max(2, (self.lw - 8) * br / 100), self.lh - 5)
        self.itemconfig(self.bar, fill=hx(blend(avg)))


class App:
    def __init__(self):
        lower_priority()
        self.saved = safety.load_json(CFG)
        self.devs, self.cur, self.running, self.cmds = [], None, True, []
        a = dict(on=True, timeout=20, effect="Döngü Yanma", color=(255, 40, 40), color2=(0, 200, 255),
                 direction=DIRS[0], bright=100, speed=50, width=30)
        for k, v in self.saved.get("_afk", {}).items():
            if k in AFK_FIELDS: a[k] = tuple(v) if k in ("color", "color2") else v
        try: a["timeout"] = max(5, min(3600, int(a["timeout"])))
        except Exception: a["timeout"] = 20
        self.afk, self.afk_win, self.preview_until, self.afk_ver, self.afk_now = SimpleNamespace(**a), None, 0, 0, False
        self.proc, self.client, self.dirty, self.lastsave, self.fps = None, None, False, 0, 24
        self.meter, self.qp, self.logos, self.tray_t, self._loading = None, None, [], 0, False
        self.reconnecting, self.last_show_check = False, 0
        self.sel_keys, self.kb_items, self.led_items, self.cards = set(), None, [], {}
        self.root = tk.Tk()
        self.root.report_callback_exception = lambda *a: log.error("Arayüz hatası", exc_info=a)
        self.root.title(APP); self.root.geometry("1140x860"); self.root.minsize(1000, 740); self.root.configure(bg=BG)
        self.build_ui()
        threading.Thread(target=winint.autostart_sync, daemon=True).start()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.make_tray()
        if "--minimized" in sys.argv and self.icon: self.root.withdraw()
        self.connect()
        threading.Thread(target=self.loop, daemon=True).start()
        self.start_listeners()
        self.tick()
        self.root.mainloop()

    def start_listeners(self):
        if keyboard:
            keyboard.Listener(on_press=self.on_key, on_release=self.on_release, daemon=True).start()
            try: keyboard.GlobalHotKeys({"<ctrl>+<alt>+l": lambda: self.cmds.append("panel"),
                                         "<ctrl>+<alt>+o": lambda: self.cmds.append("toggle")}).start()
            except Exception: pass
        if mouse:
            try: mouse.Listener(on_click=self.on_click, daemon=True).start()
            except Exception: pass

    # ---------- UI ----------
    def build_ui(self):
        st = ttk.Style(); st.theme_use("clam")
        st.configure("TNotebook", background=PANEL, borderwidth=0)
        st.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(16, 7), borderwidth=0)
        st.map("TNotebook.Tab", background=[("selected", ACC)], foreground=[("selected", "white")])
        st.configure("TCombobox", fieldbackground=CARD, background=CARD, foreground=FG, arrowcolor=FG, selectbackground=CARD, selectforeground=FG)
        st.map("TCombobox", fieldbackground=[("readonly", CARD), ("disabled", PANEL)], foreground=[("disabled", "#555a78")])
        st.configure("Horizontal.TScale", background=PANEL, troughcolor=BG)
        st.configure("Horizontal.TProgressbar", background=ACC, troughcolor=BG, borderwidth=0)
        self.root.option_add("*TCombobox*Listbox.background", CARD); self.root.option_add("*TCombobox*Listbox.foreground", FG)
        # üst şerit
        top = tk.Frame(self.root, bg=BG); top.pack(fill="x", padx=16, pady=(8, 0))
        self.logo = LiveLogo(top, 22, BG); self.logo.pack(side="left"); self.logos.append(self.logo)
        self.status = tk.Label(top, text="", bg=BG, fg=MUTED); self.status.pack(side="left", padx=14, pady=(12, 0))
        self.btn(top, "AFK Modu", self.open_afk, BG, FG).pack(side="right", padx=(6, 0), pady=(10, 0))
        self.btn(top, "Hızlı Panel", self.toggle_panel, ACC, "white").pack(side="right", pady=(10, 0))
        main = tk.Frame(self.root, bg=BG); main.pack(fill="both", expand=True, padx=12, pady=8)
        # sol: aygıt listesi
        left = tk.Frame(main, bg=PANEL, width=272); left.pack(side="left", fill="y"); left.pack_propagate(False)
        tk.Label(left, text="Aygıtlar", bg=PANEL, fg=FG, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12, pady=(10, 0))
        self.lcv = tk.Canvas(left, bg=PANEL, highlightthickness=0)
        self.lf = tk.Frame(self.lcv, bg=PANEL)
        self.lcv.create_window((0, 0), window=self.lf, anchor="nw", width=258)
        self.lf.bind("<Configure>", lambda e: self.lcv.configure(scrollregion=self.lcv.bbox("all")))
        self.lcv.bind("<Enter>", lambda e: self.lcv.bind_all("<MouseWheel>", lambda ev: self.lcv.yview_scroll(-1 * (ev.delta // 120), "units")))
        self.lcv.bind("<Leave>", lambda e: self.lcv.unbind_all("<MouseWheel>"))
        bot = tk.Frame(left, bg=PANEL); bot.pack(side="bottom", fill="x", pady=6)
        self.btn(bot, "Yeniden Tara", self.connect, ACC, "white").pack(fill="x", padx=8, pady=4)
        self.v_auto = tk.BooleanVar(value=winint.autostart_enabled())
        tk.Checkbutton(bot, text="Windows ile otomatik başlat", variable=self.v_auto, command=self.autostart, bg=PANEL, fg=FG,
                       selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(anchor="w", padx=8)
        self.lcv.pack(fill="both", expand=True, padx=2, pady=4)
        # sağ: seçili aygıt
        r = tk.Frame(main, bg=PANEL); r.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.h_name = tk.Label(r, text="Soldan bir aygıt seçin", bg=PANEL, fg=FG, font=("Segoe UI", 15, "bold"), anchor="w")
        self.h_name.pack(fill="x", padx=14, pady=(10, 0))
        self.h_info = tk.Label(r, text="", bg=PANEL, fg=MUTED, anchor="w", justify="left"); self.h_info.pack(fill="x", padx=14)
        self.h_sup = tk.Label(r, text="", bg=PANEL, anchor="w"); self.h_sup.pack(fill="x", padx=14, pady=(0, 4))
        self.pv = tk.Canvas(r, width=790, height=90, bg=BG, highlightthickness=0); self.pv.pack(anchor="w", padx=14, pady=4)
        self.pv.bind("<Button-1>", self.pv_click); self.pv.bind("<Double-Button-1>", self.pv_double)
        self.nb = ttk.Notebook(r); self.nb.pack(fill="both", expand=True, padx=10, pady=8)
        self.f_fx, self.f_kb, self.f_re, self.f_ca = (tk.Frame(self.nb, bg=PANEL) for _ in range(4))
        for f, t in ((self.f_fx, "Efekt"), (self.f_kb, "Tuş / Bölge"), (self.f_re, "Tepkiler"), (self.f_ca, "Özellikler")): self.nb.add(f, text=t)
        self.build_fx(); self.build_kb(); self.build_re()

    def btn(self, p, text, cmd, bg, fg, **kw):
        return tk.Button(p, text=text, command=cmd, bd=0, bg=bg, fg=fg, activebackground=ACC, activeforeground="white", padx=14, pady=7, cursor="hand2", **kw)

    def lab(self, p, text, **kw): return tk.Label(p, text=text, bg=PANEL, fg=kw.pop("fg", FG), **kw)

    def slider(self, p, key, name, cmd):
        f = tk.Frame(p, bg=PANEL); f.pack(fill="x", padx=14, pady=2)
        top = tk.Frame(f, bg=PANEL); top.pack(fill="x")
        self.lab(top, name).pack(side="left"); v = self.lab(top, "", fg=MUTED); v.pack(side="right")
        s = ttk.Scale(f, from_=1, to=100, orient="horizontal", command=lambda x, k=key, vl=v: (vl.config(text=str(int(float(x)))), cmd(k, int(float(x)))))
        s.pack(fill="x"); self.sl[key] = (s, v)

    def build_fx(self):
        p, self.sl = self.f_fx, {}
        row = tk.Frame(p, bg=PANEL); row.pack(fill="x", padx=14, pady=(10, 4))
        self.v_on = tk.BooleanVar(value=True)
        self.chk_on = tk.Checkbutton(row, text="Aygıt aktif", variable=self.v_on, command=lambda: self.set("on", self.v_on.get()), bg=PANEL, fg=FG,
                                     selectcolor=BG, activebackground=PANEL, activeforeground=FG)
        self.chk_on.pack(side="left")
        self.lab(p, "Efekt").pack(anchor="w", padx=14)
        self.v_ef = tk.StringVar()
        self.cb_ef = ttk.Combobox(p, textvariable=self.v_ef, state="readonly"); self.cb_ef.pack(fill="x", padx=14, pady=(0, 6))
        self.cb_ef.bind("<<ComboboxSelected>>", lambda e: (self.set("effect", self.v_ef.get()), self.refresh_controls()))
        self.lab(p, "Yön / akış (soldan sağa, sağdan sola, ortadan iki yana, kenarlardan ortaya)").pack(anchor="w", padx=14)
        self.v_dir = tk.StringVar()
        self.cb_dir = ttk.Combobox(p, textvariable=self.v_dir, values=DIRS, state="readonly"); self.cb_dir.pack(fill="x", padx=14, pady=(0, 6))
        self.cb_dir.bind("<<ComboboxSelected>>", lambda e: self.set("direction", self.v_dir.get()))
        cr = tk.Frame(p, bg=PANEL); cr.pack(fill="x", padx=14, pady=4)
        self.btn_c1 = self.btn(cr, "Ana Renk", lambda: self.pick("color"), ACC, "white"); self.btn_c1.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.btn_c2 = self.btn(cr, "İkinci Renk (geçiş / tepki)", lambda: self.pick("color2"), ACC, "white"); self.btn_c2.pack(side="left", fill="x", expand=True)
        for key, name in (("bright", "Parlaklık"), ("speed", "Hız / renk değişim hızı"), ("width", "Dalgalanma / kalınlık")): self.slider(p, key, name, self.set)
        self.btn(p, "Bu ayarları tüm aygıtlara uygula", self.apply_all, BG, FG).pack(pady=8)

    def build_kb(self):
        p = self.f_kb
        self.lab(p, "Tuşa tıkla = seç · Ctrl/Shift+tıkla = çoklu seç · çift tıkla = renk ver. Bölgeler: sağ tık = temizle.", fg=MUTED).pack(anchor="w", padx=14, pady=(10, 4))
        zr = tk.Frame(p, bg=PANEL); zr.pack(fill="x", padx=14, pady=4); self.zbtn = {}
        for z in ZONES:
            b = self.btn(zr, f"{z} Bölge", lambda z=z: self.pick_zone(z), CARD, FG)
            b.pack(side="left", fill="x", expand=True, padx=2); b.bind("<Button-3>", lambda e, z=z: self.clear_zone(z)); self.zbtn[z] = b
        self.lbl_sel = self.lab(p, "Seçili tuş: —"); self.lbl_sel.pack(anchor="w", padx=14, pady=(10, 2))
        kr = tk.Frame(p, bg=PANEL); kr.pack(fill="x", padx=14)
        self.btn_key = self.btn(kr, "Seçili Tuşa Renk Ver", self.pick_key, ACC, "white"); self.btn_key.pack(side="left", padx=(0, 4))
        self.btn_keyc = self.btn(kr, "Seçili Tuşu Temizle", self.clear_key, CARD, FG); self.btn_keyc.pack(side="left", padx=4)
        self.btn_clr = self.btn(kr, "Tüm Tuş/Bölge Renklerini Temizle", self.clear_all_overrides, CARD, FG); self.btn_clr.pack(side="left", padx=4)
        gr = tk.Frame(p, bg=PANEL); gr.pack(fill="x", padx=14, pady=(10, 0)); self.gbtns = []
        self.lab(gr, "Hızlı seç:", fg=MUTED).pack(side="left", padx=(0, 6))
        for g in GROUPS:
            b = self.btn(gr, g, lambda g=g: self.select_group(g), CARD, FG); b.pack(side="left", padx=2); self.gbtns.append(b)
        self.lab(p, "Tuş ve bölge renkleri efektin üzerine biner; AFK modunda devre dışı kalır.", fg=MUTED).pack(anchor="w", padx=14, pady=8)

    def build_re(self):
        p = self.f_re
        def card(title, text):
            f = tk.Frame(p, bg=CARD); f.pack(fill="x", padx=14, pady=(10, 0))
            tk.Label(f, text=title, bg=CARD, fg=FG, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=10, pady=(6, 0))
            tk.Label(f, text=text, bg=CARD, fg=MUTED, justify="left", wraplength=720).pack(anchor="w", padx=10)
            return f
        f = card("Tuş basma tepkisi (Klavye)", "Bastığın tuşun bulunduğu yerden dalga yayılır; sanal klavyede de aynı anda görünür.")
        self.btn_r1 = self.btn(f, "Tuş Dalgası efektini aç", lambda: self.use_effect("Tuş Dalgası"), ACC, "white"); self.btn_r1.pack(anchor="w", padx=10, pady=6)
        f = card("Tıklama tepkisi (Mouse)", "Tıklayınca ışık yanar. Ana renk = zemin, ikinci renk = tıklama rengi.")
        self.btn_r2 = self.btn(f, "Tıklama Tepkisi efektini aç", lambda: self.use_effect("Tıklama Tepkisi"), ACC, "white"); self.btn_r2.pack(anchor="w", padx=10, pady=6)
        f = card("Sese duyarlı (Kulaklık / Fan / diğer)", "Bilgisayardan çıkan sesin seviyesine göre yanıp söner veya renk değiştirir.")
        r = tk.Frame(f, bg=CARD); r.pack(fill="x", padx=10, pady=4)
        self.v_am = tk.StringVar()
        self.cb_am = ttk.Combobox(r, textvariable=self.v_am, values=AUDIO_MODES, state="readonly", width=18); self.cb_am.pack(side="left")
        self.cb_am.bind("<<ComboboxSelected>>", lambda e: self.set("audio_mode", self.v_am.get()))
        self.btn_r3 = self.btn(r, "Sese Duyarlı efektini aç", lambda: self.use_effect("Sese Duyarlı"), ACC, "white"); self.btn_r3.pack(side="left", padx=8)
        sf = tk.Frame(f, bg=CARD); sf.pack(fill="x", padx=10, pady=2)
        tk.Label(sf, text="Hassasiyet", bg=CARD, fg=FG).pack(side="left")
        self.sl_sens = ttk.Scale(sf, from_=1, to=100, orient="horizontal", command=lambda v: self.set("sens", int(float(v))))
        self.sl_sens.pack(side="left", fill="x", expand=True, padx=8)
        self.lvl = ttk.Progressbar(f, maximum=100); self.lvl.pack(fill="x", padx=10, pady=(2, 8))

    def autostart(self):  # kayıt defteri üzerinden tek tıkla aç/kapat; hata olursa eski duruma döner
        want = self.v_auto.get()
        ok, msg = winint.set_autostart(want)
        self.v_auto.set(winint.autostart_enabled() if ok else not want)
        self.status.config(text=msg)

    # ---------- Aygıt listesi / seçim ----------
    def refresh(self):
        for w in self.lf.winfo_children(): w.destroy()
        self.cards = {}
        for cat in CAT_TITLES:
            ds = [d for d in self.devs if d.cat == cat]
            if not ds: continue
            tk.Label(self.lf, text=CAT_TITLES[cat], bg=PANEL, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
            for d in ds: self.make_card(d)
        self.status.config(text=f"{len(self.devs)} aygıt · {sum(d.supported for d in self.devs)} destekleniyor")
        keep = (next((d for d in self.devs if self.cur and d.key == self.cur.key), None)
                or next((d for d in self.devs if d.supported), None) or (self.devs[0] if self.devs else None))
        self.cur = None
        if keep: self.select_dev(keep)

    def make_card(self, d):
        f = tk.Frame(self.lf, bg=CARD, cursor="hand2"); f.pack(fill="x", padx=8, pady=4)
        nm = d.d.name if len(d.d.name) <= 27 else d.d.name[:26] + "…"
        l1 = tk.Label(f, text=nm, bg=CARD, fg=FG, font=("Segoe UI", 10, "bold"), anchor="w"); l1.pack(fill="x", padx=10, pady=(6, 0))
        l2 = tk.Label(f, text=f"{d.n} LED · " + ("Destekliyor ✓" if d.supported else "Desteklenmiyor ✗"), bg=CARD,
                      fg=OKC if d.supported else BADC, font=("Segoe UI", 8), anchor="w"); l2.pack(fill="x", padx=10, pady=(0, 6))
        for w in (f, l1, l2): w.bind("<Button-1>", lambda e, d=d: self.select_dev(d))
        self.cards[d.key] = (f, l1, l2)

    def select_dev(self, d):
        self.cur, self.sel_keys = d, set(); self.update_sel()
        for k, ws in self.cards.items():
            for w in ws: w.config(bg=SEL if k == d.key else CARD)
        self.h_name.config(text=d.d.name)
        self.h_info.config(text=f"Tür: {d.cat} ({d.tname or '?'})  |  LED: {d.n}" + (f"  |  Matris: {d.matrix}" if d.matrix else "") +
                           (f"  |  Eşleşen tuş: {len(d.keymap)}  |  Algılanan düzen: {d.kl.name}" if d.cat == "Klavye" else ""))
        self.h_sup.config(text="Destekliyor ✓" if d.supported else "Desteklenmiyor ✗  (doğrudan renk modu yok — kontroller devre dışı)",
                          fg=OKC if d.supported else BADC)
        self.build_preview(); self.load_controls(); self.show_caps()
        self.nb.tab(self.f_kb, state="normal" if d.cat == "Klavye" else "hidden")
        if d.cat != "Klavye" and self.nb.select() == str(self.f_kb): self.nb.select(self.f_fx)

    def load_controls(self):
        d = self.cur
        self._loading = True
        self.v_on.set(d.on); self.v_ef.set(d.effect); self.v_dir.set(d.direction); self.v_am.set(d.audio_mode)
        for k, (s, v) in self.sl.items(): s.set(getattr(d, k)); v.config(text=str(getattr(d, k)))
        self.sl_sens.set(d.sens)
        self.btn_c1.config(bg=hx(d.color)); self.btn_c2.config(bg=hx(d.color2))
        for z, b in self.zbtn.items(): b.config(bg=hx(d.zones[z]) if z in d.zones else CARD, fg="black" if z in d.zones else FG)
        self._loading = False
        self.refresh_controls()

    def refresh_controls(self):  # destek maskesi: desteklenmeyen kontroller pasif
        d = self.cur
        if not d: return
        sup, multi = d.supported, d.n > 1
        caps = {n: ok for n, ok, _ in d.caps()}
        u = USES.get(d.effect, ()) if sup else ()
        self.cb_ef.config(values=d.effects())
        en(self.cb_ef, sup); en(self.chk_on, sup)
        en(self.cb_dir, sup and "dir" in u and multi)
        en(self.btn_c1, sup and "color" in u); en(self.btn_c2, sup and "color2" in u)
        en(self.sl["bright"][0], sup); en(self.sl["speed"][0], "speed" in u); en(self.sl["width"][0], "width" in u and multi)
        zk = caps["Bölgesel renk"]
        for b in self.zbtn.values(): en(b, zk)
        for b in (self.btn_key, self.btn_keyc, *self.gbtns): en(b, caps["Tuş bazlı renk"])
        en(self.btn_clr, zk or caps["Tuş bazlı renk"])
        en(self.btn_r1, caps["Tuş basma tepkisi"]); en(self.btn_r2, caps["Tıklama tepkisi"]); en(self.btn_r3, caps["Sese duyarlı"])
        en(self.cb_am, caps["Sese duyarlı"]); en(self.sl_sens, caps["Sese duyarlı"])

    def show_caps(self):
        for w in self.f_ca.winfo_children(): w.destroy()
        d = self.cur; caps = d.caps()
        self.lab(self.f_ca, f"{sum(1 for c in caps if c[1])} / {len(caps)} özellik destekleniyor", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=(10, 6))
        for name, ok, note in caps:
            self.lab(self.f_ca, ("✓  " if ok else "✗  ") + name + ("" if ok or not note else f"   — {note}"), fg=OKC if ok else "#6a6f90").pack(anchor="w", padx=18)
        if d.modes: self.lab(self.f_ca, "Cihazın donanım modları: " + ", ".join(d.modes), fg=MUTED, wraplength=720, justify="left").pack(anchor="w", padx=14, pady=10)

    # ---------- Önizleme (sanal klavye / LED çubuğu) ----------
    def build_preview(self):
        d, cv = self.cur, self.pv
        cv.delete("all"); self.kb_items, self.led_items = None, []
        if d.cat == "Klavye":
            kl = d.kl; U = min(40, 770 / kl.W); ox, oy = 16, 10
            cv.config(height=int(kl.H * U) + 30); self.kb_items = {}; self.pvg = (ox, oy, U)
            for k in kl.keys:
                x0, y0, dim = ox + k["x"] * U, oy + k["y"] * U, k["id"] in d.dim
                r = cv.create_rectangle(x0 + 2, y0 + 2, x0 + k["w"] * U - 2, y0 + k["h"] * U - 2, fill="#0f1120" if dim else "#14172a",
                                        outline="#1c2038" if dim else "#2a3050", width=2)
                t = cv.create_text(x0 + k["w"] * U / 2, y0 + k["h"] * U / 2, text=DISP.get(k["id"], k["id"]),
                                   fill="#444a6a" if dim else FG, font=("Segoe UI", 8 if U >= 30 else 7, "bold"))
                self.kb_items[k["id"]] = (r, t)
            yb = oy + kl.H * U
            for i in (1, 2):
                x = ox + kl.W * U * i / 3
                cv.create_line(x, yb, x, yb + 10, fill=MUTED, dash=(2, 2))
            for i, z in enumerate(ZONES): cv.create_text(ox + kl.W * U * (i + .5) / 3, yb + 18, text=z, fill=MUTED, font=("Segoe UI", 8))
        else:
            cv.config(height=90); n = d.n; cnt = min(n, 160); W = 600
            sp = W / cnt; size = min(34, sp) * .8
            for i in range(cnt):
                cx, cy = 20 + sp * (i + .5), 45
                it = (cv.create_oval(cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2, fill="#14172a", outline="") if cnt <= 48 else
                      cv.create_rectangle(cx - sp / 2, 25, cx + sp / 2, 65, fill="#14172a", outline=""))
                self.led_items.append((it, int(i * n / cnt)))

    def draw_preview(self):
        d = self.cur
        if not d: return
        now, cv = time.time(), self.pv
        afk = self.afk if self.afk_now else None
        c = d.ctx(now, afk)
        if self.kb_items:
            for vid, (r, t) in self.kb_items.items():
                if vid in d.dim: continue
                col = d.pix(c, d.kl.X[vid], d.kl.Y[vid], vid) if d.supported else (20, 23, 42)
                col = col if sum(col) > 18 else (20, 23, 42)
                age = now - flash.get(vid, 0)
                if vid in held: col, out, wd = tuple(min(255, a + 90) for a in col), "#ffffff", 3
                elif age < .35: col, out, wd = tuple(min(255, a + 90 * (1 - age / .35)) for a in col), "#ffffff", 2
                else: out, wd = "#2a3050", 2
                if vid in self.sel_keys: out, wd = "#00e5ff", 3
                self.pv.itemconfig(r, fill=hx(col), outline=out, width=wd)
                self.pv.itemconfig(t, fill="#10121e" if (col[0] * .3 + col[1] * .6 + col[2] * .1) > 150 else FG)
        else:
            for it, i in self.led_items:
                x, y = d.pos[i]
                self.pv.itemconfig(it, fill=hx(d.pix(c, x, y, None) if d.supported else (20, 23, 42)))

    def vk_at(self, e):
        if not self.kb_items: return None
        ox, oy, U = self.pvg
        for k in self.cur.kl.keys:
            if ox + k["x"] * U <= e.x <= ox + (k["x"] + k["w"]) * U and oy + k["y"] * U <= e.y <= oy + (k["y"] + k["h"]) * U: return k["id"]

    def update_sel(self):
        n = len(self.sel_keys)
        txt = "Seçili tuş: —" if not n else f"Seçili tuş: {DISP.get(next(iter(self.sel_keys)), next(iter(self.sel_keys)))}" if n == 1 else f"Seçili: {n} tuş"
        try: self.lbl_sel.config(text=txt)
        except Exception: pass

    def select_group(self, name):
        d = self.cur
        if not d: return
        g = GROUPS[name]
        self.sel_keys = {k for k in (d.kl.X if g is None else g) if k in d.kl.X and k not in d.dim}
        self.update_sel()

    def pv_click(self, e):
        k = self.vk_at(e)
        if not k or k in self.cur.dim: return
        if e.state & 0x0005: self.sel_keys ^= {k}  # Shift / Ctrl = çoklu seçim
        else: self.sel_keys = {k}
        self.update_sel(); self.nb.select(self.f_kb)

    def pv_double(self, e):
        k = self.vk_at(e)
        if k and k not in self.cur.dim and any(n == "Tuş bazlı renk" and ok for n, ok, _ in self.cur.caps()):
            self.sel_keys = {k}; self.update_sel(); self.pick_key()

    # ---------- Ayar işlemleri ----------
    def set(self, k, v):
        if self._loading or not self.cur: return
        if not self.cur.supported and k != "on": return  # desteklenmeyen aygıta özellik uygulanmaz
        setattr(self.cur, k, v); self.cur.touch(); self.dirty = True

    def use_effect(self, name):
        if self.cur and name in self.cur.effects():
            self.set("effect", name); self.v_ef.set(name); self.refresh_controls()

    def pick(self, field):
        d = self.cur
        if not d: return
        c = colorchooser.askcolor(color=hx(getattr(d, field)))[0]
        if c:
            self.set(field, tuple(int(x) for x in c)); (self.btn_c1 if field == "color" else self.btn_c2).config(bg=hx(getattr(d, field)))

    def pick_zone(self, z):
        d = self.cur
        c = colorchooser.askcolor(color=hx(d.zones.get(z, d.color)))[0]
        if c: d.zones[z] = tuple(int(x) for x in c); d.touch(); self.dirty = True; self.zbtn[z].config(bg=hx(d.zones[z]), fg="black")

    def clear_zone(self, z):
        d = self.cur
        if d and z in d.zones: del d.zones[z]; d.touch(); self.dirty = True; self.zbtn[z].config(bg=CARD, fg=FG)

    def pick_key(self):
        d = self.cur
        if not d or not self.sel_keys: return
        c = colorchooser.askcolor(color=hx(d.keys.get(sorted(self.sel_keys)[0], d.color)))[0]
        if c:
            for k in self.sel_keys: d.keys[k] = tuple(int(x) for x in c)
            d.touch(); self.dirty = True

    def clear_key(self):
        d = self.cur
        if d:
            for k in self.sel_keys: d.keys.pop(k, None)
            d.touch(); self.dirty = True

    def clear_all_overrides(self):
        d = self.cur
        if d: d.keys.clear(); d.zones.clear(); d.touch(); self.dirty = True; self.load_controls()

    def apply_all(self):
        if not self.cur: return
        for d in self.devs:
            if not d.supported: continue
            for k in ("on", "color", "color2", "bright", "speed", "width", "direction"): setattr(d, k, getattr(self.cur, k))
            if self.cur.effect in d.effects(): d.effect = self.cur.effect
            d.touch()
        self.dirty = True

    def save(self):
        for d in self.devs: self.saved[d.key] = {k: getattr(d, k) for k in FIELDS}
        self.saved["_afk"] = {k: getattr(self.afk, k) for k in AFK_FIELDS}
        safety.save_json(CFG, self.saved)
        self.dirty = False

    # ---------- Hızlı Panel (masaüstü, her zaman üstte) ----------
    def set_all(self, k, v):
        for d in self.devs:
            if d.supported: setattr(d, k, v); d.touch()
        self.dirty = True
        if self.cur: self.load_controls()

    def all_color(self, c):
        for d in self.devs:
            if not d.supported: continue
            d.color, d.on = c, True
            if d.effect in ("Gökkuşağı", "Kapalı"): d.effect = "Sabit"
            d.touch()
        self.dirty = True
        if self.cur: self.load_controls()

    def all_effect(self, name):
        for d in self.devs:
            if d.supported and name in d.effects(): d.effect, d.on = name, True; d.touch()
        self.dirty = True
        if self.cur: self.load_controls()

    def toggle_all(self):
        on = not any(d.on for d in self.devs if d.supported)
        for d in self.devs:
            if d.supported: d.on = on; d.touch()
        self.dirty = True
        if self.cur: self.load_controls()

    def toggle_panel(self):
        if self.qp and self.qp.winfo_exists(): self.qp.destroy(); self.qp = None; return
        w = self.qp = tk.Toplevel(self.root)
        w.overrideredirect(True); w.attributes("-topmost", True); w.configure(bg=CARD, highlightbackground=ACC, highlightthickness=1)
        w.geometry(f"300x470+{w.winfo_screenwidth() - 330}+{w.winfo_screenheight() - 540}")
        head = tk.Frame(w, bg=CARD); head.pack(fill="x")
        lg = LiveLogo(head, 14, CARD); lg.pack(side="left", padx=8, pady=4); self.logos.append(lg)
        tk.Button(head, text="✕", command=self.toggle_panel, bd=0, bg=CARD, fg=FG, activebackground=BADC).pack(side="right", padx=6)
        off = [0, 0]
        def dn(e): off[0], off[1] = e.x_root - w.winfo_x(), e.y_root - w.winfo_y()
        def mv(e): w.geometry(f"+{e.x_root - off[0]}+{e.y_root - off[1]}")
        for x in (head, lg): x.bind("<Button-1>", dn); x.bind("<B1-Motion>", mv)
        ref = self.cur or next((d for d in self.devs if d.supported), None)
        for key, name in (("bright", "Parlaklık"), ("speed", "Hız"), ("width", "Dalgalanma")):
            tk.Label(w, text=name, bg=CARD, fg=FG).pack(anchor="w", padx=12)
            s = ttk.Scale(w, from_=1, to=100, orient="horizontal", command=lambda v, k=key: self.set_all(k, int(float(v))))
            if ref: s.set(getattr(ref, key))
            s.pack(fill="x", padx=12, pady=(0, 4))
        tk.Label(w, text="Hazır renkler", bg=CARD, fg=FG).pack(anchor="w", padx=12, pady=(6, 2))
        g = tk.Frame(w, bg=CARD); g.pack(padx=12, fill="x")
        for i, (h, c) in enumerate(PRESETS):
            tk.Button(g, bg=h, bd=0, width=4, height=1, activebackground=h, command=lambda c=c: self.all_color(c)).grid(row=i // 4, column=i % 4, padx=3, pady=3, sticky="ew")
            g.columnconfigure(i % 4, weight=1)
        tk.Label(w, text="Hazır efektler", bg=CARD, fg=FG).pack(anchor="w", padx=12, pady=(8, 2))
        g = tk.Frame(w, bg=CARD); g.pack(padx=12, fill="x")
        for i, (t, e) in enumerate((("Sabit", "Sabit"), ("Nefes", "Nefes"), ("Gökkuşağı", "Gökkuşağı"), ("Dalga", "Renkli Dalga"), ("Geçiş", "Renk Geçişi"), ("Döngü", "Döngü Yanma"))):
            self.btn(g, t, lambda e=e: self.all_effect(e), BG, FG).grid(row=i // 3, column=i % 3, padx=3, pady=3, sticky="ew"); g.columnconfigure(i % 3, weight=1)
        v = tk.BooleanVar(value=self.afk.on)
        tk.Checkbutton(w, text="AFK modu", variable=v, command=lambda: self.afk_set("on", v.get()), bg=CARD, fg=FG, selectcolor=BG, activebackground=CARD, activeforeground=FG).pack(anchor="w", padx=10, pady=(8, 0))
        r = tk.Frame(w, bg=CARD); r.pack(fill="x", padx=12, pady=8)
        self.btn(r, "Tümü Aç/Kapat", self.toggle_all, ACC, "white").pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.btn(r, "Ana Pencere", lambda: self.cmds.append("show"), BG, FG).pack(side="left", fill="x", expand=True)
        tk.Label(w, text="Kısayol: Ctrl+Alt+L panel · Ctrl+Alt+O aç/kapat", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).pack(pady=(0, 6))

    # ---------- AFK Modu ----------
    def afk_active(self, t):
        if t < self.preview_until: return True
        return self.afk.on and idle_seconds() >= self.afk.timeout

    def afk_set(self, k, v):
        setattr(self.afk, k, v); self.afk_ver += 1; self.dirty = True

    def open_afk(self):
        if self.afk_win and self.afk_win.winfo_exists(): self.afk_win.lift(); return
        w = self.afk_win = tk.Toplevel(self.root)
        w.title("AFK Modu"); w.geometry("430x760"); w.configure(bg=PANEL)
        tk.Label(w, text="AFK Modu", font=("Segoe UI", 16, "bold"), bg=PANEL, fg=ACC).pack(anchor="w", padx=14, pady=(10, 0))
        tk.Label(w, text="Klavye/mouse boşta kalınca tüm aygıtlarda çalışır.\nTuşa basınca veya mouse'u oynatınca anında normale döner.", bg=PANEL, fg=MUTED, justify="left").pack(anchor="w", padx=14, pady=4)
        self.v_afk = tk.BooleanVar(value=self.afk.on)
        tk.Checkbutton(w, text="AFK modu aktif", variable=self.v_afk, command=lambda: self.afk_set("on", self.v_afk.get()), bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(anchor="w", padx=14, pady=4)
        tk.Label(w, text="Boşta kalma süresi (saniye)", bg=PANEL, fg=FG).pack(anchor="w", padx=14)
        s = tk.Scale(w, from_=5, to=600, resolution=5, orient="horizontal", bg=PANEL, fg=FG, troughcolor=BG, highlightthickness=0, command=lambda v: self.afk_set("timeout", int(v)))
        s.set(self.afk.timeout); s.pack(fill="x", padx=14)
        tk.Label(w, text="AFK efekti (döngü yanma, yanıp sönme, renk geçişi...)", bg=PANEL, fg=FG).pack(anchor="w", padx=14, pady=(6, 0))
        v1 = tk.StringVar(value=self.afk.effect)
        cb = ttk.Combobox(w, textvariable=v1, values=AFK_EFFECTS, state="readonly"); cb.pack(fill="x", padx=14, pady=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self.afk_set("effect", v1.get()))
        tk.Label(w, text="Yön (soldan sağa, sağdan sola, ortadan iki yana, kenarlardan ortaya)", bg=PANEL, fg=FG).pack(anchor="w", padx=14)
        v2 = tk.StringVar(value=self.afk.direction)
        cb2 = ttk.Combobox(w, textvariable=v2, values=DIRS, state="readonly"); cb2.pack(fill="x", padx=14, pady=4)
        cb2.bind("<<ComboboxSelected>>", lambda e: self.afk_set("direction", v2.get()))
        cr = tk.Frame(w, bg=PANEL); cr.pack(fill="x", padx=14, pady=4)
        def pk(field, b):
            c = colorchooser.askcolor(color=hx(getattr(self.afk, field)))[0]
            if c: self.afk_set(field, tuple(int(x) for x in c)); b.config(bg=hx(getattr(self.afk, field)))
        b1 = self.btn(cr, "AFK Rengi", lambda: pk("color", b1), hx(self.afk.color), "white"); b1.pack(side="left", fill="x", expand=True, padx=(0, 4))
        b2 = self.btn(cr, "2. Renk (geçiş)", lambda: pk("color2", b2), hx(self.afk.color2), "white"); b2.pack(side="left", fill="x", expand=True)
        for key, name in (("bright", "Parlaklık"), ("speed", "Hız / yanıp sönme hızı"), ("width", "Kalınlık")):
            tk.Label(w, text=name, bg=PANEL, fg=FG).pack(anchor="w", padx=14)
            sc = tk.Scale(w, from_=1, to=100, orient="horizontal", bg=PANEL, fg=FG, troughcolor=BG, highlightthickness=0, command=lambda v, k=key: self.afk_set(k, int(v)))
            sc.set(getattr(self.afk, key)); sc.pack(fill="x", padx=14)
        self.btn(w, "6 sn Önizle", lambda: setattr(self, "preview_until", time.time() + 6), BG, FG).pack(pady=8)
        self.afk_lbl = tk.Label(w, text="", bg=PANEL, fg=MUTED); self.afk_lbl.pack()

    def update_afk_ui(self):
        if self.afk_win and self.afk_win.winfo_exists():
            self.afk_lbl.config(text=f"Boşta: {int(idle_seconds())} sn  |  Durum: {'AFK modu AKTİF' if self.afk_now else 'Normal'}")

    # ---------- Tray ----------
    def make_tray(self):
        self.icon = None
        if not pystray: return
        img = Image.new("RGB", (64, 64), BG)
        ImageDraw.Draw(img).ellipse((8, 8, 56, 56), fill=ACC)
        menu = pystray.Menu(pystray.MenuItem("Göster", lambda i, m: self.cmds.append("show"), default=True),
                            pystray.MenuItem("Hızlı Panel", lambda i, m: self.cmds.append("panel")),
                            pystray.MenuItem("Tümü Aç/Kapat", lambda i, m: self.cmds.append("toggle")),
                            pystray.MenuItem("Çıkış", lambda i, m: self.cmds.append("quit")))
        try:
            self.icon = pystray.Icon(APP, img, APP, menu); self.icon.run_detached()
        except Exception:
            log.exception("Tepsi simgesi oluşturulamadı"); self.icon = None

    def update_tray(self, cols):
        if not self.icon or time.time() - self.tray_t < 1: return
        self.tray_t = time.time()
        try:
            avg = tuple(int(sum(c[j] for c in cols) / len(cols)) for j in range(3))
            img = Image.new("RGB", (64, 64), BG)
            ImageDraw.Draw(img).ellipse((8, 8, 56, 56), fill=tuple(int(v) for v in blend(avg)))
            self.icon.icon = img
        except Exception: pass

    def on_close(self):
        if self.icon: self.root.withdraw()
        else: self.quit()

    def quit(self):
        self.running = False
        for d in self.devs:
            try: d.d.set_colors([RGBColor(0, 0, 0)] * d.n)
            except Exception: pass
        self.save()
        try:
            if self.icon: self.icon.stop()
        except Exception: pass
        if self.proc:
            try: self.proc.terminate()
            except Exception: pass
        self.root.destroy()

    def logo_state(self):  # logonun rengi/parlaklığı gerçek LED çıkışından gelir
        d = self.cur if self.cur and self.cur.supported else next((x for x in self.devs if x.supported), None)
        if not d: return [(124, 92, 255)] * 9, 100
        afk = self.afk if self.afk_now else None
        c = d.ctx(time.time(), afk)
        br = 0 if (not d.on or c.effect == "Kapalı") else c.s.bright
        return [d.pix(c, i / 8, .5, None) for i in range(9)], br

    def tick(self):  # hata olsa da döngü durmaz
        try: self._tick()
        except Exception: log.exception("tick hatası")
        finally:
            if self.running:
                try: self.root.after(66, self.tick)
                except Exception: pass

    def _tick(self):  # tüm UI işleri burada (thread-safe)
        if time.time() - self.last_show_check > 1:
            self.last_show_check = time.time()
            if winint.take_show_request(DATA): self.root.deiconify(); self.root.lift()
        while self.cmds:
            c = self.cmds.pop(0)
            if c == "show": self.root.deiconify(); self.root.lift()
            elif c == "quit": return self.quit()
            elif c == "refresh": self.refresh()
            elif c == "panel": self.toggle_panel()
            elif c == "toggle": self.toggle_all()
            elif c == "reconnect": self.connect(True)
            elif c == "noserver": messagebox.showinfo(APP, "Işık motoru başlatılamadı.\nYönetici olarak çalıştırdığınızdan emin olun.")
        vis = self.root.state() != "withdrawn"
        if vis and self.cur:
            self.draw_preview()
            self.lvl["value"] = min(100, S["raw"] * self.cur.sens / 20 * 100)
        if vis: self.update_afk_ui()
        self.logos = [l for l in self.logos if l.winfo_exists()]
        cols, br = self.logo_state()
        for l in self.logos:
            if vis or l is not self.logo: l.paint(cols, br)
        self.update_tray(cols)

    # ---------- Aygıt bağlantısı ----------
    def connect(self, quiet=False):
        if self.reconnecting: return
        self.reconnecting = True
        self.save()
        self.status.config(text="Aygıtlar taranıyor..." if not quiet else "Bağlantı yenileniyor...")
        threading.Thread(target=self._connect, args=(quiet,), daemon=True).start()

    def _connect(self, quiet=False):
        try:
            client = None
            for attempt in range(8 if quiet else 25):
                if not self.running: return
                try: client = OpenRGBClient(name=APP); break
                except Exception:
                    if attempt == 0 and (not self.proc or self.proc.poll() is not None): self.start_server()
                    time.sleep(1)
            if not client:
                if not quiet: self.cmds.append("noserver")
                return
            if self.proc and not quiet: time.sleep(3)  # sunucu taramayı bitirsin
            try: client = OpenRGBClient(name=APP)
            except Exception: pass
            devs = []
            for i, d in enumerate(client.devices):
                try: devs.append(Dev(d, f"{d.name}#{i}", self.saved))
                except Exception: log.exception("Aygıt atlandı: %s", getattr(d, "name", "?"))
            self.client, self.devs = client, devs
            self.cmds.append("refresh")
        except Exception: log.exception("Bağlantı hatası")
        finally: self.reconnecting = False

    def start_server(self):
        for p in (os.path.join(BASE, "OpenRGB", "OpenRGB.exe"), os.path.join(BASE, "OpenRGB.exe")):
            if os.path.exists(p):
                self.proc = subprocess.Popen([p, "--server", "--startminimized"], cwd=os.path.dirname(p), creationflags=NOWIN | 0x4000)
                time.sleep(4); return

    # ---------- Motor ----------
    def on_key(self, key):
        global last_input
        last_input = time.time()
        lb = vk_label(key)
        if lb: held.add(lb); flash[lb] = time.time()
        if key in pressed: return
        pressed.add(key)
        with rlock:
            ripples.append((lb, random.random(), time.time()))
            while ripples and time.time() - ripples[0][2] > 3: ripples.pop(0)

    def on_release(self, key):
        pressed.discard(key); held.discard(vk_label(key))

    def on_click(self, x, y, button, down):
        global last_input
        last_input = time.time()
        if down:
            with rlock:
                clicks.append(time.time())
                while clicks and time.time() - clicks[0] > 2: clicks.pop(0)

    def poll_audio(self):  # Windows ana çıkış sesinin anlık tepe seviyesi
        try:
            if self.meter is None:
                CoInitialize()
                dev = AudioUtilities.GetSpeakers(); dev = getattr(dev, "_dev", dev)
                self.meter = ctypes.cast(dev.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None), ctypes.POINTER(IAudioMeterInformation))
            if self.meter: S["raw"] = max(float(self.meter.GetPeakValue()), S["raw"] * .85)
        except Exception:
            self.meter = False; AUDIO["ok"] = False

    def loop(self):
        while self.running:
            t = time.time()
            try: self._frame(t)
            except Exception: log.exception("Döngü hatası"); time.sleep(.5)
            time.sleep(max(0.01, 1 / self.fps - (time.time() - t)))

    def _frame(self, t):
        afk = self.afk if self.afk_active(t) else None
        self.afk_now = afk is not None
        if afk is None and AUDIO["ok"] and any(d.on and d.supported and d.effect == "Sese Duyarlı" for d in self.devs): self.poll_audio()
        else: S["raw"] *= .8
        for d in list(self.devs):
            if not d.supported: continue
            s = afk or d
            static = (not d.on) or s.effect in ("Sabit", "Kapalı")
            sig = (d.ver, afk is not None, self.afk_ver if afk else 0)
            if static and sig == d.last and t - d.lastt < 3: continue  # değişmediyse gönderme
            try: cols = d.render(t, afk)
            except Exception:
                log.exception("Efekt hatası, Sabit'e dönüldü"); s.effect = "Sabit"; d.touch(); continue
            try:
                d.d.set_colors(cols, fast=True); d.fail = 0; d.last, d.lastt = sig, t
            except Exception as e:  # cihaz koptu / sunucu kapandı: yeniden bağlanmayı dene
                d.fail += 1
                if d.fail == 1: log.warning("LED yazma hatası (%s): %s", d.d.name, e)
                if d.fail >= 30 and (d.fail - 30) % 300 == 0 and not self.reconnecting: self.cmds.append("reconnect")
        if self.dirty and t - self.lastsave > 2: self.save(); self.lastsave = t


def main():
    if "--autostart-on" in sys.argv: winint.set_autostart(True); return    # kurulum sihirbazı kullanır
    if "--autostart-off" in sys.argv: winint.set_autostart(False); return  # kaldırıcı kullanır
    if not winint.single_instance(): winint.request_show(DATA); return    # zaten çalışıyorsa pencereyi öne getir
    try: App()
    except Exception: log.exception("Uygulama başlatılamadı")


if __name__ == "__main__":
    main()