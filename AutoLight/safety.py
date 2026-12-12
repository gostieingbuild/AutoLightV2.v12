"""AutoLight - hata yönetimi: günlük (log), güvenli ayar okuma/yazma, çökme kancaları."""
import json, os, shutil, sys, threading, logging, functools
from logging.handlers import RotatingFileHandler

log = logging.getLogger("AutoLight")


def setup(data_dir):
    """Günlük dosyasını kurar; yakalanmamış hataları çökmeden günlüğe yazar."""
    try:
        h = RotatingFileHandler(os.path.join(data_dir, "autolight.log"), maxBytes=256_000, backupCount=2, encoding="utf-8")
    except Exception:
        h = logging.NullHandler()
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.setLevel(logging.INFO)
    if not log.handlers: log.addHandler(h)
    sys.excepthook = lambda t, v, tb: log.error("Yakalanmamış hata", exc_info=(t, v, tb))
    threading.excepthook = lambda a: log.error("İş parçacığı hatası (%s)", getattr(a.thread, "name", "?"),
                                               exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    return log


def load_json(path, default=None):
    """Ayar dosyasını okur. Bozuksa .bad olarak ayırır, yedekten (.bak) dener, olmazsa varsayılana döner."""
    for p in (path, path + ".bak"):
        try:
            with open(p, encoding="utf-8") as f: data = json.load(f)
            if isinstance(data, dict):
                if p != path: log.warning("Ayarlar yedekten yüklendi")
                return data
            raise ValueError("beklenmeyen biçim")
        except FileNotFoundError: continue
        except Exception as e:
            log.warning("Bozuk ayar dosyası %s: %s", p, e)
            try: os.replace(p, p + ".bad")
            except Exception: pass
    return {} if default is None else default


def save_json(path, data):
    """Atomik yazma: yarım kalan yazma ayarları bozamaz."""
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=1)
        if os.path.exists(path):
            try: shutil.copy2(path, path + ".bak")
            except Exception: pass
        os.replace(tmp, path)
        return True
    except Exception as e:
        log.warning("Ayarlar kaydedilemedi: %s", e)
        return False


def guard(default=None):
    """Dekoratör: fonksiyondaki hatayı günlüğe yazar, uygulamayı çökertmez."""
    def deco(fn):
        @functools.wraps(fn)
        def w(*a, **k):
            try: return fn(*a, **k)
            except Exception: log.exception("%s hatası", fn.__name__); return default
        return w
    return deco
