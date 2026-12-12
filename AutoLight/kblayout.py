"""AutoLight - sanal klavye düzeni ve klavye boyutu (Tam / TKL / Kompakt / %60) otomatik algılama."""
from types import SimpleNamespace


def _k(i, w=1, *al, h=1): return {"id": i, "w": w, "h": h, "al": tuple(a.lower() for a in (al or (i,)))}
def _g(w): return {"id": None, "w": w, "h": 1, "al": ()}
def _fk(a, b): return [_k(f"F{i}") for i in range(a, b)]
def _n(i, b, w=1, h=1):  # numpad tuşu: üreticiye göre değişen LED adlarını kapsar
    return _k(i, w, f"number pad {b}", f"num {b}", f"numpad {b}", f"keypad {b}", f"num{b}", h=h)


MAIN = [
    [_k("Esc", 1, "escape", "esc"), _g(1)] + _fk(1, 5) + [_g(.5)] + _fk(5, 9) + [_g(.5)] + _fk(9, 13),
    [_k(c) for c in "`1234567890-="] + [_k("Back", 2, "backspace")],
    [_k("Tab", 1.5)] + [_k(c) for c in "QWERTYUIOP[]"] + [_k("\\", 1.5, "\\", "ansi backslash")],
    [_k("Caps", 1.75, "caps lock")] + [_k(c) for c in "ASDFGHJKL;'"] + [_k("Enter", 2.25, "enter", "return")],
    [_k("LShift", 2.25, "left shift")] + [_k(c) for c in "ZXCVBNM,./"] + [_k("RShift", 2.75, "right shift")],
    [_k("LCtrl", 1.25, "left control", "left ctrl"), _k("LWin", 1.25, "left windows", "left super", "left gui"),
     _k("LAlt", 1.25, "left alt"), _k("Space", 6.25, "space"), _k("RAlt", 1.25, "right alt", "alt gr"),
     _k("RWin", 1.25, "right windows", "right super", "right gui", "right fn"), _k("Menu", 1.25, "menu"),
     _k("RCtrl", 1.25, "right control", "right ctrl")]]
NAV = {0: [_k("PrtSc", 1, "print screen", "prtsc", "print"), _k("ScrLk", 1, "scroll lock"), _k("Pause", 1, "pause/break", "pause", "break")],
       1: [_k("Ins", 1, "insert", "ins"), _k("Home"), _k("PgUp", 1, "page up")],
       2: [_k("Del", 1, "delete", "del"), _k("End"), _k("PgDn", 1, "page down")],
       4: [_g(1), _k("Up", 1, "up arrow", "up")],
       5: [_k("Left", 1, "left arrow", "left"), _k("Down", 1, "down arrow", "down"), _k("Right", 1, "right arrow", "right")]}
NUM = {1: [_k("NumLk", 1, "num lock", "number lock", "numlock"), _n("N/", "/"), _n("N*", "*"), _n("N-", "-")],
       2: [_n("N7", "7"), _n("N8", "8"), _n("N9", "9"), _n("N+", "+", h=2)],
       3: [_n("N4", "4"), _n("N5", "5"), _n("N6", "6"), _g(1)],
       4: [_n("N1", "1"), _n("N2", "2"), _n("N3", "3"), _n("NEnter", "enter", h=2)],
       5: [_n("N0", "0", 2), _n("N.", "."), _g(1)]}
NAV_IDS = {k["id"] for r in NAV.values() for k in r if k["id"]}
NUM_IDS = {k["id"] for r in NUM.values() for k in r if k["id"]}
F_IDS = {f"F{i}" for i in range(1, 13)}

DISP = {"LShift": "Shift", "RShift": "Shift", "LCtrl": "Ctrl", "RCtrl": "Ctrl", "LWin": "Win", "RWin": "Win",
        "LAlt": "Alt", "RAlt": "Alt", "Up": "↑", "Down": "↓", "Left": "←", "Right": "→", "NEnter": "Ent", "NumLk": "Num"}
for _i in NUM_IDS:
    if _i.startswith("N") and _i not in DISP: DISP[_i] = _i[1:]


def build(fn=True, nav=True, num=True):
    """Seçilen bölümlerle bir klavye düzeni üretir; X/Y 0..1 aralığında normalize konumlardır."""
    ry = [0, 1.2, 2.2, 3.2, 4.2, 5.2] if fn else [None, 0, 1, 2, 3, 4]
    H, keys = (6.2 if fn else 5.0), []

    def place(row, items, x):
        y = ry[row]
        if y is None: return
        for k in items:
            if k["id"]: keys.append({"id": k["id"], "x": x, "y": y, "w": k["w"], "h": k["h"]})
            x += k["w"]
    for r, row in enumerate(MAIN): place(r, row, 0.0)
    W = 15.0
    if nav:
        for r, items in NAV.items(): place(r, items, W + .25)
        W += 3.25
    if num:
        for r, items in NUM.items(): place(r, items, W + .25)
        W += 4.25
    name = ("Tam boy" if num else "TKL" if nav else "Kompakt (F tuşlu)" if fn else "%60 kompakt") + f" · {len(keys)} tuş"
    return SimpleNamespace(keys=keys, W=W, H=H, name=name,
                           X={k["id"]: (k["x"] + k["w"] / 2) / W for k in keys},
                           Y={k["id"]: (k["y"] + k["h"] / 2) / H for k in keys})


FULL = build(True, True, True)
ALIAS = {}
for _r in list(MAIN) + list(NAV.values()) + list(NUM.values()):
    for _k_ in _r:
        if _k_["id"]:
            for _a in _k_["al"]: ALIAS.setdefault(_a, _k_["id"])


def detect(ids, n=0):
    """Eşleşen tuşlardan (yoksa LED sayısından) klavye boyutunu otomatik bulur."""
    ids = set(ids)
    if len(ids) >= 20:
        num = bool(ids & NUM_IDS)
        return build(bool(ids & F_IDS), num or bool(ids & NAV_IDS), num)
    if n >= 98: return build(True, True, True)
    if n >= 80: return build(True, True, False)
    if n >= 68: return build(True, False, False)
    return build(False, False, False)
