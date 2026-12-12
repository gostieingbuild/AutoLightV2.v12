"""AutoLight - Windows entegrasyonu: kayıt defteri ile otomatik başlatma, tek örnek, öncelik, boşta süresi."""
import os, sys, time, ctypes, subprocess
from safety import log

APP = "AutoLight"
NOWIN = 0x08000000
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
try: import winreg
except Exception: winreg = None  # Windows dışı


def launch_command():
    if getattr(sys, "frozen", False): return f'"{sys.executable}" --minimized'
    exe = sys.executable
    pw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pw): exe = pw
    return f'"{exe}" "{os.path.abspath(sys.argv[0])}" --minimized'


def _read(path, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)
    except Exception: return None


def _write_run():
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:  # anahtar yoksa oluşturur
        winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, launch_command())


def _clear_disabled_flag():  # Görev Yöneticisi'nden devre dışı bırakılmışsa tekrar etkinleştir
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, APP)
    except Exception: pass


def _drop_old_task():  # eski sürüm zamanlanmış görev kullanıyordu
    try: subprocess.run(["schtasks", "/delete", "/tn", APP, "/f"], capture_output=True, creationflags=NOWIN, timeout=8)
    except Exception: pass


def autostart_enabled():
    if not winreg: return False
    v = _read(RUN_KEY, APP)
    if not v or not v[0]: return False
    a = _read(APPROVED_KEY, APP)
    if a and isinstance(a[0], (bytes, bytearray)) and a[0] and a[0][0] % 2 == 1: return False
    return True


def set_autostart(on):
    """(başarılı mı, kullanıcıya mesaj) döndürür; hiçbir durumda hata fırlatmaz."""
    if not winreg: return False, "Otomatik başlatma yalnızca Windows'ta çalışır"
    try:
        if on:
            _write_run(); _clear_disabled_flag(); _drop_old_task()
            return True, "Windows ile otomatik başlatma AÇIK"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, APP)
        except FileNotFoundError: pass  # zaten yok
        _drop_old_task()
        return True, "Windows ile otomatik başlatma KAPALI"
    except PermissionError:
        log.warning("Kayıt defteri izin hatası"); return False, "Kayıt defterine yazma izni yok"
    except Exception as e:
        log.warning("Otomatik başlatma hatası: %s", e); return False, f"Otomatik başlatma ayarlanamadı: {e}"


def autostart_sync():
    """Kendi kendini onarma: uygulama taşındıysa/yol değiştiyse kayıt defteri girdisini günceller."""
    try:
        if winreg:
            v = _read(RUN_KEY, APP)
            if v and v[0] != launch_command(): _write_run()
    except Exception as e: log.warning("Otomatik başlatma onarılamadı: %s", e)


_mutex = None
def single_instance():
    global _mutex
    try:
        k = ctypes.windll.kernel32
        _mutex = k.CreateMutexW(None, False, "Local\\AutoLight_SingleInstance")
        return k.GetLastError() != 183  # ERROR_ALREADY_EXISTS
    except Exception: return True


def request_show(data_dir):  # ikinci kopya: çalışan pencereyi öne getirmesini ister
    try: open(os.path.join(data_dir, "show.flag"), "w").close()
    except Exception: pass


def take_show_request(data_dir):
    p = os.path.join(data_dir, "show.flag")
    if os.path.exists(p):
        try: os.remove(p)
        except Exception: pass
        return True
    return False
