"""
NXDeck / Qlaunch UI — Launcher Android / Multiplataforma
Código completo, integrado y corregido (main.py).
"""

import datetime
import subprocess
import os
import platform
import webbrowser
import math
import shutil
import json
import urllib.parse
import urllib.request
import urllib.error
import threading
import time
import re
import unicodedata
import hashlib
from concurrent.futures import ThreadPoolExecutor

from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, Screen, FadeTransition
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.slider import Slider
from kivy.uix.textinput import TextInput
from kivy.core.window import Window
from kivy.core.image import Image as CoreImage
from kivy.core.audio import SoundLoader
from kivy.clock import Clock
from kivy.animation import Animation
from kivy.graphics import (
    Color, RoundedRectangle, Rectangle, Line,
    Ellipse, Triangle, Mesh, PushMatrix, PopMatrix, Scale,
    InstructionGroup
)
from kivy.properties import NumericProperty, BooleanProperty
from kivy.utils import get_color_from_hex
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior

# En Android platform.system() devuelve "Linux", asi que hay que detectarlo aparte
try:
    from kivy.utils import platform as _kivy_platform
except Exception:
    _kivy_platform = ""
IS_ANDROID = (
    _kivy_platform == "android"
    or "ANDROID_ARGUMENT" in os.environ
    or "ANDROID_PRIVATE" in os.environ
    or "ANDROID_STORAGE" in os.environ
)
IS_PC = (not IS_ANDROID) and platform.system() in ("Windows", "Darwin", "Linux")

if IS_PC:
    Window.fullscreen = "auto"
    Window.borderless = True

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ICON_DIR = os.path.join(APP_DIR, "assets", "icons")
_ICON_TEX_CACHE = {}
_ANDROID_PKG_TEX_CACHE = {}

CURRENT_VERSION = "0.5.0"  # el workflow la reemplaza con el tag al publicar (vX.Y.Z)
# Texto que se muestra en Ajustes > Acerca de. Cambialo en cada version.
WHATS_NEW = "Novedades: juegos de PSP (PPSSPP), Switch (Eden) y GameHub por carpeta, aviso de actualización al abrir la app, tamaño de tarjetas regulable (Ajustes > Pantalla), buscador por nombre al importar apps, buscador y carátulas automáticas en el eShop y 75 ports nuevos."
GITHUB_OWNER = "juanpablosala22-spec"
GITHUB_REPO = "NXDECK-1.0.0.0.1"


def _get_app_config():
    try:
        app = App.get_running_app()
        if app and hasattr(app, "config_data"):
            return app.config_data or {}
    except Exception:
        pass
    return {}


_SOUND_CACHE = {}

# Sonidos que cambian con el tema PS5
PS5_SOUNDS = {
    "moverse entre tarjetas.wav": "ps5_scroll.wav",
    "Enter & Back.wav": "ps5_select.wav",
    "back": "ps5_back.wav",
}


def play_sound(filename):
    cfg = _get_app_config()
    if not cfg.get("sound_enabled", True):
        return
    if cfg.get("launcher_theme") == "ps5":
        filename = PS5_SOUNDS.get(filename, filename)
    elif filename == "back":
        filename = "Enter & Back.wav"
    try:
        if filename not in _SOUND_CACHE:
            p = os.path.join(APP_DIR, "assets", "sounds", filename)
            if os.path.exists(p):
                snd = SoundLoader.load(p)
                if snd:
                    _SOUND_CACHE[filename] = snd
        snd = _SOUND_CACHE.get(filename)
        if snd:
            snd.stop()
            snd.play()
    except Exception:
        pass


def is_pc_mode():
    cfg = _get_app_config()
    force = (cfg.get("force_mode") or "auto").lower()
    if force == "pc":
        return True
    if force in ("android", "celular", "mobile"):
        return False
    return IS_PC


LAUNCHER_THEMES = ("switch", "xmb", "ps5")
LAUNCHER_THEME_NAMES = {"switch": "Switch", "xmb": "XMB", "ps5": "PS5"}


def home_screen_name():
    """Pantalla principal activa segun el tema del launcher ('home' = Switch, 'xmb' = XMB, 'ps5' = PS5)."""
    try:
        app = App.get_running_app()
        theme = _get_app_config().get("launcher_theme")
        if theme in ("xmb", "ps5") and app and app.root and app.root.has_screen(theme):
            return theme
    except Exception:
        pass
    return "home"


def set_launcher_theme(manager, theme):
    """Guarda el tema y crea su pantalla si todavía no existe."""
    app = App.get_running_app()
    if not app or theme not in LAUNCHER_THEMES:
        return
    app.config_data["launcher_theme"] = theme
    app.save_config()
    if manager and theme == "xmb" and not manager.has_screen("xmb"):
        manager.add_widget(XmbScreen(name="xmb"))
    if manager and theme == "ps5" and not manager.has_screen("ps5"):
        manager.add_widget(Ps5Screen(name="ps5"))


def reload_home_screens(manager, select_first=False):
    """Refresca la lista de juegos en las pantallas principales que existan."""
    for name in ("home", "xmb", "ps5"):
        try:
            if manager and manager.has_screen(name):
                scr = manager.get_screen(name)
                if hasattr(scr, "reload_games"):
                    scr.reload_games(select_first=select_first)
        except Exception:
            pass


# ── Paleta Qlaunch Horizon OS ────────────────────────────────────────────────
BG          = get_color_from_hex("#ebebeb")
SURFACE     = get_color_from_hex("#ffffff")
CARD_BG     = get_color_from_hex("#ffffff")
DIVIDER     = get_color_from_hex("#cdcdcd")
TEXT_MAIN   = get_color_from_hex("#2d2d2d")
TEXT_SUB    = get_color_from_hex("#6e6e6e")
SEL_CYAN    = get_color_from_hex("#0ab9e6")
SEL_PULSE   = get_color_from_hex("#4ee2ff")
NRED        = get_color_from_hex("#e60012")
NBLU        = get_color_from_hex("#0ab9e6")
NYLW        = get_color_from_hex("#ffcc00")
NGRN        = get_color_from_hex("#00c851")
NORG        = get_color_from_hex("#ff6600")
WHITE       = (1, 1, 1, 1)
BLACK       = (0, 0, 0, 1)


def apply_theme_from_config():
    cfg = _get_app_config()
    dark_mode = bool(cfg.get("dark_mode", False))

    global BG, SURFACE, CARD_BG, DIVIDER, TEXT_MAIN, TEXT_SUB, SEL_CYAN, SEL_PULSE

    if not dark_mode:
        BG        = get_color_from_hex("#ebebeb")
        SURFACE   = get_color_from_hex("#ffffff")
        CARD_BG   = get_color_from_hex("#ffffff")
        DIVIDER   = get_color_from_hex("#cccccc")
        TEXT_MAIN = get_color_from_hex("#2d2d2d")
        TEXT_SUB  = get_color_from_hex("#6e6e6e")
        SEL_CYAN  = get_color_from_hex("#0ab9e6")
        SEL_PULSE = get_color_from_hex("#5ce6ff")
    else:
        BG        = get_color_from_hex("#2d2d2d")
        SURFACE   = get_color_from_hex("#383838")
        CARD_BG   = get_color_from_hex("#1f1f1f")
        DIVIDER   = get_color_from_hex("#4d4d4d")
        TEXT_MAIN = get_color_from_hex("#ffffff")
        TEXT_SUB  = get_color_from_hex("#b0b0b0")
        SEL_CYAN  = get_color_from_hex("#14d4ff")
        SEL_PULSE = get_color_from_hex("#80ecff")

    try:
        Window.clearcolor = BG
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────────────────────
# UTILIDADES NATIVAS (ANDROID + CLIMA + ACTUALIZACIONES OTA)
# ─────────────────────────────────────────────────────────────────────────────

def _icon_texture(name):
    if not name:
        return None
    if name in _ICON_TEX_CACHE:
        return _ICON_TEX_CACHE[name]
    try:
        for ext in (".png", ".jpg", ".jpeg"):
            p = os.path.join(ICON_DIR, f"{name}{ext}")
            if os.path.exists(p):
                tex = CoreImage(p).texture
                _ICON_TEX_CACHE[name] = tex
                return tex
    except Exception:
        pass
    _ICON_TEX_CACHE[name] = None
    return None


def _android_package_texture(pkg_name):
    if not pkg_name:
        return None
    if str(pkg_name).startswith(("psp.", "nsw.")):
        cover = _psp_cover_texture(pkg_name)
        if cover is not None:
            return cover
        pkg_name = _emu_package_for_key(pkg_name) or pkg_name
    base_pkg = pkg_name.split("/", 1)[0]
    if base_pkg in _ANDROID_PKG_TEX_CACHE:
        return _ANDROID_PKG_TEX_CACHE[base_pkg]

    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Bitmap = autoclass("android.graphics.Bitmap")
        BitmapConfig = autoclass("android.graphics.Bitmap$Config")
        Canvas = autoclass("android.graphics.Canvas")
        ByteArrayOutputStream = autoclass("java.io.ByteArrayOutputStream")
        CompressFormat = autoclass("android.graphics.Bitmap$CompressFormat")

        context = PythonActivity.mActivity
        pm = context.getPackageManager()
        drawable = pm.getApplicationIcon(base_pkg)

        size = 192
        bmp = Bitmap.createBitmap(size, size, BitmapConfig.ARGB_8888)
        canvas = Canvas(bmp)
        drawable.setBounds(0, 0, size, size)
        drawable.draw(canvas)

        stream = ByteArrayOutputStream()
        bmp.compress(CompressFormat.PNG, 100, stream)
        byte_arr = bytes(stream.toByteArray())

        from io import BytesIO
        im = CoreImage(BytesIO(byte_arr), ext="png")
        _ANDROID_PKG_TEX_CACHE[base_pkg] = im.texture
        return im.texture
    except Exception:
        _ANDROID_PKG_TEX_CACHE[base_pkg] = None
        return None


def get_battery_info():
    if IS_PC:
        return 85, True
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        IntentFilter = autoclass("android.content.IntentFilter")

        context = PythonActivity.mActivity
        ifilter = IntentFilter(Intent.ACTION_BATTERY_CHANGED)
        bat_intent = context.registerReceiver(None, ifilter)
        level = bat_intent.getIntExtra("level", -1)
        scale = bat_intent.getIntExtra("scale", -1)
        status = bat_intent.getIntExtra("status", -1)
        BatteryManager = autoclass("android.os.BatteryManager")
        is_charging = (status == BatteryManager.BATTERY_STATUS_CHARGING or status == BatteryManager.BATTERY_STATUS_FULL)

        if level >= 0 and scale > 0:
            pct = int((level / float(scale)) * 100)
            return pct, is_charging
    except Exception:
        pass
    return 100, False


def fetch_weather_data(callback):
    def worker():
        try:
            url = "https://api.open-meteo.com/v1/forecast?latitude=-31.5374&longitude=-68.5364&current_weather=true"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=6, context=_ssl_context()) as resp:
                data = json.loads(resp.read().decode())
                cw = data.get("current_weather", {})
                temp = cw.get("temperature", 22)
                code = cw.get("weathercode", 0)
                icon = "☀️" if code == 0 else ("⛅" if code in [1, 2, 3] else ("🌧️" if code >= 50 else "🌤️"))
                res = f"{icon} {int(temp)}°C"
                Clock.schedule_once(lambda dt: callback(res), 0)
        except Exception:
            Clock.schedule_once(lambda dt: callback("⛅ 22°C"), 0)

    threading.Thread(target=worker, daemon=True).start()


# Apps conocidas: se prueban una a una si los metodos de escaneo general no devuelven nada
KNOWN_APPS = [
    ("com.google.android.youtube", "YouTube"),
    ("com.netflix.mediaclient", "Netflix"),
    ("com.spotify.music", "Spotify"),
    ("com.android.chrome", "Chrome"),
    ("org.mozilla.firefox", "Firefox"),
    ("com.disney.disneyplus", "Disney+"),
    ("com.amazon.avod.thirdpartyclient", "Prime Video"),
    ("tv.twitch.android.app", "Twitch"),
    ("com.discord", "Discord"),
    ("com.whatsapp", "WhatsApp"),
    ("com.google.android.apps.youtube.music", "YouTube Music"),
    ("com.microsoft.xboxone.smartglass", "Xbox"),
    ("com.limelight", "Moonlight"),
    ("com.valvesoftware.steamlink", "Steam Link"),
    ("com.playstation.remoteplay", "PS Remote Play"),
    ("com.retroarch", "RetroArch"),
    ("com.retroarch.aarch64", "RetroArch (64 bits)"),
    ("org.dolphinemu.dolphinemu", "Dolphin"),
    ("org.ppsspp.ppsspp", "PPSSPP"),
    ("xyz.aethersx2.android", "AetherSX2"),
    ("com.winlator", "Winlator"),
    ("com.android.vending", "Play Store"),
]


def _pkg_base(p):
    return str(p or "").split("/", 1)[0]


def _norm_text(s):
    """Minusculas y sin acentos, para buscar 'pokemon' y encontrar 'Pokémon'."""
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def _make_app_entry(pkg, label, activity=""):
    return {
        "name": label or pkg,
        "icon": "android_app",
        "color": [0.12, 0.36, 0.78, 1],
        "pkg": f"{pkg}/{activity}" if activity else pkg,
        "pc": None,
        "imported": True,
    }


def scan_installed_apps():
    """Devuelve (apps, diag). Prueba 3 estrategias; diag explica que paso en cada una."""
    apps, diag = [], []
    if IS_PC:
        return apps, ["IS_PC=True (modo PC)"]

    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        context = PythonActivity.mActivity
        pm = context.getPackageManager()
        my_pkg = str(context.getPackageName())
        try:
            diag.append("API " + str(autoclass("android.os.Build$VERSION").SDK_INT))
        except Exception:
            pass
    except Exception as e:
        return apps, [f"init: {e}"]

    seen = set()

    def add(pkg, label, activity=""):
        if not pkg or pkg == my_pkg or pkg in seen:
            return
        seen.add(pkg)
        apps.append(_make_app_entry(pkg, label, activity))

    # A: todas las actividades con categoria LAUNCHER
    try:
        intent = Intent(Intent.ACTION_MAIN)
        intent.addCategory(Intent.CATEGORY_LAUNCHER)
        lst = pm.queryIntentActivities(intent, 0)
        n = lst.size() if lst is not None else 0
        diag.append(f"A:{n}")
        errs = 0
        for i in range(n):
            try:
                ri = lst.get(i)
                ai = ri.activityInfo
                pkg = str(ai.packageName)
                act = str(ai.name) if ai.name else ""
                try:
                    label = str(ri.loadLabel(pm).toString())
                except Exception:
                    label = pkg
                add(pkg, label, act)
            except Exception as e:
                errs += 1
                if errs == 1:
                    diag.append(f"A item: {e}")
    except Exception as e:
        diag.append(f"A fallo: {e}")

    # B: todos los paquetes instalados que tengan intent de lanzamiento
    if not apps:
        try:
            infos = pm.getInstalledApplications(0)
            n = infos.size() if infos is not None else 0
            diag.append(f"B:{n}")
            errs = 0
            for i in range(n):
                try:
                    ai = infos.get(i)
                    pkg = str(ai.packageName)
                    if pm.getLaunchIntentForPackage(pkg) is None:
                        continue
                    add(pkg, str(pm.getApplicationLabel(ai).toString()))
                except Exception as e:
                    errs += 1
                    if errs == 1:
                        diag.append(f"B item: {e}")
        except Exception as e:
            diag.append(f"B fallo: {e}")

    # C: catalogo de apps conocidas
    if not apps:
        found = 0
        for pkg, name in KNOWN_APPS:
            try:
                if pm.getLaunchIntentForPackage(pkg) is not None:
                    add(pkg, name)
                    found += 1
            except Exception:
                pass
        diag.append(f"C:{found}")

    apps.sort(key=lambda x: x["name"].lower())
    return apps, diag


def get_installed_android_apps():
    apps, _ = scan_installed_apps()
    return apps


def resolve_package_entry(pkg):
    """Valida un paquete escrito a mano. Devuelve (entrada, error)."""
    pkg = _pkg_base(str(pkg).strip())
    if not pkg or "." not in pkg:
        return None, "Escribi el nombre del paquete (ej: com.limelight)"
    if IS_PC:
        return _make_app_entry(pkg, pkg), None
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        pm = PythonActivity.mActivity.getPackageManager()
        if pm.getLaunchIntentForPackage(pkg) is None:
            return None, f"'{pkg}' no esta instalada o no se puede abrir"
        try:
            label = str(pm.getApplicationLabel(pm.getApplicationInfo(pkg, 0)).toString())
        except Exception:
            label = pkg
        return _make_app_entry(pkg, label), None
    except Exception as e:
        return None, f"Error: {e}"


# ── Juegos de PSP (PPSSPP) y de Switch (Eden): se eligen por carpeta y se lanzan directo ──
ROM_SYSTEMS = {
    "psp": {
        "label": "PSP", "prefix": "psp.",
        "exts": (".iso", ".cso", ".zso", ".pbp", ".chd"),
        "skip": {"savedata", "ppsspp_state", "system", "textures", "cheats", "plugins", "cache", "dump", "shaders"},
        "emus": ("org.ppsspp.ppsspp", "org.ppsspp.ppssppgold"),
        "activity": "org.ppsspp.ppsspp.PpssppActivity",
        "libretro": "https://thumbnails.libretro.com/Sony%20-%20PlayStation%20Portable/Named_Boxarts/",
    },
    "nsw": {
        "label": "Switch", "prefix": "nsw.",
        "exts": (".nsp", ".xci"),
        "skip": {"cache", "shader", "shaders", "keys", "nand", "dlc", "update", "updates", "mods", "load", "saves"},
        "emus": ("dev.eden.eden_emulator", "dev.eden.eden_emulator.redfox", "dev.legacy.eden_emulator",
                 "com.miHoYo.Yuanshen"),
        "activity": "",   # se busca sola: *.activities.EmulationActivity
        "libretro": "",   # libretro no tiene caratulas de Switch: se usa nsw_icons.py (ver _nsw_cover_bytes)
    },
}
ROM_SYSTEMS["ghb"] = {
    "label": "GameHub", "prefix": "ghb.",
    # archivos chicos cuyo contenido es el ID del juego (igual que la exportacion de BannerHub para Beacon / ES-DE)
    "exts": (".txt", ".steam", ".iso"),
    "skip": set(),
    "emus": ("banner.hub", "banner.hub.lite", "gamehub.lite"),
    "activity": "com.xj.landscape.launcher.ui.gamedetail.GameDetailActivity",
    "verify": True,
    "libretro": "",
}
PPSSPP_PACKAGES = ROM_SYSTEMS["psp"]["emus"]
PPSSPP_ACTIVITY = ROM_SYSTEMS["psp"]["activity"]
_EMU_CACHE = {}


def _find_emulation_activity(pkg):
    """Clase 'EmulationActivity' de Eden (y sus forks) dentro del paquete, o ''."""
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        pm = PythonActivity.mActivity.getPackageManager()
        info = pm.getPackageInfo(pkg, 1)   # GET_ACTIVITIES
        for a in (info.activities or []):
            nm = str(a.name)
            if nm.endswith(".activities.EmulationActivity"):
                return nm
    except Exception:
        pass
    return ""


def _has_activity(pkg, cls):
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        pm = PythonActivity.mActivity.getPackageManager()
        info = pm.getPackageInfo(pkg, 1)   # GET_ACTIVITIES
        return any(str(a.name) == cls for a in (info.activities or []))
    except Exception:
        return False


def _emu_target(sysname):
    """(paquete, actividad) del emulador instalado para ese sistema, o (None, None)."""
    if sysname in _EMU_CACHE:
        return _EMU_CACHE[sysname]
    if IS_PC:
        return None, None
    cfg = ROM_SYSTEMS[sysname]
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        pm = PythonActivity.mActivity.getPackageManager()
        pkgs = list(cfg["emus"])
        if sysname == "ghb":
            ov = _get_app_config().get("ghub_package")
            if ov:
                pkgs.insert(0, ov)
        for pkg in pkgs:
            try:
                if pm.getLaunchIntentForPackage(pkg) is None:
                    continue
            except Exception:
                continue
            act = cfg["activity"] or _find_emulation_activity(pkg)
            if act and cfg.get("verify") and not _has_activity(pkg, act):
                act = ""
            if act:
                _EMU_CACHE[sysname] = (pkg, act)
                return pkg, act
    except Exception as e:
        print(f"emulador {sysname}: {e}")
    return None, None


def _ppsspp_package():
    return _emu_target("psp")[0]


def _emu_package_for_key(pkg_key):
    """'psp.xxxx' / 'nsw.xxxx' -> paquete del emulador (para mostrar su ícono)."""
    for name, cfg in ROM_SYSTEMS.items():
        if str(pkg_key).startswith(cfg["prefix"]):
            return _emu_target(name)[0]
    return None


def _rom_info(data):
    """(sistema, carpeta, documento, archivo) si es un juego de PSP/Switch; si no, None."""
    if not data:
        return None
    for name in ROM_SYSTEMS:
        if data.get(name + "_doc"):
            return name, data.get(name + "_tree"), data[name + "_doc"], data.get(name + "_file", "")
    return None


def _rom_label(data):
    info = _rom_info(data)
    return ROM_SYSTEMS[info[0]]["label"] if info else ""


def _rom_title(fname, parent=""):
    base = os.path.splitext(fname)[0]
    if base.lower() == "eboot" and parent:
        base = parent
    base = re.sub(r"\[[^\]]*\]", " ", base)   # [0100ABC...][v0] de los .nsp
    base = re.sub(r"_+", " ", base)
    return re.sub(r"\s+", " ", base).strip() or fname


def _make_rom_entry(sysname, tree_uri, doc_id, fname, parent=""):
    return {
        "name": _rom_title(fname, parent),
        "icon": "android_app",
        "color": [0.10, 0.12, 0.20, 1],
        # clave unica sin "/" (se usa para horas, favoritos, nombres, orden...)
        "pkg": ROM_SYSTEMS[sysname]["prefix"] + hashlib.md5(str(doc_id).encode("utf-8")).hexdigest()[:12],
        "pc": None,
        "imported": True,
        sysname + "_tree": tree_uri,
        sysname + "_doc": doc_id,
        sysname + "_file": fname,
    }


def pick_rom_folder(on_done):
    """Abre el selector de carpetas de Android. on_done(uri_o_None, error_o_None) en el hilo de Kivy.
    El permiso queda guardado, asi que la carpeta se puede reescanear despues sin volver a elegirla."""
    def finish(uri, err=None):
        Clock.schedule_once(lambda dt: on_done(uri, err), 0)

    if IS_PC:
        finish(None, "Los juegos de PSP y Switch solo se importan en Android")
        return
    try:
        from android import activity
        from jnius import autoclass
        Intent = autoclass("android.content.Intent")
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        REQ = 7422

        def on_result(request_code, result_code, data):
            if request_code != REQ:
                return
            try:
                activity.unbind(on_activity_result=on_result)
            except Exception:
                pass
            if result_code != -1 or data is None or data.getData() is None:
                finish(None)
                return
            uri = data.getData()
            try:
                PythonActivity.mActivity.getContentResolver().takePersistableUriPermission(
                    uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            except Exception as e:
                print(f"takePersistableUriPermission: {e}")
            finish(str(uri.toString()))

        activity.bind(on_activity_result=on_result)
        intent = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
        PythonActivity.mActivity.startActivityForResult(intent, REQ)
    except Exception as e:
        finish(None, f"No se pudo abrir el selector de carpetas: {e}")


pick_psp_folder = pick_rom_folder


def _nsw_is_base_game(fname):
    """Los .nsp de updates y DLC llevan su Title ID terminado distinto de 000: no son juegos."""
    m = re.search(r"\[([0-9A-Fa-f]{16})\]", fname)
    return (not m) or m.group(1).upper().endswith("000")


def _ghb_read_id(cr, DC, tree, doc_id, size):
    """Los archivos de GameHub son chicos y adentro tienen solo el ID numerico del juego."""
    try:
        if size > 64:
            return None
        uri = DC.buildDocumentUriUsingTree(tree, doc_id)
        pfd = cr.openFileDescriptor(uri, "r")
        f = os.fdopen(pfd.detachFd(), "rb")
        try:
            raw = f.read(65)
        finally:
            f.close()
        if len(raw) > 64:
            return None
        m = re.fullmatch(r"\s*(\d{1,12})\s*", raw.decode("utf-8-sig", "ignore"))
        return m.group(1) if m else None
    except Exception as e:
        print(f"ghub id: {e}")
        return None


def scan_rom_folder(sysname, tree_uri, max_depth=5, limit=3000):
    """Busca juegos del sistema dentro de la carpeta elegida (y sus subcarpetas). -> (entradas, error)."""
    entries = []
    if IS_PC:
        return entries, "modo PC"
    cfg = ROM_SYSTEMS[sysname]
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Uri = autoclass("android.net.Uri")
        DC = autoclass("android.provider.DocumentsContract")
        cr = PythonActivity.mActivity.getContentResolver()
        tree = Uri.parse(tree_uri)
        root_id = str(DC.getTreeDocumentId(tree))
    except Exception as e:
        return entries, f"init: {e}"

    cols = ["document_id", "_display_name", "mime_type", "_size"]
    DIR = "vnd.android.document/directory"
    stack = [(root_id, "", 0)]
    seen = set()
    err = ""
    while stack and len(entries) < limit:
        doc_id, dname, depth = stack.pop()
        cur = None
        try:
            kids = DC.buildChildDocumentsUriUsingTree(tree, doc_id)
            cur = cr.query(kids, cols, None, None, None)
            if cur is None:
                continue
            while cur.moveToNext():
                cid = str(cur.getString(0) or "")
                nm = str(cur.getString(1) or "")
                mt = str(cur.getString(2) or "")
                try:
                    fsize = int(cur.getLong(3) or 0)
                except Exception:
                    fsize = 0
                if not cid or not nm:
                    continue
                if mt == DIR:
                    if depth < max_depth and not nm.startswith(".") and nm.lower() not in cfg["skip"]:
                        stack.append((cid, nm, depth + 1))
                elif nm.lower().endswith(cfg["exts"]) and cid not in seen:
                    if sysname == "nsw" and not _nsw_is_base_game(nm):
                        continue
                    gid = None
                    if sysname == "ghb":
                        gid = _ghb_read_id(cr, DC, tree, cid, fsize)
                        if not gid:
                            continue
                    seen.add(cid)
                    ent = _make_rom_entry(sysname, tree_uri, cid, nm, dname)
                    if gid:
                        ent["ghb_id"] = gid
                        ent["ghb_kind"] = "steam" if nm.lower().endswith(".steam") else "local"
                    entries.append(ent)
        except Exception as e:
            err = str(e)
        finally:
            try:
                if cur is not None:
                    cur.close()
            except Exception:
                pass
    entries.sort(key=lambda x: x["name"].lower())
    return entries, err


def _psp_real_path(tree_uri, doc_id):
    """Ruta real del archivo (solo almacenamiento interno / SD). Se usa como plan B en PSP."""
    try:
        if not str(tree_uri).startswith("content://com.android.externalstorage.documents/"):
            return ""
        vol, _, rel = str(doc_id).partition(":")
        if not rel:
            return ""
        return ("/storage/emulated/0/" if vol == "primary" else f"/storage/{vol}/") + rel
    except Exception:
        return ""


def _launch_ghub(data, pkg, act, name):
    """GameHub Lite / BannerHub: <paquete>.LAUNCH_GAME + localGameId o steamAppId + autoStartGame."""
    gid = str(data.get("ghb_id") or "")
    if not gid:
        return False
    extra = "steamAppId" if data.get("ghb_kind") == "steam" else "localGameId"
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        ComponentName = autoclass("android.content.ComponentName")
        intent = Intent(pkg + ".LAUNCH_GAME")
        intent.setComponent(ComponentName(pkg, act))
        intent.putExtra(extra, gid)
        intent.putExtra("autoStartGame", True)
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        PythonActivity.mActivity.startActivity(intent)
        set_running_game(pkg, name)
        return True
    except Exception as e:
        print(f"GameHub fallo: {e}")
        return False


def launch_rom(data):
    """Abre el juego directo en su emulador (PPSSPP o Eden). Devuelve True si se mando el pedido."""
    info = _rom_info(data)
    if not info:
        return False
    sysname, tree, doc, _f = info
    pkg, act = _emu_target(sysname)
    if not pkg:
        print(f"No hay emulador instalado para {sysname}")
        return False
    name = data.get("name", "")
    if sysname == "ghb":
        return _launch_ghub(data, pkg, act, name)
    # Plan A: URI del documento con permiso de lectura temporal para el emulador
    actions = ["android.intent.action.VIEW"]
    if sysname == "nsw":
        actions = ["android.nfc.action.TECH_DISCOVERED", "android.intent.action.VIEW"]   # igual que ES-DE
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        DC = autoclass("android.provider.DocumentsContract")
        ComponentName = autoclass("android.content.ComponentName")
        doc_uri = DC.buildDocumentUriUsingTree(Uri.parse(tree), doc)
        for action in actions:
            try:
                intent = Intent(action)
                intent.setComponent(ComponentName(pkg, act))
                intent.setData(doc_uri)
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_GRANT_READ_URI_PERMISSION)
                PythonActivity.mActivity.startActivity(intent)
                set_running_game(pkg, name)
                return True
            except Exception as e:
                print(f"{sysname} accion {action} fallo: {e}")
    except Exception as e:
        print(f"{sysname} plan A fallo: {e}")
    # Plan B (solo PSP): ruta real del archivo con 'am start'
    if sysname == "psp":
        path = _psp_real_path(tree, doc)
        if path:
            try:
                subprocess.Popen(
                    ["am", "start", "-a", "android.intent.action.VIEW", "-n", f"{pkg}/{act}",
                     "-d", "file://" + urllib.parse.quote(path, safe="/")],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                set_running_game(pkg, name)
                return True
            except Exception as e:
                print(f"PSP plan B fallo: {e}")
    return False


# ── Carátulas de PSP: 1) ICON0.PNG del ISO/PBP, 2) si no hay, se bajan de internet ──
_PSP_COVER_TEX = {}
_PSP_COVER_NONE = set()
_PSP_COVER_BUSY = {"v": False}
_PSP_PREP = {"v": False}


def _psp_cover_dir():
    app = App.get_running_app()
    d = os.path.join(app.user_data_dir if app else ".", "psp_covers")
    os.makedirs(d, exist_ok=True)
    return d


def _psp_log(msg):
    print("PSP covers: " + str(msg))
    try:
        with open(os.path.join(_psp_cover_dir(), "log.txt"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + str(msg) + "\n")
    except Exception:
        pass


def _psp_prepare(dt=0):
    """Carga las carátulas guardadas como texturas (en el hilo de Kivy)."""
    _PSP_PREP["v"] = False
    new = 0
    try:
        d = _psp_cover_dir()
        for fn in os.listdir(d):
            if not fn.endswith(".img"):
                continue
            key = fn[:-4]
            if key in _PSP_COVER_TEX:
                continue
            try:
                with open(os.path.join(d, fn), "rb") as f:
                    data = f.read()
                ext = "png" if data[:4] == b"\x89PNG" else "jpg"
                from io import BytesIO
                tex = CoreImage(BytesIO(data), ext=ext).texture
                w, h = tex.size
                if w != h:
                    side = min(w, h)   # recorte centrado: la imagen llena todo el cuadrado del icono
                    sub = tex.get_region((w - side) // 2, (h - side) // 2, side, side)
                else:
                    sub = tex
                _PSP_COVER_TEX[key] = (sub, tex)
                _PSP_COVER_NONE.discard(key)
                new += 1
            except Exception as e:
                _psp_log(f"textura {fn}: {e}")
    except Exception as e:
        _psp_log(f"prepare: {e}")
    if new:
        try:
            app = App.get_running_app()
            if app and app.root:
                reload_home_screens(app.root)
        except Exception:
            pass


def _psp_schedule_prepare():
    if not _PSP_PREP["v"]:
        _PSP_PREP["v"] = True
        Clock.schedule_once(_psp_prepare, 0)


def _psp_cover_texture(pkg_name):
    key = str(pkg_name).split("/", 1)[0]
    hit = _PSP_COVER_TEX.get(key)
    if hit is not None:
        return hit[0]
    if key in _PSP_COVER_NONE:
        return None
    _PSP_COVER_NONE.add(key)
    try:
        if os.path.exists(os.path.join(_psp_cover_dir(), key + ".img")):
            _psp_schedule_prepare()   # se arma fuera del dibujo y despues se refresca el menu
    except Exception:
        pass
    return None


def _iso_read_icon(f):
    """ICON0.PNG de un ISO9660 de PSP (PSP_GAME/ICON0.PNG) o None."""
    f.seek(0x8000)
    pvd = f.read(2048)
    if len(pvd) < 190 or pvd[1:6] != b"CD001":
        return None
    root = pvd[156:190]
    lba = int.from_bytes(root[2:6], "little")
    size = int.from_bytes(root[10:14], "little")

    def find(lba, size, name):
        f.seek(lba * 2048)
        data = f.read(min(size, 1 << 20))
        pos = 0
        while pos + 34 < len(data):
            ln = data[pos]
            if ln == 0:
                pos = (pos // 2048 + 1) * 2048
                continue
            nl = data[pos + 32]
            nm = data[pos + 33:pos + 33 + nl].split(b";")[0].decode("ascii", "ignore").upper()
            if nm == name:
                return (int.from_bytes(data[pos + 2:pos + 6], "little"),
                        int.from_bytes(data[pos + 10:pos + 14], "little"))
            pos += ln
        return None

    d = find(lba, size, "PSP_GAME")
    if not d:
        return None
    i = find(d[0], d[1], "ICON0.PNG")
    if not i or i[1] <= 0 or i[1] > 2000000:
        return None
    f.seek(i[0] * 2048)
    return f.read(i[1])


def _pbp_read_icon(f):
    f.seek(0)
    h = f.read(40)
    if len(h) < 20 or h[:4] != b"\x00PBP":
        return None
    a = int.from_bytes(h[12:16], "little")
    b = int.from_bytes(h[16:20], "little")
    if not (0 < b - a < 2000000):
        return None
    f.seek(a)
    return f.read(b - a)


def _cover_key(name):
    t = re.sub(r"[\u2122\u00ae\u00a9]", "", str(name or ""))
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii").lower()
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", t)
    return re.sub(r"[^a-z0-9]+", "", t)


def _region_rank(fname):
    low = fname.lower()
    for i, tag in enumerate(("(usa", "(europe", "(world", "(japan")):
        if tag in low:
            return i
    return 9


def _libretro_names(cdir, url, tag):
    """Lista de archivos de caratulas en libretro para ese sistema (se guarda 7 dias)."""
    cache = os.path.join(cdir, f"libretro_index_{tag}.json")
    try:
        if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < 7 * 86400:
            with open(cache, "r", encoding="utf-8") as f:
                names = json.load(f)
            if names:
                return names
    except Exception:
        pass
    req = urllib.request.Request(url, headers={"User-Agent": "NXDeck"})
    with urllib.request.urlopen(req, timeout=25, context=_ssl_context()) as r:
        html = r.read(12 * 1024 * 1024).decode("utf-8", "ignore")
    names = [urllib.parse.unquote(n) for n in re.findall(r'href="([^"?/][^"]*\.png)"', html, flags=re.I)]
    if not names:
        raise RuntimeError("el indice de libretro vino vacio")
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(names, f)
    return names


def _libretro_match(title, idx):
    key = _cover_key(title)
    if not key:
        return None
    if key in idx:
        return idx[key]
    import difflib
    close = difflib.get_close_matches(key, list(idx.keys()), n=1, cutoff=0.86)
    return idx[close[0]] if close else None


def _psp_online(pending, cdir):
    """Baja carátulas de libretro, agrupando por sistema (PSP / Switch)."""
    made = 0
    for name, cfg in ROM_SYSTEMS.items():
        group = [e for e in pending if str(e.get("pkg", "")).startswith(cfg["prefix"])]
        if group and cfg.get("libretro"):
            made += _online_one(group, cdir, cfg["libretro"], name)
    return made


def _online_one(pending, cdir, url, tag):
    names = _libretro_names(cdir, url, tag)
    idx = {}
    for n in names:
        k = _cover_key(os.path.splitext(n)[0])
        if k and (k not in idx or _region_rank(n) < _region_rank(idx[k])):
            idx[k] = n
    made = 0
    for e in pending:
        base = os.path.join(cdir, e["pkg"])
        fname = _libretro_match(e.get("name"), idx)
        if not fname:
            open(base + ".miss2", "w").close()
            _psp_log(f"sin caratula online: {e.get('name')}")
            continue
        try:
            req = urllib.request.Request(url + urllib.parse.quote(fname), headers={"User-Agent": "NXDeck"})
            with urllib.request.urlopen(req, timeout=25, context=_ssl_context()) as r:
                data = r.read(4 * 1024 * 1024)
            if data[:4] == b"\x89PNG" or data[:2] == b"\xff\xd8":
                with open(base + ".img", "wb") as f:
                    f.write(data)
                made += 1
        except Exception as ex:
            _psp_log(f"descarga {fname}: {ex}")
    return made


# ── Carátulas de Switch: índice Title ID -> icono del CDN de Nintendo (archivo nsw_icons.py) ──
_NSW_DB = {"v": None}


def _nsw_db():
    """({TITLEID: (nombre, hash)}, {clave_de_nombre: TITLEID}). Vacío si falta nsw_icons.py."""
    if _NSW_DB["v"] is not None:
        return _NSW_DB["v"]
    by_id, by_name = {}, {}
    try:
        import base64, zlib, struct
        import nsw_icons
        raw = zlib.decompress(base64.b64decode(nsw_icons.DATA))
        pos = 0
        while pos + 42 <= len(raw):
            tid = raw[pos:pos + 8].hex().upper()
            hh = raw[pos + 8:pos + 40].hex()
            (n,) = struct.unpack("<H", raw[pos + 40:pos + 42])
            nm = raw[pos + 42:pos + 42 + n].decode("utf-8", "ignore")
            pos += 42 + n
            by_id[tid] = (nm, hh)
            by_name.setdefault(_cover_key(nm), tid)
    except Exception as e:
        _psp_log(f"nsw_icons.py: {e}")
    _NSW_DB["v"] = (by_id, by_name)
    return _NSW_DB["v"]


def _nsw_titleid_from_pfs0(f):
    """Title ID leyendo el encabezado de un .nsp (el nombre del .tik es el Rights ID)."""
    f.seek(0)
    head = f.read(16)
    if len(head) < 16 or head[:4] != b"PFS0":
        return None
    nfiles = int.from_bytes(head[4:8], "little")
    strsz = int.from_bytes(head[8:12], "little")
    if not (0 < nfiles <= 4096) or strsz > 0x40000:
        return None
    ent = f.read(nfiles * 0x18)
    tab = f.read(strsz)
    for i in range(nfiles):
        so = int.from_bytes(ent[i * 0x18 + 16:i * 0x18 + 20], "little")
        end = tab.find(b"\0", so)
        nm = tab[so:end if end >= 0 else len(tab)].decode("ascii", "ignore")
        m = re.fullmatch(r"([0-9a-fA-F]{32})\.tik", nm)
        if m:
            return m.group(1)[:16].upper()
    return None


def _nsw_cover_bytes(e, cr, Uri, DC):
    """Bytes de la carátula (jpg) de un juego de Switch, o None si no está en el índice.
    Lanza excepción si falla la red (así se reintenta la próxima vez)."""
    by_id, by_name = _nsw_db()
    if not by_id:
        return None
    fname = str(e.get("nsw_file", ""))
    tid = None
    m = re.search(r"\[([0-9A-Fa-f]{16})\]", fname)
    if m:
        tid = m.group(1).upper()
    if (not tid or tid not in by_id) and cr is not None and fname.lower().endswith(".nsp"):
        try:
            uri = DC.buildDocumentUriUsingTree(Uri.parse(e["nsw_tree"]), e["nsw_doc"])
            pfd = cr.openFileDescriptor(uri, "r")
            f = os.fdopen(pfd.detachFd(), "rb")
            try:
                t2 = _nsw_titleid_from_pfs0(f)
            finally:
                f.close()
            if t2:
                tid = t2
        except Exception as ex:
            _psp_log(f"nsp header {fname}: {ex}")
    rec = by_id.get(tid) if tid else None
    if rec is None:
        key = _cover_key(e.get("name"))
        t = by_name.get(key)
        if t is None and key:
            import difflib
            close = difflib.get_close_matches(key, list(by_name.keys()), n=1, cutoff=0.9)
            t = by_name[close[0]] if close else None
        rec = by_id.get(t) if t else None
    if rec is None:
        return None
    url = "https://img-eshop.cdn.nintendo.net/i/%s.jpg" % rec[1]
    req = urllib.request.Request(url, headers={"User-Agent": "NXDeck"})
    with urllib.request.urlopen(req, timeout=25, context=_ssl_context()) as r:
        data = r.read(4 * 1024 * 1024)
    if data[:2] == b"\xff\xd8" or data[:4] == b"\x89PNG":
        return data
    return None


def fetch_psp_covers_async(entries=None, on_done=None, force=False):
    """Busca las carátulas en segundo plano. entries=None -> los juegos PSP ya importados.
    force=True borra las marcas de 'no encontrada' y vuelve a probar.
    on_done(cantidad_nueva) se llama en el hilo de Kivy."""
    if IS_PC or _PSP_COVER_BUSY["v"]:
        return
    if entries is None:
        entries = [x for x in (_get_app_config().get("imported_apps") or []) if _rom_info(x)]
    entries = [e for e in entries if _rom_info(e) and _rom_info(e)[0] != "ghb"]
    if not entries:
        return
    cdir = _psp_cover_dir()
    if force:
        for fn in os.listdir(cdir):
            if fn.endswith(".miss2"):
                try:
                    os.remove(os.path.join(cdir, fn))
                except Exception:
                    pass
    todo = []
    for e in entries:
        base = os.path.join(cdir, e["pkg"])
        if not os.path.exists(base + ".img") and not os.path.exists(base + ".miss2"):
            todo.append(e)
    # las que ya estan guardadas pero sin textura cargada
    _psp_schedule_prepare()
    if not todo:
        return
    _PSP_COVER_BUSY["v"] = True

    def worker():
        made = 0
        try:
            cr = Uri = DC = None
            try:
                from jnius import autoclass
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Uri = autoclass("android.net.Uri")
                DC = autoclass("android.provider.DocumentsContract")
                cr = PythonActivity.mActivity.getContentResolver()
            except Exception as ex:
                _psp_log(f"jnius: {ex}")
            pending = []
            for e in todo:
                base = os.path.join(cdir, e["pkg"])
                data = None
                if cr is not None and e.get("psp_doc") and str(e.get("psp_file", "")).lower().endswith((".iso", ".pbp")):
                    try:
                        uri = DC.buildDocumentUriUsingTree(Uri.parse(e["psp_tree"]), e["psp_doc"])
                        pfd = cr.openFileDescriptor(uri, "r")
                        f = os.fdopen(pfd.detachFd(), "rb")
                        try:
                            data = _pbp_read_icon(f) if str(e["psp_file"]).lower().endswith(".pbp") else _iso_read_icon(f)
                        finally:
                            f.close()
                        if data and data[:4] != b"\x89PNG":
                            data = None
                    except Exception as ex:
                        _psp_log(f"local {e.get('name')}: {ex}")
                if data is None and e.get("nsw_doc"):
                    try:
                        data = _nsw_cover_bytes(e, cr, Uri, DC)
                        if not data:
                            open(base + ".miss2", "w").close()   # no esta en el indice
                            _psp_log(f"sin caratula de Switch: {e.get('name')}")
                            continue
                    except Exception as ex:
                        _psp_log(f"switch {e.get('name')}: {ex}")   # sin red: se reintenta despues
                        continue
                if data:
                    with open(base + ".img", "wb") as f:
                        f.write(data)
                    made += 1
                else:
                    pending.append(e)
            if pending:
                try:
                    made += _psp_online(pending, cdir)
                except Exception as ex:
                    _psp_log(f"online: {ex}")
        except Exception as ex:
            _psp_log(f"worker: {ex}")
        finally:
            _PSP_COVER_BUSY["v"] = False

            def done(dt):
                _PSP_COVER_NONE.clear()
                _psp_prepare(0)
                if on_done:
                    on_done(made)
            Clock.schedule_once(done, 0)

    threading.Thread(target=worker, daemon=True).start()


_OVERLAY_PENDING = {"v": False}
OVERLAY_SERVICE_CLASS = "org.nxdeck.nxdeck.ServiceOverlay"


def _overlay_start_service():
    from jnius import autoclass
    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    ServiceOverlay = autoclass(OVERLAY_SERVICE_CLASS)
    ServiceOverlay.start(PythonActivity.mActivity, "")


def request_and_start_overlay():
    """Pide el permiso de superposicion si falta; si ya esta, arranca el servicio."""
    if IS_PC:
        print("El menú flotante overlay solo funciona en Android.")
        return
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Settings = autoclass("android.provider.Settings")
        Uri = autoclass("android.net.Uri")
        Intent = autoclass("android.content.Intent")
        context = PythonActivity.mActivity

        # Android 13+: sin este permiso la notificacion del servicio no se muestra
        try:
            from android.permissions import request_permissions
            request_permissions(["android.permission.POST_NOTIFICATIONS"])
        except Exception:
            pass

        if not Settings.canDrawOverlays(context):
            _OVERLAY_PENDING["v"] = True  # al volver de Ajustes se arranca solo (on_resume)
            intent = Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                            Uri.parse("package:" + context.getPackageName()))
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
        else:
            _OVERLAY_PENDING["v"] = False
            _overlay_start_service()
    except Exception as e:
        print(f"Error al iniciar el overlay: {e}")


def resume_overlay_if_pending():
    if IS_PC or not _OVERLAY_PENDING["v"]:
        return
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Settings = autoclass("android.provider.Settings")
        if Settings.canDrawOverlays(PythonActivity.mActivity):
            _OVERLAY_PENDING["v"] = False
            _overlay_start_service()
    except Exception as e:
        print(f"Error al reanudar el overlay: {e}")


# ── Juego abierto desde el launcher (para el cartel "cerrar juego") ──────────
RUNNING_FILE = "running_game.txt"


def _running_path():
    from jnius import autoclass
    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    return str(PythonActivity.mActivity.getFilesDir().getAbsolutePath()) + "/" + RUNNING_FILE


def set_running_game(pkg, name):
    """Guarda el ultimo juego lanzado; el menu flotante (otro proceso) lo lee del mismo archivo."""
    if IS_PC:
        return
    try:
        with open(_running_path(), "w", encoding="utf-8") as f:
            f.write(str(pkg) + "\n" + str(name or pkg))
    except Exception as e:
        print(f"Error guardando juego en ejecucion: {e}")


def get_running_game():
    """-> (paquete, nombre) o None."""
    if IS_PC:
        return None
    try:
        with open(_running_path(), "r", encoding="utf-8") as f:
            lines = f.read().split("\n")
        if lines and lines[0].strip():
            return lines[0].strip(), (lines[1].strip() if len(lines) > 1 and lines[1].strip() else lines[0].strip())
    except Exception:
        pass
    return None


def clear_running_game():
    try:
        os.remove(_running_path())
    except Exception:
        pass


def close_running_game():
    """Cierra el ultimo juego abierto desde el launcher (queda en segundo plano). -> (ok, mensaje)."""
    info = get_running_game()
    if not info:
        return False, "No hay ningún juego abierto desde el launcher"
    pkg = info[0].split("/", 1)[0]
    sent = False
    err = ""
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Context = autoclass("android.content.Context")
        PM = autoclass("android.content.pm.PackageManager")
        act = PythonActivity.mActivity
        perm = "android.permission.KILL_BACKGROUND_PROCESSES"
        if act.checkSelfPermission(perm) == PM.PERMISSION_GRANTED:
            am = act.getSystemService(Context.ACTIVITY_SERVICE)
            am.killBackgroundProcesses(pkg)
            # algunos juegos tardan en pasar a segundo plano: segundo intento
            Clock.schedule_once(lambda dt: am.killBackgroundProcesses(pkg), 1.5)
            sent = True
        else:
            err = "Falta el permiso KILL_BACKGROUND_PROCESSES en el APK (buildozer.spec)"
    except Exception as e:
        err = f"Error: {e}"
        print(f"Error cerrando el juego: {e}")

    # con root (si el dispositivo lo tiene) se puede forzar el cierre
    def _root_kill():
        try:
            subprocess.run(["su", "-c", f"am force-stop {pkg}"], timeout=4,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    threading.Thread(target=_root_kill, daemon=True).start()

    if sent:
        clear_running_game()
        return True, "Juego cerrado"
    return False, err or "No se pudo cerrar el juego"


# ── Mandos: detección automática, tipo y mapeo de botones ───────────────────
# Ids que entienden las pantallas del launcher (los mismos que ya usaban):
JOY_CANON = {"a": 0, "b": 1, "x": 2, "y": 3, "lb": 4, "rb": 5, "lt": 6, "rt": 7, "select": 8, "start": 9,
             "l3": 10, "up": 11, "down": 12, "left": 13, "right": 14, "r3": 15}
# Sin perfil guardado se usa el mapa de siempre (id crudo -> botón lógico)
JOY_DEFAULT_RAW = {0: "a", 1: "b", 2: "x", 3: "y", 4: "lb", 5: "rb", 6: "lt", 7: "rt", 8: "select", 9: "start",
                   10: "l3", 11: "up", 12: "down", 13: "left", 14: "right"}
CTRL_TYPES = ("xbox", "playstation", "nintendo", "generic")
CTRL_NAMES = {"xbox": "Xbox", "playstation": "PlayStation", "nintendo": "Nintendo", "generic": "Genérico"}
CTRL_LABELS = {
    "xbox": dict(a="A", b="B", x="X", y="Y", lb="LB", rb="RB", lt="LT", rt="RT", select="View", start="Menu", l3="LS", r3="RS"),
    "playstation": dict(a="Cruz", b="Círc.", x="Cuad.", y="Triáng.", lb="L1", rb="R1", lt="L2", rt="R2",
                        select="Share", start="Opt.", l3="L3", r3="R3"),
    "nintendo": dict(a="A", b="B", x="X", y="Y", lb="L", rb="R", lt="ZL", rt="ZR", select="-", start="+", l3="LS", r3="RS"),
    "generic": dict(a="A", b="B", x="X", y="Y", lb="LB", rb="RB", lt="LT", rt="RT", select="Sel", start="Start", l3="L3", r3="R3"),
}
# Posición de los 4 botones frontales (x, y en unidades): 'a' siempre es confirmar
CTRL_FACE_POS = {
    "nintendo": {"a": (1, 0), "b": (0, -1), "x": (0, 1), "y": (-1, 0)},
    "default": {"a": (0, -1), "b": (1, 0), "x": (-1, 0), "y": (0, 1)},
}
CTRL_FACE_COL = {
    "xbox": {"a": (0.20, 0.72, 0.30, 1), "b": (0.90, 0.20, 0.20, 1), "x": (0.15, 0.50, 0.95, 1), "y": (0.95, 0.75, 0.12, 1)},
    "playstation": {"a": (0.25, 0.50, 0.95, 1), "b": (0.90, 0.25, 0.30, 1), "x": (0.90, 0.45, 0.75, 1), "y": (0.20, 0.75, 0.55, 1)},
    "nintendo": {k: (0.85, 0.86, 0.90, 1) for k in "abxy"},
}
CTRL_FACE_COL["generic"] = CTRL_FACE_COL["xbox"]

_JOY = {"name": "", "key": "default", "auto_type": "generic", "type": "generic", "map": None, "devices": []}


def _ctrl_key(name):
    return re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-") or "default"


def controller_type_from(name, vendor=0):
    n = (name or "").lower().strip()
    if vendor == 0x045E or any(k in n for k in ("xbox", "x-box", "xinput", "microsoft")):
        return "xbox"
    if vendor == 0x054C or n == "wireless controller" or any(k in n for k in ("dualshock", "dualsense", "playstation", "ps4", "ps5")):
        return "playstation"
    if vendor == 0x057E or any(k in n for k in ("pro controller", "joy-con", "nintendo")):
        return "nintendo"
    return "generic"


def detect_controllers():
    """Mandos conectados -> [{'name', 'vendor', 'product'}]. Android: InputDevice; Linux: /proc."""
    out = []
    if not IS_PC:
        try:
            from jnius import autoclass
            InputDevice = autoclass("android.view.InputDevice")
            ids = InputDevice.getDeviceIds()
            for k in range(len(ids)):
                d = InputDevice.getDevice(ids[k])
                if d is None:
                    continue
                src = d.getSources()
                if (src & 0x401) == 0x401 or (src & 0x1000010) == 0x1000010:   # gamepad / joystick
                    try:
                        if d.isVirtual():
                            continue
                    except Exception:
                        pass
                    out.append({"name": str(d.getName()), "vendor": int(d.getVendorId()), "product": int(d.getProductId())})
        except Exception as e:
            print(f"Error detectando mandos: {e}")
    elif platform.system() == "Linux":
        try:
            with open("/proc/bus/input/devices", encoding="utf-8", errors="ignore") as f:
                for blk in f.read().split("\n\n"):
                    if re.search(r"Handlers=.*\bjs\d", blk):
                        nm = re.search(r'N: Name="([^"]*)"', blk)
                        vd = re.search(r"Vendor=([0-9a-fA-F]+)", blk)
                        pr = re.search(r"Product=([0-9a-fA-F]+)", blk)
                        out.append({"name": nm.group(1) if nm else "Mando",
                                    "vendor": int(vd.group(1), 16) if vd else 0,
                                    "product": int(pr.group(1), 16) if pr else 0})
        except Exception:
            pass
    return out


def refresh_controller():
    """Detecta el mando en uso, elige su tipo y carga su perfil de botones (si hay)."""
    cfg = _get_app_config()
    try:
        devs = detect_controllers()
    except Exception:
        devs = []
    _JOY["devices"] = devs
    profiles = cfg.get("controller_profiles") or {}
    dev = next((d for d in devs if _ctrl_key(d["name"]) in profiles), None) or (devs[0] if devs else None)
    if dev:
        key, name = _ctrl_key(dev["name"]), dev["name"]
        auto = controller_type_from(dev["name"], dev.get("vendor", 0))
    else:
        key, name, auto = "default", "", "generic"
    over = (cfg.get("controller_types") or {}).get(key)
    _JOY.update(name=name, key=key, auto_type=auto, type=over if over in CTRL_TYPES else auto)
    prof = profiles.get(key)
    mp = None
    if prof and prof.get("map"):
        mp = {str(r): lg for r, lg in prof["map"].items() if lg in JOY_CANON}
    _JOY["map"] = mp
    return dev


def poll_controller():
    """Cada tanto mira si se conectó/desconectó un mando y vuelve a configurar solo."""
    before = (tuple(d["name"] for d in _JOY.get("devices", [])), _JOY["key"])
    try:
        names = tuple(d["name"] for d in detect_controllers())
    except Exception:
        return
    if names != before[0]:
        refresh_controller()


def joy_logical(raw):
    """Id crudo del mando -> nombre lógico ('a', 'start', ...) o None si no está asignado."""
    mp = _JOY.get("map")
    if mp is not None:
        return mp.get(str(raw))
    return JOY_DEFAULT_RAW.get(raw)


def joy_canon(raw):
    """Id crudo -> id que entienden las pantallas. Sin perfil no cambia nada; con perfil, lo no asignado se ignora."""
    mp = _JOY.get("map")
    if mp is None:
        return raw
    lg = mp.get(str(raw))
    return JOY_CANON[lg] if lg else -1


def _save_ctrl_cfg():
    app = App.get_running_app()
    if app:
        app.save_config()
    refresh_controller()


def save_controller_profile(mapping):
    app = App.get_running_app()
    if not app:
        return
    profs = dict(app.config_data.get("controller_profiles") or {})
    profs[_JOY["key"]] = {"name": _JOY["name"], "map": {str(k): v for k, v in mapping.items()}}
    app.config_data["controller_profiles"] = profs
    _save_ctrl_cfg()


def reset_controller_profile():
    app = App.get_running_app()
    if not app:
        return
    profs = dict(app.config_data.get("controller_profiles") or {})
    profs.pop(_JOY["key"], None)
    app.config_data["controller_profiles"] = profs
    _save_ctrl_cfg()


def set_controller_type(t):
    """t en CTRL_TYPES, o 'auto' para volver a la detección automática."""
    app = App.get_running_app()
    if not app:
        return
    types = dict(app.config_data.get("controller_types") or {})
    if t in CTRL_TYPES:
        types[_JOY["key"]] = t
    else:
        types.pop(_JOY["key"], None)
    app.config_data["controller_types"] = types
    _save_ctrl_cfg()


def pick_xmb_background(on_done, prefix="xmb_bg", max_dim=2200):
    """Elige una imagen y la guarda (reducida) en la carpeta de datos de la app.
    on_done(ruta_o_None, error_o_None) se llama en el hilo de Kivy."""
    app = App.get_running_app()
    if not app:
        return
    os.makedirs(app.user_data_dir, exist_ok=True)
    dest = os.path.join(app.user_data_dir, "%s_%d.jpg" % (prefix, int(time.time())))

    def finish(path, err=None):
        Clock.schedule_once(lambda dt: on_done(path, err), 0)

    if not IS_PC:
        try:
            from android import activity
            from jnius import autoclass
            Intent = autoclass("android.content.Intent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            REQ = 7421

            def worker(uri):
                try:
                    BitmapFactory = autoclass("android.graphics.BitmapFactory")
                    Options = autoclass("android.graphics.BitmapFactory$Options")
                    CompressFormat = autoclass("android.graphics.Bitmap$CompressFormat")
                    FileOutputStream = autoclass("java.io.FileOutputStream")
                    cr = PythonActivity.mActivity.getContentResolver()
                    opts = Options()
                    opts.inJustDecodeBounds = True
                    s = cr.openInputStream(uri)
                    BitmapFactory.decodeStream(s, None, opts)
                    s.close()
                    w, h = int(opts.outWidth), int(opts.outHeight)
                    sample = 1
                    while max(w, h) / float(sample) > max_dim:
                        sample *= 2
                    o2 = Options()
                    o2.inSampleSize = sample
                    s = cr.openInputStream(uri)
                    bmp = BitmapFactory.decodeStream(s, None, o2)
                    s.close()
                    if bmp is None:
                        finish(None, "No se pudo leer la imagen")
                        return
                    fos = FileOutputStream(dest)
                    bmp.compress(CompressFormat.JPEG, 90, fos)
                    fos.close()
                    finish(dest)
                except Exception as e:
                    finish(None, f"Error con la imagen: {e}")

            def on_result(request_code, result_code, data):
                if request_code != REQ:
                    return
                try:
                    activity.unbind(on_activity_result=on_result)
                except Exception:
                    pass
                if result_code != -1 or data is None or data.getData() is None:
                    finish(None)
                    return
                threading.Thread(target=worker, args=(data.getData(),), daemon=True).start()

            activity.bind(on_activity_result=on_result)
            intent = Intent(Intent.ACTION_GET_CONTENT)
            intent.setType("image/*")
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            PythonActivity.mActivity.startActivityForResult(intent, REQ)
        except Exception as e:
            finish(None, f"No se pudo abrir el selector: {e}")
        return

    # PC: dialogo de archivos de Tk
    def pc_worker():
        import sys
        path = ""
        try:
            if getattr(sys, "frozen", False):
                import tkinter as tk
                from tkinter import filedialog
                r = tk.Tk()
                r.withdraw()
                path = filedialog.askopenfilename(filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp")])
                r.destroy()
            else:
                code = ("import tkinter as tk\nfrom tkinter import filedialog\nr=tk.Tk();r.withdraw()\n"
                        "print(filedialog.askopenfilename(filetypes=[('Imagenes','*.png *.jpg *.jpeg *.webp *.bmp')]))")
                out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=600)
                path = (out.stdout or "").strip().splitlines()[-1] if (out.stdout or "").strip() else ""
        except Exception as e:
            finish(None, f"No se pudo abrir el selector de archivos: {e}")
            return
        if not path:
            finish(None)
            return
        try:
            shutil.copyfile(path, dest)
            finish(dest)
        except Exception as e:
            finish(None, f"No se pudo copiar la imagen: {e}")

    threading.Thread(target=pc_worker, daemon=True).start()


def stop_overlay():
    if IS_PC:
        return
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        ServiceOverlay = autoclass(OVERLAY_SERVICE_CLASS)
        ServiceOverlay.stop(PythonActivity.mActivity)
    except Exception as e:
        print(f"Error al detener el overlay: {e}")


def read_overlay_log():
    if IS_PC:
        return "Solo disponible en Android."
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        path = str(PythonActivity.mActivity.getFilesDir().getAbsolutePath()) + "/overlay_log.txt"
        if not os.path.exists(path):
            return "Sin registro todavía: el servicio nunca arrancó (revisá permisos / que el APK incluya el servicio)."
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read().strip()
        return txt[-1500:] or "El registro está vacío."
    except Exception as e:
        return f"No se pudo leer el registro: {e}"


def request_write_settings():
    """Permiso para que el menu flotante pueda cambiar el brillo."""
    if IS_PC:
        return
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Settings = autoclass("android.provider.Settings")
        Uri = autoclass("android.net.Uri")
        Intent = autoclass("android.content.Intent")
        context = PythonActivity.mActivity
        intent = Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS,
                        Uri.parse("package:" + context.getPackageName()))
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(intent)
    except Exception as e:
        print(f"Error al pedir permiso de brillo: {e}")


def _ssl_context():
    """Contexto SSL con CA de certifi (en Android no hay CA del sistema para Python)."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _version_tuple(v):
    import re
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(n) for n in nums) or (0,)


def check_github_update(current_version, repo_owner, repo_name, callback):
    """callback(has_update, latest_tag_o_error, apk_url). has_update=None => hubo error."""
    def worker():
        try:
            url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/releases/latest"
            req = urllib.request.Request(url, headers={
                "User-Agent": "NXDeck-App",
                "Accept": "application/vnd.github+json",
            })
            with urllib.request.urlopen(req, timeout=10, context=_ssl_context()) as response:
                data = json.loads(response.read().decode())

            raw_tag = str(data.get("tag_name", "")).strip()
            latest_tag = raw_tag.lstrip("vV").strip()

            apk_url = ""
            for asset in data.get("assets", []):
                if str(asset.get("name", "")).lower().endswith(".apk"):
                    apk_url = asset.get("browser_download_url") or ""
                    break

            has_update = bool(latest_tag) and _version_tuple(latest_tag) > _version_tuple(current_version)
            Clock.schedule_once(lambda dt: callback(has_update, latest_tag, apk_url), 0)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                msg = f"No se encontró {repo_owner}/{repo_name} o no tiene releases publicadas."
            else:
                msg = f"GitHub respondió HTTP {e.code}."
            print(f"Error al comprobar actualizaciones: {e}")
            Clock.schedule_once(lambda dt: callback(None, msg, ""), 0)
        except Exception as e:
            print(f"Error al comprobar actualizaciones: {e}")
            msg = f"Sin conexión o error SSL: {e}"
            Clock.schedule_once(lambda dt: callback(None, msg, ""), 0)

    threading.Thread(target=worker, daemon=True).start()


def download_and_install_update(apk_url, on_progress_callback):
    def worker():
        try:
            app = App.get_running_app()
            save_path = os.path.join(app.user_data_dir, "update.apk")

            req = urllib.request.Request(apk_url, headers={"User-Agent": "NXDeck-App"})
            with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp, open(save_path, "wb") as out:
                total = int(resp.headers.get("Content-Length") or 0)
                done = 0
                last_pct = -1
                while True:
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    if total > 0:
                        pct = min(100, int(done * 100 / total))
                        if pct != last_pct:
                            last_pct = pct
                            Clock.schedule_once(lambda dt, p=pct: on_progress_callback(f"Descargando... {p}%"), 0)

            Clock.schedule_once(lambda dt: on_progress_callback("Descarga completa. Abriendo instalador..."), 0)

            def report(msg):
                Clock.schedule_once(lambda dt: on_progress_callback(msg), 0)

            ok = False
            try:
                ok = install_apk_session(save_path, report)
            except Exception as e:
                print(f"Instalación por sesión falló: {e}")
                report(f"Instalador: {str(e)[:100]}")
            if not ok:
                ok = _trigger_android_installer(save_path)
            if not ok:
                _open_url_android(apk_url)
                report("Abriendo la descarga en el navegador...")
        except Exception as e:
            print(f"Error en la actualización: {e}")
            Clock.schedule_once(lambda dt: on_progress_callback("Error al descargar la actualización."), 0)

    threading.Thread(target=worker, daemon=True).start()


def _open_url_android(url):
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        PythonActivity.mActivity.startActivity(intent)
    except Exception as e:
        print(f"No se pudo abrir el navegador: {e}")


_INSTALL_ACTION = "org.nxdeck.INSTALL_RESULT"
_install_receiver = {"br": None, "cb": None}


def install_apk_session(apk_path, report):
    """Instala el APK con PackageInstaller (no necesita FileProvider).
    report(msg) informa el resultado real (incluye el motivo si Android lo rechaza).
    Devuelve True si la sesion quedo enviada o si se pidio un permiso al usuario."""
    if IS_PC:
        return True
    from jnius import autoclass, cast
    from android.broadcast import BroadcastReceiver

    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    Intent = autoclass("android.content.Intent")
    PendingIntent = autoclass("android.app.PendingIntent")
    SessionParams = autoclass("android.content.pm.PackageInstaller$SessionParams")
    BuildVersion = autoclass("android.os.Build$VERSION")

    ctx = PythonActivity.mActivity
    pm = ctx.getPackageManager()

    # Android 8+: el usuario tiene que permitir "instalar apps desconocidas" para NXDeck
    if BuildVersion.SDK_INT >= 26 and not pm.canRequestPackageInstalls():
        Settings = autoclass("android.provider.Settings")
        Uri = autoclass("android.net.Uri")
        i = Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + ctx.getPackageName()))
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        ctx.startActivity(i)
        report("Permití 'instalar apps desconocidas' para NXDeck y volvé a buscar actualizaciones.")
        return True

    _install_receiver["cb"] = report  # el receptor siempre usa el ultimo report

    def on_result(context, intent):
        try:
            status = intent.getIntExtra("android.content.pm.extra.STATUS", -999)
            msg = str(intent.getStringExtra("android.content.pm.extra.STATUS_MESSAGE") or "")
            cb = _install_receiver["cb"] or (lambda m: None)
            if status == -1:  # STATUS_PENDING_USER_ACTION: Android pide confirmar
                confirm = cast("android.content.Intent", intent.getParcelableExtra("android.intent.extra.INTENT"))
                confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                ctx.startActivity(confirm)
            elif status == 0:
                cb("Actualización instalada.")
            else:
                cb(f"No se pudo instalar (código {status}): {msg[:140]}")
        except Exception as e:
            print(f"Error en el resultado de instalación: {e}")

    if _install_receiver["br"] is None:
        br = BroadcastReceiver(on_result, actions=[_INSTALL_ACTION])
        br.start()
        _install_receiver["br"] = br

    installer = pm.getPackageInstaller()
    params = SessionParams(SessionParams.MODE_FULL_INSTALL)
    sid = installer.createSession(params)
    session = installer.openSession(sid)
    try:
        size = os.path.getsize(apk_path)
        out = session.openWrite("nxdeck_update", 0, size)
        with open(apk_path, "rb") as f:
            while True:
                chunk = f.read(64 * 1024)
                if not chunk:
                    break
                try:
                    out.write(chunk, 0, len(chunk))
                except Exception:
                    signed = [b - 256 if b > 127 else b for b in chunk]  # por si esta version de pyjnius no acepta bytes
                    out.write(signed, 0, len(signed))
        session.fsync(out)
        out.close()

        try:
            flags = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_MUTABLE
        except Exception:
            flags = PendingIntent.FLAG_UPDATE_CURRENT
            if BuildVersion.SDK_INT >= 31:
                flags |= 0x02000000
        result_intent = Intent(_INSTALL_ACTION)
        result_intent.setPackage(ctx.getPackageName())
        pending = PendingIntent.getBroadcast(ctx, sid, result_intent, flags)
        session.commit(pending.getIntentSender())
    except Exception:
        try:
            session.abandon()
        except Exception:
            pass
        raise
    finally:
        try:
            session.close()
        except Exception:
            pass
    return True


def _trigger_android_installer(apk_path):
    if IS_PC:
        print("La instalación automática de APKs solo funciona en Android.")
        return True
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        File = autoclass("java.io.File")
        BuildVersion = autoclass("android.os.Build$VERSION")
        FileProvider = autoclass("androidx.core.content.FileProvider")

        context = PythonActivity.mActivity
        file_obj = File(apk_path)

        intent = Intent(Intent.ACTION_VIEW)
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

        if BuildVersion.SDK_INT >= 24:
            authority = context.getPackageName() + ".fileprovider"
            uri = FileProvider.getUriForFile(context, authority, file_obj)
            intent.setDataAndType(uri, "application/vnd.android.package-archive")
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        else:
            uri = Uri.fromFile(file_obj)
            intent.setDataAndType(uri, "application/vnd.android.package-archive")

        context.startActivity(intent)
        return True
    except Exception as e:
        print(f"No se pudo abrir el instalador de Android: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# LANZADOR DE APLICACIONES PC / ANDROID
# ─────────────────────────────────────────────────────────────────────────────

PC_APPS = {
    "retroarch": {
        "paths": [
            r"C:\Program Files\RetroArch\retroarch.exe",
            r"C:\Program Files (x86)\RetroArch\retroarch.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\RetroArch\retroarch.exe"),
        ],
        "which": ["retroarch", "retroarch.exe"],
        "url": "https://www.retroarch.com/",
    },
    "dolphin": {
        "paths": [
            r"C:\Program Files\Dolphin Emulator\Dolphin.exe",
            r"C:\Program Files (x86)\Dolphin Emulator\Dolphin.exe",
        ],
        "which": ["dolphin-emu", "dolphin", "Dolphin.exe"],
        "url": "https://dolphin-emu.org/",
    },
    "ppsspp": {
        "paths": [
            r"C:\Program Files\PPSSPP\PPSSPPWindows64.exe",
            r"C:\Program Files\PPSSPP\PPSSPPWindows.exe",
            r"C:\Program Files (x86)\PPSSPP\PPSSPPWindows.exe",
        ],
        "which": ["ppsspp", "PPSSPPWindows64.exe", "PPSSPPWindows.exe"],
        "url": "https://www.ppsspp.org/",
    },
    "mupen": {
        "paths": [],
        "which": ["mupen64plus-ui-console", "mupen64plus"],
        "url": "https://mupen64plus.org/",
    },
    "mgba": {
        "paths": [
            r"C:\Program Files\mGBA\mGBA.exe",
            r"C:\Program Files (x86)\mGBA\mGBA.exe",
        ],
        "which": ["mgba", "mGBA.exe"],
        "url": "https://mgba.io/",
    },
    "steamlink": {
        "paths": [],
        "which": ["steam", "steam.exe"],
        "url": "https://store.steampowered.com/remoteplay",
    },
    "moonlight": {
        "paths": [
            r"C:\Program Files\Moonlight Game Streaming\Moonlight.exe",
            r"C:\Program Files (x86)\Moonlight Game Streaming\Moonlight.exe",
        ],
        "which": ["moonlight", "moonlight.exe", "moonlight-qt"],
        "url": "https://moonlight-stream.org/",
    },
}


def _launch_pc_app(app_key):
    spec = PC_APPS.get(app_key) or {}
    for p in spec.get("paths", []):
        if p and os.path.isabs(p) and os.path.exists(p):
            try:
                subprocess.Popen([p])
                return True
            except Exception:
                pass
    for n in spec.get("which", []):
        exe = shutil.which(n) if n else None
        if exe:
            try:
                subprocess.Popen([exe])
                return True
            except Exception:
                pass
    url = spec.get("url")
    if url:
        try:
            webbrowser.open(url)
            return True
        except Exception:
            pass
    play_sound("Error.wav")
    return False


# ─────────────────────────────────────────────────────────────────────────────
# RECIENTES Y TIEMPO DE JUEGO
# ─────────────────────────────────────────────────────────────────────────────
RECENT_MAX = 40
_PT_BACKFILL_MS = 7 * 24 * 3600 * 1000


def _stat_key(data):
    pkg = data.get("pkg") or ""
    if pkg:
        return pkg.split("/", 1)[0]
    return str(data.get("pc") or data.get("orig_name") or data.get("name") or "")


MAX_PINNED = 5


def pinned_first(games):
    """Los favoritos fijos van primero, en el orden en que se fijaron."""
    pins = _get_app_config().get("pinned_apps") or []
    rank = {k: i for i, k in enumerate(pins)}
    return sorted(games, key=lambda g: rank.get(_stat_key(g), len(pins)))


def is_pinned(data):
    return _stat_key(data) in (_get_app_config().get("pinned_apps") or [])


def toggle_pinned(data):
    """Fija o quita un favorito. Devuelve False si ya hay 5 fijos."""
    app = App.get_running_app()
    pins = list(app.config_data.get("pinned_apps") or [])
    key = _stat_key(data)
    if key in pins:
        pins.remove(key)
    elif len(pins) >= MAX_PINNED:
        return False
    else:
        pins.append(key)
    app.config_data["pinned_apps"] = pins
    app.save_config()
    reload_home_screens(app.root, select_first=True)
    return True


def open_accessibility_settings():
    if IS_PC:
        return
    try:
        from jnius import autoclass
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        Intent = autoclass("android.content.Intent")
        Settings = autoclass("android.provider.Settings")
        activity.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
    except Exception:
        pass


def format_playtime(ms):
    mins = int(ms // 60000)
    if mins < 1:
        return "menos de 1 min"
    h, m = divmod(mins, 60)
    if h == 0:
        return f"{m} min"
    if m == 0:
        return f"{h} h"
    return f"{h} h {m} min"


# ─────────────────────────────────────────────────────────────────────────────
# NOMBRES PERSONALIZADOS DE JUEGOS
# ─────────────────────────────────────────────────────────────────────────────

def original_name(data):
    data = data or {}
    return data.get("orig_name") or data.get("name") or ""


def apply_custom_name(data):
    """Devuelve el item con el nombre que eligió el usuario (es una copia: el original no se toca)."""
    if not data or data.get("action"):
        return data
    custom = (_get_app_config().get("custom_names") or {}).get(_stat_key(data))
    if not custom:
        return data
    d = dict(data)
    d["orig_name"] = original_name(data)
    d["name"] = custom
    return d


def set_custom_name(data, new_name):
    """Guarda (o borra, si queda vacío o igual al original) el nombre personalizado de un juego."""
    app = App.get_running_app()
    if not app or not data or data.get("action"):
        return
    key = _stat_key(data)
    new_name = " ".join((new_name or "").split())[:40]
    names = dict(app.config_data.get("custom_names") or {})
    if not new_name or new_name == original_name(data):
        names.pop(key, None)
    else:
        names[key] = new_name
    app.config_data["custom_names"] = names
    app.save_config()
    refresh_after_rename()


def refresh_after_rename():
    try:
        app = App.get_running_app()
        if app and app.root:
            reload_home_screens(app.root)
    except Exception:
        pass
    refresh_profiles_screen()


def refresh_profiles_screen():
    try:
        app = App.get_running_app()
        if app and app.root and app.root.has_screen("profiles"):
            app.root.get_screen("profiles").refresh()
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────────────────────
# PERFILES Y LOGROS
# ─────────────────────────────────────────────────────────────────────────────

MAX_PROFILES = 6
PROFILE_NAME_MAX = 20
PROFILE_BIO_MAX = 90

# (horas necesarias, nivel)
GAME_HOUR_TIERS = [(1, "Bronce"), (5, "Bronce"), (10, "Plata"), (25, "Plata"), (50, "Oro"), (100, "Platino")]
TOTAL_HOUR_TIERS = [(5, "Bronce"), (25, "Plata"), (100, "Oro"), (250, "Platino")]
EXPLORER_TIERS = [(3, "Bronce"), (5, "Plata"), (10, "Oro")]   # juegos distintos probados
TIER_COLORS = {
    "Bronce":  (0.80, 0.50, 0.22, 1),
    "Plata":   (0.74, 0.78, 0.84, 1),
    "Oro":     (0.98, 0.78, 0.15, 1),
    "Platino": (0.55, 0.80, 1.00, 1),
}
TIER_RANK = {"Bronce": 1, "Plata": 2, "Oro": 3, "Platino": 4}


def get_profiles():
    profs = _get_app_config().get("profiles")
    return profs if isinstance(profs, list) else []


def get_active_profile():
    profs = get_profiles()
    pid = _get_app_config().get("active_profile")
    for p in profs:
        if p.get("id") == pid:
            return p
    return profs[0] if profs else None


def _new_profile_id():
    used = {p.get("id") for p in get_profiles()}
    n = int(time.time() * 1000)
    while "p%d" % n in used:
        n += 1
    return "p%d" % n


def ensure_default_profile():
    """Garantiza que haya al menos un perfil y uno activo. El primero hereda las horas ya medidas."""
    app = App.get_running_app()
    if not app:
        return
    cfg = app.config_data
    raw = cfg.get("profiles")
    profs = [p for p in (raw if isinstance(raw, list) else []) if isinstance(p, dict) and p.get("id")]
    changed = profs != raw
    if not profs:
        profs = [{
            "id": "p%d" % int(time.time() * 1000),
            "name": "Jugador",
            "bio": "",
            "photo": "",
            "created": int(time.time()),
            "playtime_ms": dict(cfg.get("playtime_ms") or {}),
        }]
        changed = True
    cfg["profiles"] = profs
    if cfg.get("active_profile") not in [p["id"] for p in profs]:
        cfg["active_profile"] = profs[0]["id"]
        changed = True
    if changed:
        app.save_config()


def _remove_profile_photo(path):
    """Borra una foto de perfil, pero solo si es un archivo que creó la propia app."""
    try:
        app = App.get_running_app()
        if (path and app
                and os.path.dirname(os.path.abspath(path)) == os.path.abspath(app.user_data_dir)
                and os.path.basename(path).startswith("profile_")):
            os.remove(path)
    except Exception:
        pass


def set_active_profile(pid):
    app = App.get_running_app()
    if app and any(p.get("id") == pid for p in get_profiles()):
        app.config_data["active_profile"] = pid
        app.save_config()


def update_profile(pid, name, bio, photo):
    app = App.get_running_app()
    if not app:
        return
    for p in get_profiles():
        if p.get("id") == pid:
            if p.get("photo") and p.get("photo") != photo:
                _remove_profile_photo(p.get("photo"))
            p["name"] = name
            p["bio"] = bio
            p["photo"] = photo or ""
            break
    app.save_config()


def create_profile(name, bio="", photo=""):
    app = App.get_running_app()
    if not app or len(get_profiles()) >= MAX_PROFILES:
        return None
    p = {"id": _new_profile_id(), "name": name, "bio": bio, "photo": photo or "",
         "created": int(time.time()), "playtime_ms": {}}
    profs = list(get_profiles())
    profs.append(p)
    app.config_data["profiles"] = profs
    app.config_data["active_profile"] = p["id"]
    app.save_config()
    return p


def delete_profile(pid):
    app = App.get_running_app()
    profs = get_profiles()
    if not app or len(profs) <= 1:
        return False
    for p in profs:
        if p.get("id") == pid:
            _remove_profile_photo(p.get("photo"))
    profs = [p for p in profs if p.get("id") != pid]
    app.config_data["profiles"] = profs
    if app.config_data.get("active_profile") == pid:
        app.config_data["active_profile"] = profs[0]["id"]
    app.save_config()
    return True


def credit_profile_playtime(old_totals, new_totals):
    """Suma al perfil activo el tiempo de juego nuevo (diferencia entre dos mediciones)."""
    p = get_active_profile()
    if not p:
        return
    pt = p.setdefault("playtime_ms", {})
    old_totals = old_totals or {}
    for k, v in (new_totals or {}).items():
        d = v - old_totals.get(k, 0)
        if d > 0:
            pt[k] = pt.get(k, 0) + d


def known_games():
    """{clave: nombre} de los juegos/apps del launcher (con el nombre que les puso el usuario)."""
    cfg = _get_app_config()
    out = {}
    for g in list(DEFAULT_GAMES) + list(cfg.get("imported_apps") or []):
        if g.get("action"):
            continue
        key = _stat_key(g)
        if key:
            out[key] = apply_custom_name(g).get("name") or original_name(g) or key
    return out


def profile_stats(profile):
    """(milisegundos jugados en total, cantidad de juegos distintos con al menos 1 min)."""
    known = known_games()
    pt = {k: v for k, v in ((profile or {}).get("playtime_ms") or {}).items() if k in known and v > 0}
    return sum(pt.values()), sum(1 for v in pt.values() if v >= 60000)


def _hours_label(h):
    return "1 hora" if h == 1 else f"{h} horas"


def compute_badges(profile):
    """Lista de logros del perfil, ordenados de mayor a menor nivel.
    Cada logro: medal (texto de la medalla), tier, title, sub."""
    cfg = _get_app_config()
    known = known_games()
    profile = profile or {}
    pt = {k: v for k, v in (profile.get("playtime_ms") or {}).items() if k in known and v > 0}
    out = []

    # Un logro por juego: el nivel más alto de horas que alcanzó ("Jugaste 5 horas a Batman")
    for key, ms in pt.items():
        reached = [t for t in GAME_HOUR_TIERS if ms / 3600000.0 >= t[0]]
        if not reached:
            continue
        h, tier = reached[-1]
        out.append({"medal": f"{h}h", "tier": tier,
                    "title": f"Jugaste {_hours_label(h)} a {known[key]}",
                    "sub": f"{tier} · {format_playtime(ms)} en total",
                    "rank": TIER_RANK[tier], "w": ms})

    total_ms = sum(pt.values())
    reached = [t for t in TOTAL_HOUR_TIERS if total_ms / 3600000.0 >= t[0]]
    if reached:
        h, tier = reached[-1]
        out.append({"medal": f"{h}h", "tier": tier,
                    "title": f"Jugaste {_hours_label(h)} en total",
                    "sub": f"{tier} · sumando todos tus juegos",
                    "rank": TIER_RANK[tier], "w": total_ms})

    tried = sum(1 for v in pt.values() if v >= 600000)   # al menos 10 min
    reached = [t for t in EXPLORER_TIERS if tried >= t[0]]
    if reached:
        n, tier = reached[-1]
        out.append({"medal": f"x{n}", "tier": tier,
                    "title": f"Probaste {n} juegos distintos",
                    "sub": f"{tier} · Explorador",
                    "rank": TIER_RANK[tier], "w": tried})

    photo = profile.get("photo") or ""
    if profile.get("name") and profile.get("bio") and photo and os.path.exists(photo):
        out.append({"medal": "ID", "tier": "Plata", "title": "Perfil completo",
                    "sub": "Plata · Nombre, descripción y foto",
                    "rank": TIER_RANK["Plata"], "w": 0})

    renamed = len(cfg.get("custom_names") or {})
    if renamed:
        tier = "Plata" if renamed >= 5 else "Bronce"
        out.append({"medal": "Aa", "tier": tier,
                    "title": "Personalizaste tus juegos" if renamed > 1 else "Le cambiaste el nombre a un juego",
                    "sub": f"{tier} · {renamed} {'nombres propios' if renamed > 1 else 'nombre propio'}",
                    "rank": TIER_RANK[tier], "w": renamed})

    out.sort(key=lambda b: (-b["rank"], -b["w"]))
    return out



def _accumulate(events, totals, active, cursor, now):
    """Suma tiempo en primer plano por paquete.
    events: [(ts_ms, tipo, pkg, clase)] ordenados. tipo 1=resumed, 2=paused, 23=stopped,
    16=pantalla apagada, 26=apagado. active: [[pkg, clase], ...] abiertas en la pasada anterior.
    Devuelve (totals, active) para guardar y seguir en la proxima pasada."""
    act = {(p, c) for p, c in active}
    cnt, since = {}, {}
    for p, c in act:
        cnt[p] = cnt.get(p, 0) + 1
        since[p] = cursor
    for ts, et, pkg, cls in events:
        if et == 1:
            if (pkg, cls) not in act:
                act.add((pkg, cls))
                if cnt.get(pkg, 0) == 0:
                    since[pkg] = ts
                cnt[pkg] = cnt.get(pkg, 0) + 1
        elif et in (2, 23):
            if (pkg, cls) in act:
                act.discard((pkg, cls))
                cnt[pkg] -= 1
                if cnt[pkg] == 0:
                    totals[pkg] = totals.get(pkg, 0) + max(0, ts - since[pkg])
        elif et in (16, 26):
            for p in [p for p, n in cnt.items() if n > 0]:
                totals[p] = totals.get(p, 0) + max(0, ts - since[p])
                cnt[p] = 0
            act.clear()
    for p, n in cnt.items():
        if n > 0:
            totals[p] = totals.get(p, 0) + max(0, now - since[p])
    return totals, [[p, c] for p, c in sorted(act)]


def usage_access_granted():
    if IS_PC:
        return False
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Context = autoclass("android.content.Context")
        ctx = PythonActivity.mActivity
        ops = ctx.getSystemService(Context.APP_OPS_SERVICE)
        uid = ctx.getApplicationInfo().uid
        return ops.checkOpNoThrow("android:get_usage_stats", uid, ctx.getPackageName()) == 0
    except Exception as e:
        print(f"Error comprobando acceso de uso: {e}")
        return False


def request_usage_access():
    if IS_PC:
        return
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Settings = autoclass("android.provider.Settings")
        Intent = autoclass("android.content.Intent")
        intent = Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        PythonActivity.mActivity.startActivity(intent)
    except Exception as e:
        print(f"Error al pedir acceso de uso: {e}")


def _query_usage_events(begin, end):
    from jnius import autoclass
    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    Event = autoclass("android.app.usage.UsageEvents$Event")
    usm = PythonActivity.mActivity.getSystemService("usagestats")
    evs = usm.queryEvents(begin, end)
    e = Event()
    out = []
    while evs.hasNextEvent():
        evs.getNextEvent(e)
        t = int(e.getEventType())
        if t in (1, 2, 16, 23, 26):
            out.append((int(e.getTimeStamp()), t, str(e.getPackageName() or ""), str(e.getClassName() or "")))
    out.sort(key=lambda x: x[0])
    return out


def record_launch(data):
    """Pone la app lanzada primera en la fila (se guarda el orden de recientes)."""
    try:
        key = _stat_key(data)
        app = App.get_running_app()
        if not key or not app:
            return
        order = [k for k in (app.config_data.get("recent_order") or []) if k != key]
        order.insert(0, key)
        app.config_data["recent_order"] = order[:RECENT_MAX]
        app.save_config()

        def _reorder(dt):
            reload_home_screens(app.root, select_first=True)

        Clock.schedule_once(_reorder, 0.6)
    except Exception as e:
        print(f"Error registrando lanzamiento: {e}")


def launch(data):
    action = data.get("action")
    if action:
        try:
            app = App.get_running_app()
            if app and hasattr(app, "handle_action"):
                if app.handle_action(action, data):
                    return
        except Exception:
            pass

    record_launch(data)

    if _rom_info(data):
        if is_pc_mode() or not launch_rom(data):
            play_sound("Error.wav")
        return

    if is_pc_mode():
        pc = data.get("pc")
        if not pc:
            play_sound("Error.wav")
            return
        if pc.startswith("http"):
            webbrowser.open(pc)
        elif pc in PC_APPS:
            _launch_pc_app(pc)
        elif pc == "discord":
            paths = [
                os.path.expandvars(r"%LOCALAPPDATA%\Discord\Update.exe"),
                "/usr/bin/discord",
                "/Applications/Discord.app/Contents/MacOS/Discord",
            ]
            for p in paths:
                if os.path.exists(p):
                    if "Update.exe" in p:
                        subprocess.Popen([p, "--processStart", "Discord.exe"])
                    else:
                        subprocess.Popen([p])
                    return
            play_sound("Error.wav")
        elif pc == "explorer":
            if platform.system() == "Windows":
                subprocess.Popen(["explorer"])
            elif platform.system() == "Darwin":
                subprocess.Popen(["open", os.path.expanduser("~")])
            else:
                subprocess.Popen(["xdg-open", os.path.expanduser("~")])
    else:
        pkg = data.get("pkg")
        if not pkg:
            play_sound("Error.wav")
            return
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            context = PythonActivity.mActivity
            pm = context.getPackageManager()

            if "/" in pkg:
                package_name, activity = pkg.split("/", 1)
                if activity.startswith("."):
                    activity = package_name + activity
            else:
                package_name = pkg
                activity = None

            intent = pm.getLaunchIntentForPackage(package_name)
            if intent is None and activity:
                ComponentName = autoclass("android.content.ComponentName")
                intent = Intent(Intent.ACTION_MAIN)
                intent.addCategory(Intent.CATEGORY_LAUNCHER)
                intent.setComponent(ComponentName(package_name, activity))

            if intent is not None:
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED)
                context.startActivity(intent)
                set_running_game(package_name, data.get("name", ""))
            else:
                play_sound("Error.wav")
        except Exception:
            try:
                subprocess.Popen(
                    ["am", "start", "-n", pkg],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                play_sound("Error.wav")


# ─────────────────────────────────────────────────────────────────────────────
# DIBUJO VECTORIAL DE ÍCONOS
# ─────────────────────────────────────────────────────────────────────────────

def draw_icon_on(canvas, name, cx, cy, size, light=False, pkg=None):
    s = size
    h = s * 0.50
    q = s * 0.25
    e = s * 0.11
    fg = get_color_from_hex("#2d2d2d") if light else WHITE

    if pkg and not is_pc_mode():
        native_tex = _android_package_texture(pkg)
        if native_tex is not None:
            with canvas:
                Color(1, 1, 1, 1)
                RoundedRectangle(texture=native_tex, pos=(cx - h, cy - h), size=(s, s), radius=[dp(8)])
            return

    tex = _icon_texture(name)
    with canvas:
        if tex is not None:
            Color(1, 1, 1, 1)
            Rectangle(texture=tex, pos=(cx - h, cy - h), size=(s, s))
            return

        if name == "retroarch":
            Color(*WHITE)
            Triangle(points=[cx-q*0.65, cy-h*0.55, cx-q*0.65, cy+h*0.55, cx+h*0.65, cy])
        elif name == "dolphin":
            Color(*WHITE)
            Ellipse(pos=(cx-q*1.0, cy-e*1.0), size=(s*0.62, e*2.1))
            Color(0.07, 0.55, 0.90, 1)
            Ellipse(pos=(cx-q*0.52, cy-e*0.55), size=(s*0.32, e*1.1))
            Color(*WHITE)
            Line(points=[cx-q*0.10, cy-e*0.15, cx+h*0.48, cy+e*0.48], width=dp(2.4))
        elif name == "ppsspp":
            Color(*WHITE)
            for xo in [-q*0.85, 0, q*0.85]:
                Rectangle(pos=(cx+xo-e, cy-h*0.45), size=(e*2, s*0.55))
            Rectangle(pos=(cx-q*0.85, cy+e*0.8), size=(s*0.50, e*1.4))
        elif name == "mupen":
            Color(0.92, 0.15, 0.15, 1)
            Ellipse(pos=(cx-e*1.2, cy-e*0.4), size=(e*2.4, e*2.4))
            Color(*WHITE)
            Ellipse(pos=(cx-h*0.65, cy+e*0.5), size=(e*2.0, e*2.0))
            Ellipse(pos=(cx+h*0.30, cy+e*0.5), size=(e*2.0, e*2.0))
        elif name == "mgba":
            Color(*WHITE)
            Rectangle(pos=(cx-q*0.75, cy-e*0.3), size=(s*0.42, e*1.5))
            Color(0.15, 0.85, 0.35, 1)
            Ellipse(pos=(cx+q*0.20, cy-e*1.4), size=(e*2.6, e*2.6))
        elif name == "drastic":
            Color(0.05, 0.78, 0.95, 1)
            RoundedRectangle(pos=(cx-h+e*2, cy+e*1.1), size=(s-e*4, h*0.64), radius=[dp(6)])
            RoundedRectangle(pos=(cx-h+e*2, cy-h*0.60), size=(s-e*4, h*0.64), radius=[dp(6)])
        elif name == "yuzu":
            Color(*WHITE)
            Line(circle=(cx-q*0.32, cy, q*0.70), width=dp(2.8))
            Line(circle=(cx+q*0.32, cy, q*0.70), width=dp(2.8))
        elif name == "steam":
            Color(*WHITE)
            Ellipse(pos=(cx-q*0.78, cy-q*0.78), size=(s*0.52, s*0.52))
            Color(0.10, 0.17, 0.27, 1)
            Ellipse(pos=(cx-q*0.40, cy-q*0.40), size=(s*0.26, s*0.26))
            Color(*WHITE)
            Line(points=[cx-q*0.02, cy+q*0.10, cx+h*0.42, cy+h*0.22], width=dp(3.0))
            Ellipse(pos=(cx+h*0.18, cy+h*0.04), size=(s*0.22, s*0.22))
        elif name == "moonlight":
            Color(0.95, 0.88, 0.30, 1)
            Ellipse(pos=(cx-q*0.85, cy-q*0.85), size=(s*0.56, s*0.56))
            Color(0.08, 0.08, 0.22, 1)
            Ellipse(pos=(cx-q*0.22, cy-q*0.88), size=(s*0.52, s*0.52))
        elif name == "discord":
            Color(*WHITE)
            RoundedRectangle(pos=(cx-h*0.72, cy-h*0.52), size=(s*0.72, s*0.52), radius=[dp(10)])
            Color(0.32, 0.37, 0.85, 1)
            Ellipse(pos=(cx-q*0.75, cy-e*0.3), size=(e*2.2, e*2.2))
            Ellipse(pos=(cx+q*0.22, cy-e*0.3), size=(e*2.2, e*2.2))
        elif name == "android_app":
            Color(1, 1, 1, 0.90)
            RoundedRectangle(pos=(cx-h*0.72, cy-h*0.72), size=(s*0.72, s*0.72), radius=[dp(12)])
            Color(0.15, 0.15, 0.20, 0.85)
            Triangle(points=[cx-q*0.45, cy-q*0.55, cx-q*0.45, cy+q*0.55, cx+q*0.65, cy])
        elif name == "news":
            Color(*NRED)
            RoundedRectangle(pos=(cx-h*0.78, cy-h*0.55), size=(s*0.78, s*0.62), radius=[dp(6)])
            Triangle(points=[cx-q*0.5, cy-h*0.55, cx-q*0.1, cy-h*0.55, cx-q*0.55, cy-h*0.85])
            Color(*WHITE)
            Rectangle(pos=(cx-q*0.9, cy+e*0.2), size=(s*0.44, e*1.2))
            Rectangle(pos=(cx-q*0.9, cy-e*1.4), size=(s*0.30, e*1.2))
        elif name == "profile":
            Color(*NBLU)
            Ellipse(pos=(cx - s*0.17, cy + s*0.02), size=(s*0.34, s*0.34))
            RoundedRectangle(pos=(cx - s*0.31, cy - s*0.40), size=(s*0.62, s*0.38),
                             radius=[s*0.30, s*0.30, dp(3), dp(3)])
        elif name == "shop":
            Color(*NORG)
            RoundedRectangle(pos=(cx-h*0.72, cy-h*0.78), size=(s*0.72, s*0.68), radius=[dp(5)])
            Line(points=[cx-q*0.48, cy+e*0.6, cx-q*0.48, cy+h*0.68,
                         cx+q*0.48, cy+h*0.68, cx+q*0.48, cy+e*0.6], width=dp(2.4))
        elif name == "gallery_dock":
            Color(*NBLU)
            RoundedRectangle(pos=(cx-h*0.76, cy-h*0.76), size=(s*0.76, s*0.76), radius=[dp(6)])
            Color(*WHITE)
            Ellipse(pos=(cx-q*0.85, cy+e*0.8), size=(e*2.4, e*2.4))
            Triangle(points=[cx-h*0.56, cy-h*0.48, cx-e*0.4, cy+e*1.4, cx+q*0.5, cy-h*0.48])
            Triangle(points=[cx-e*0.2, cy-h*0.48, cx+q*0.6, cy+e*0.6, cx+h*0.56, cy-h*0.48])
        elif name == "controllers":
            Color(*fg)
            RoundedRectangle(pos=(cx-h*0.76, cy-h*0.72), size=(h*0.64, s*0.72), radius=[dp(7), 0, 0, dp(7)])
            RoundedRectangle(pos=(cx+h*0.12, cy-h*0.72), size=(h*0.64, s*0.72), radius=[0, dp(7), dp(7), 0])
            col_in = SURFACE if light else BG
            Color(*col_in)
            Ellipse(pos=(cx-h*0.54, cy+e*1.2), size=(e*1.8, e*1.8))
            Ellipse(pos=(cx+h*0.26, cy-e*1.4), size=(e*1.8, e*1.8))
        elif name == "apps_import":
            Color(*NGRN)
            Line(points=[cx-h*0.62, cy, cx+h*0.62, cy], width=dp(3.0))
            Line(points=[cx, cy-h*0.62, cx, cy+h*0.62], width=dp(3.0))
        elif name == "settings":
            Color(*fg)
            Ellipse(pos=(cx-h*0.68, cy-h*0.68), size=(s*0.68, s*0.68))
            for ang in range(0, 360, 45):
                r = math.radians(ang)
                tx = cx + math.cos(r) * h * 0.72
                ty = cy + math.sin(r) * h * 0.72
                Ellipse(pos=(tx-e*1.1, ty-e*1.1), size=(e*2.2, e*2.2))
            col_in = SURFACE if light else BG
            Color(*col_in)
            Ellipse(pos=(cx-q*0.62, cy-q*0.62), size=(s*0.31, s*0.31))
        elif name == "eshop":
            Color(*fg)
            RoundedRectangle(pos=(cx - h * 0.62, cy - h * 0.66), size=(h * 1.24, h * 1.10), radius=[dp(5)])
            Color(*NORG)
            Line(circle=(cx, cy + h * 0.30, h * 0.34, -90, 90), width=dp(2.6))
            Color(*(SURFACE if light else BG))
            Ellipse(pos=(cx - h * 0.30, cy - h * 0.34), size=(h * 0.60, h * 0.60))
            Color(*NORG)
            Ellipse(pos=(cx - h * 0.18, cy - h * 0.22), size=(h * 0.36, h * 0.36))
        elif name == "app_drawer":
            Color(*WHITE)
            cell = s * 0.17
            gap = s * 0.07
            for i in range(3):
                for j in range(3):
                    RoundedRectangle(pos=(cx - cell * 1.5 - gap + i * (cell + gap),
                                          cy - cell * 1.5 - gap + j * (cell + gap)),
                                     size=(cell, cell), radius=[dp(3)])
        elif name == "power_blue":
            Color(*fg)
            Line(circle=(cx, cy, h*0.62), width=dp(2.6), angle_start=45, angle_end=315)
            Line(points=[cx, cy+e*0.8, cx, cy+h*0.75], width=dp(2.6))
        else:
            Color(*fg)
            RoundedRectangle(pos=(cx-h*0.7, cy-h*0.7), size=(s*0.7, s*0.7), radius=[dp(6)])


# ─────────────────────────────────────────────────────────────────────────────
# DATOS BASE
# ─────────────────────────────────────────────────────────────────────────────

DEFAULT_GAMES = []

HOME_APP_LIMIT = 5   # apps visibles en la pantalla principal (el resto va al cajon)
DRAWER_TILE = {"name": "Todas las apps", "icon": "app_drawer", "pkg": None, "pc": None,
               "action": "app_drawer", "color": [0.17, 0.20, 0.27, 1]}

DOCK = [
    {"name": "Perfiles",       "icon": "profile",      "pkg": None, "pc": None, "action": "profiles"},
    {"name": "eShop",          "icon": "eshop",         "pkg": None, "pc": None, "action": "eshop"},
    {"name": "Álbum",          "icon": "gallery_dock", "pkg": None, "pc": None, "action": "captures"},
    {"name": "Mandos",         "icon": "controllers",  "pkg": None, "pc": None, "action": "controller_test"},
    {"name": "Importar Apps",  "icon": "apps_import",  "pkg": None, "pc": None, "action": "import_apps"},
    {"name": "Configuración",  "icon": "settings",     "pkg": None, "pc": None, "action": "settings"},
    {"name": "Modo reposo",    "icon": "power_blue",   "pkg": None, "pc": None, "action": "quit"},
]


# ─────────────────────────────────────────────────────────────────────────────
# COMPONENTES UI PRINCIPALES (GameTile & DockIcon)
# ─────────────────────────────────────────────────────────────────────────────

# Regulador de tamaño: 0 = tamaño actual (se ajusta solo a la pantalla), 1 = tamaño anterior (el más grande)
TILE_SEL_MAX = dp(232)


class GameTile(ButtonBehavior, Widget):
    selected = BooleanProperty(False)
    pulse_alpha = NumericProperty(1.0)

    BASE_SIZE = dp(215)
    SEL_SIZE  = dp(232)

    def __init__(self, data, **kwargs):
        super().__init__(**kwargs)
        self.data = data
        self.size_hint = (None, None)
        self.size = (self.BASE_SIZE, self.BASE_SIZE)
        self._pulse_anim = None
        self.bind(
            pos=self._redraw,
            size=self._redraw,
            selected=self._redraw,
            pulse_alpha=self._redraw,
        )

    def _redraw(self, *a):
        self.canvas.before.clear()
        cx = self.center_x
        cy = self.center_y
        pad_out = dp(6)

        with self.canvas.before:
            Color(0, 0, 0, 0.16 if not self.selected else 0.26)
            RoundedRectangle(
                pos=(self.x + dp(2), self.y - dp(4)),
                size=(self.width, self.height),
                radius=[dp(6)],
            )

            if self.selected:
                Color(SEL_CYAN[0], SEL_CYAN[1], SEL_CYAN[2], 0.30 * self.pulse_alpha)
                RoundedRectangle(
                    pos=(self.x - pad_out - dp(3), self.y - pad_out - dp(3)),
                    size=(self.width + (pad_out + dp(3)) * 2, self.height + (pad_out + dp(3)) * 2),
                    radius=[dp(10)],
                )
                Color(SEL_CYAN[0], SEL_CYAN[1], SEL_CYAN[2], 0.75 + 0.25 * self.pulse_alpha)
                Line(
                    rounded_rectangle=[
                        self.x - pad_out,
                        self.y - pad_out,
                        self.width + pad_out * 2,
                        self.height + pad_out * 2,
                        dp(8),
                    ],
                    width=dp(3.2),
                )

            Color(*self.data.get("color", [0.15, 0.35, 0.75, 1]))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(5)])

            icon_sz = min(self.width, self.height) * (0.72 if self.data.get("pkg") and not is_pc_mode() else 0.48)
            draw_icon_on(
                self.canvas.before,
                self.data.get("icon", "android_app"),
                cx,
                cy,
                size=icon_sz,
                pkg=self.data.get("pkg"),
            )

    def on_selected(self, *a):
        if self._pulse_anim:
            self._pulse_anim.cancel(self)
            self._pulse_anim = None

        if self.selected:
            Animation(size=(self.SEL_SIZE, self.SEL_SIZE), duration=0.12, t="out_quad").start(self)
            self._pulse_anim = (
                Animation(pulse_alpha=0.35, duration=0.65, t="in_out_sine")
                + Animation(pulse_alpha=1.0, duration=0.65, t="in_out_sine")
            )
            self._pulse_anim.repeat = True
            self._pulse_anim.start(self)
        else:
            self.pulse_alpha = 1.0
            Animation(size=(self.BASE_SIZE, self.BASE_SIZE), duration=0.10, t="out_quad").start(self)


class DockIcon(ButtonBehavior, Widget):
    selected = BooleanProperty(False)

    def __init__(self, data, **kwargs):
        super().__init__(**kwargs)
        self.data = data
        self.size_hint = (None, None)
        self.size = (dp(62), dp(62))
        self.bind(pos=self._redraw, size=self._redraw, selected=self._redraw)

    def _redraw(self, *a):
        self.canvas.before.clear()
        r  = dp(26) if not self.selected else dp(28)
        cx = self.center_x
        cy = self.center_y

        with self.canvas.before:
            Color(0, 0, 0, 0.14)
            Ellipse(pos=(cx - r + dp(1), cy - r - dp(2)), size=(r * 2, r * 2))

            Color(*SURFACE)
            Ellipse(pos=(cx - r, cy - r), size=(r * 2, r * 2))

            if self.selected:
                Color(*SEL_CYAN)
                Line(circle=(cx, cy, r + dp(3)), width=dp(2.6))

            is_light = not bool(_get_app_config().get("dark_mode", False))
            draw_icon_on(
                self.canvas.before,
                self.data["icon"],
                cx,
                cy,
                size=r * 1.05,
                light=is_light,
            )


# ─────────────────────────────────────────────────────────────────────────────
# HOME SCREEN (Pantalla Principal)
# ─────────────────────────────────────────────────────────────────────────────

class _Scrim(FloatLayout):
    """Fondo oscuro que se come los toques para que no lleguen a las tarjetas de atras."""
    def on_touch_down(self, touch):
        super().on_touch_down(touch)
        return True

    def on_touch_move(self, touch):
        super().on_touch_move(touch)
        return True

    def on_touch_up(self, touch):
        super().on_touch_up(touch)
        return True


class CloseGameDialogMixin:
    """Cartel "¿Querés cerrar el juego?" (boton Start). Lo usan HomeScreen y XmbScreen.
    Necesita: self._root (FloatLayout), self._dlg, self._dlg_sel, self._dlg_btns y self._refresh_hints()."""

    # ── Cartel: ¿cerrar el juego abierto? (boton Start) ──────────────────
    def _open_close_dialog(self):
        if self._dlg is not None or IS_PC:
            return
        info = get_running_game()
        if not info:
            return
        _, name = info
        play_sound("Enter & Back.wav")

        dlg = _Scrim(size_hint=(1, 1))
        with dlg.canvas.before:
            Color(0, 0, 0, 0.70)
            bg = Rectangle(pos=dlg.pos, size=dlg.size)
        dlg.bind(pos=lambda *a: setattr(bg, "pos", dlg.pos),
                 size=lambda *a: setattr(bg, "size", dlg.size))

        panel = BoxLayout(orientation="vertical", size_hint=(None, None),
                          size=(dp(400), dp(200)), padding=dp(18), spacing=dp(8),
                          pos_hint={"center_x": 0.5, "center_y": 0.5})
        with panel.canvas.before:
            Color(0.11, 0.12, 0.16, 1)
            pbg = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[dp(10)])
            Color(SEL_CYAN[0], SEL_CYAN[1], SEL_CYAN[2], 1)
            pline = Line(rounded_rectangle=[panel.x, panel.y, panel.width, panel.height, dp(10)], width=dp(1.6))
        panel.bind(
            pos=lambda *a: (setattr(pbg, "pos", panel.pos),
                            setattr(pline, "rounded_rectangle", [panel.x, panel.y, panel.width, panel.height, dp(10)])),
            size=lambda *a: (setattr(pbg, "size", panel.size),
                             setattr(pline, "rounded_rectangle", [panel.x, panel.y, panel.width, panel.height, dp(10)])))

        panel.add_widget(Label(text="¿Querés cerrar el juego?", font_size=dp(20), bold=True,
                               color=(1, 1, 1, 1), size_hint=(1, None), height=dp(34)))
        nm = Label(text=name, font_size=dp(15), color=SEL_CYAN, size_hint=(1, 1),
                   halign="center", valign="middle")
        nm.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        panel.add_widget(nm)

        row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(48), spacing=dp(12))
        b_close = Button(text="Cerrar juego", font_size=dp(16), bold=True, background_normal="",
                         background_down="", color=(1, 1, 1, 1))
        b_cancel = Button(text="Cancelar", font_size=dp(16), bold=True, background_normal="",
                          background_down="", color=(1, 1, 1, 1))
        b_close.bind(on_release=lambda *a: self._dlg_press_close())
        b_cancel.bind(on_release=lambda *a: self._close_dialog())
        row.add_widget(b_close)
        row.add_widget(b_cancel)
        panel.add_widget(row)

        dlg.add_widget(panel)
        self._dlg = dlg
        self._dlg_nm = nm
        self._dlg_row = row
        self._dlg_busy = False
        self._dlg_btns = [b_close, b_cancel]
        self._dlg_sel = 1   # por defecto "Cancelar": un toque de mas no cierra el juego
        self._dlg_paint()
        self._root.add_widget(dlg)

    def _dlg_paint(self):
        for i, b in enumerate(self._dlg_btns):
            on = (i == self._dlg_sel)
            if i == 0:
                b.background_color = (0.85, 0.22, 0.25, 1) if on else (0.30, 0.16, 0.18, 1)
            else:
                b.background_color = (0.04, 0.72, 0.90, 1) if on else (0.20, 0.22, 0.28, 1)

    def _close_dialog(self):
        if self._dlg is not None:
            try:
                self._root.remove_widget(self._dlg)
            except Exception:
                pass
        self._dlg = None
        self._dlg_btns = []

    def _dlg_press_close(self):
        """Toque en 'Cerrar juego': cierra siempre (antes dependía de qué botón estaba resaltado)."""
        self._dlg_sel = 0
        self._do_close_game()

    def _dlg_confirm(self):
        """Botón A del mando: ejecuta el botón resaltado."""
        if getattr(self, "_dlg_busy", False) or self._dlg_sel != 0:
            self._close_dialog()
            return
        self._do_close_game()

    def _do_close_game(self):
        if getattr(self, "_dlg_busy", False):
            return
        self._dlg_busy = True
        play_sound("Turn Off.wav")
        ok, msg = close_running_game()
        dlg = self._dlg
        if dlg is None:
            self._refresh_hints()
            return
        try:
            self._dlg_nm.text = msg
            self._dlg_nm.color = (0.45, 1.0, 0.55, 1) if ok else (1.0, 0.5, 0.5, 1)
            self._dlg_row.disabled = True
            self._dlg_row.opacity = 0
        except Exception:
            pass
        self._refresh_hints()
        Clock.schedule_once(lambda dt: self._close_dialog() if self._dlg is dlg else None, 2.0 if ok else 6.0)

    def _dlg_move(self, delta):
        self._dlg_sel = max(0, min(1, self._dlg_sel + delta))
        self._dlg_paint()


# ── Cartel "¿Querés actualizar?" al abrir la app ─────────────────────────────
_UPD_STATE = {"open": False}


def show_update_dialog(version, apk_url):
    """Cartel sobre cualquier pantalla. Se maneja con toque, teclado o mando (A = actualizar, B = ahora no)."""
    if _UPD_STATE["open"] or IS_PC:
        return
    _UPD_STATE["open"] = True
    _TEXT_MODALS[0] += 1      # las pantallas de atras dejan de leer teclado y mando
    play_sound("Enter & Back.wav")

    dlg = _Scrim(size_hint=(1, 1))
    with dlg.canvas.before:
        Color(0, 0, 0, 0.72)
        bg = Rectangle(pos=dlg.pos, size=dlg.size)
    dlg.bind(pos=lambda *a: setattr(bg, "pos", dlg.pos), size=lambda *a: setattr(bg, "size", dlg.size))

    panel = BoxLayout(orientation="vertical", size_hint=(None, None), size=(dp(440), dp(236)),
                      padding=dp(18), spacing=dp(8), pos_hint={"center_x": 0.5, "center_y": 0.5})
    with panel.canvas.before:
        Color(0.11, 0.12, 0.16, 1)
        pbg = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[dp(10)])
        Color(SEL_CYAN[0], SEL_CYAN[1], SEL_CYAN[2], 1)
        pline = Line(rounded_rectangle=[panel.x, panel.y, panel.width, panel.height, dp(10)], width=dp(1.6))
    panel.bind(
        pos=lambda *a: (setattr(pbg, "pos", panel.pos),
                        setattr(pline, "rounded_rectangle", [panel.x, panel.y, panel.width, panel.height, dp(10)])),
        size=lambda *a: (setattr(pbg, "size", panel.size),
                         setattr(pline, "rounded_rectangle", [panel.x, panel.y, panel.width, panel.height, dp(10)])))

    panel.add_widget(Label(text="¿Querés actualizar NXDeck?", font_size=dp(21), bold=True,
                           color=(1, 1, 1, 1), size_hint=(1, None), height=dp(36)))
    msg = Label(text=f"Hay una versión nueva: v{version}\nTenés la v{CURRENT_VERSION}.",
                font_size=dp(15), color=SEL_CYAN, size_hint=(1, 1), halign="center", valign="middle")
    msg.bind(size=lambda inst, val: setattr(inst, "text_size", val))
    panel.add_widget(msg)

    row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(48), spacing=dp(12))
    b_yes = Button(text="Actualizar", font_size=dp(16), bold=True, background_normal="", background_down="",
                   color=(1, 1, 1, 1))
    b_no = Button(text="Ahora no", font_size=dp(16), bold=True, background_normal="", background_down="",
                  color=(1, 1, 1, 1))
    row.add_widget(b_yes)
    row.add_widget(b_no)
    panel.add_widget(row)
    dlg.add_widget(panel)

    st = {"sel": 0, "busy": False, "closed": False}

    def paint():
        b_yes.background_color = (0.04, 0.72, 0.90, 1) if st["sel"] == 0 else (0.20, 0.22, 0.28, 1)
        b_no.background_color = (0.04, 0.72, 0.90, 1) if st["sel"] == 1 else (0.20, 0.22, 0.28, 1)
        if st["busy"]:
            b_yes.background_color = (0.16, 0.18, 0.22, 1)

    def close(*a):
        if st["closed"]:
            return
        st["closed"] = True
        try:
            Window.unbind(on_key_down=on_key, on_joy_button_down=on_joy, on_joy_hat=on_hat)
        except Exception:
            pass
        try:
            Window.remove_widget(dlg)
        except Exception:
            pass
        _TEXT_MODALS[0] = max(0, _TEXT_MODALS[0] - 1)
        _UPD_STATE["open"] = False

    def progress(text):
        if st["closed"]:
            return
        msg.text = text
        low = text.lower()
        if low.startswith("error") or "navegador" in low or low.startswith("instalador"):
            Clock.schedule_once(close, 7.0)

    def do_update(*a):
        if st["busy"]:
            return
        if not apk_url:
            progress("Error: la release no tiene archivo APK")
            return
        st["busy"] = True
        st["sel"] = 1
        b_yes.disabled = True
        b_no.text = "Cerrar"
        msg.text = "Descargando..."
        paint()
        play_sound("Run Title.wav")
        download_and_install_update(apk_url, progress)

    def confirm():
        if st["sel"] == 0 and not st["busy"]:
            do_update()
        else:
            close()

    def move(d):
        if st["busy"]:
            return
        st["sel"] = max(0, min(1, st["sel"] + d))
        paint()

    def on_key(window, key, scancode, codepoint, modifier):
        if key in (276, ord("a")):
            move(-1)
        elif key in (275, ord("d")):
            move(1)
        elif key in (13, ord("z"), ord(" ")):
            confirm()
        elif key == 27:
            close()
        else:
            return False
        return True

    def on_joy(window, stickid, buttonid):
        b = joy_canon(buttonid)
        if b == 0:
            confirm()
        elif b == 1:
            close()
        elif b == 13:
            move(-1)
        elif b == 14:
            move(1)
        return True

    def on_hat(window, stickid, hatid, value):
        x, _ = value
        if x < 0:
            move(-1)
        elif x > 0:
            move(1)
        return True

    b_yes.bind(on_release=do_update)
    b_no.bind(on_release=close)
    paint()
    Window.bind(on_key_down=on_key, on_joy_button_down=on_joy, on_joy_hat=on_hat)
    Window.add_widget(dlg)


def startup_update_check(app):
    """Al abrir la app busca una release nueva en GitHub y, si hay, muestra el cartel."""
    if IS_PC or not app.config_data.get("auto_update_check", True):
        return

    def cb(has_update, tag, apk_url):
        if not has_update or not apk_url:
            return
        tries = [0]

        def try_show(dt):
            tries[0] += 1
            sm = app.root
            if sm is not None and sm.current != "boot":
                show_update_dialog(tag, apk_url)
            elif tries[0] < 40:
                Clock.schedule_once(try_show, 1.0)   # espera a que termine la pantalla de inicio
        Clock.schedule_once(try_show, 0.5)

    check_github_update(CURRENT_VERSION, GITHUB_OWNER, GITHUB_REPO, cb)


# ─────────────────────────────────────────────────────────────────────────────
# CUADROS CON CAMPO DE TEXTO (cambiar nombre de juegos, editar perfil)
# ─────────────────────────────────────────────────────────────────────────────

_TEXT_MODALS = [0]


def text_modal_open():
    """True mientras hay un cuadro con campo de texto abierto: las pantallas de fondo
    dejan de leer teclado y mando para que se pueda escribir sin que se muevan las tarjetas."""
    return _TEXT_MODALS[0] > 0


def _modal_panel(width, height):
    """Panel oscuro con borde cyan, anclado arriba para que el teclado del celular no lo tape."""
    panel = BoxLayout(orientation="vertical", size_hint=(None, None), size=(width, height),
                      padding=dp(12), spacing=dp(6),
                      pos_hint={"center_x": 0.5, "top": 0.97})
    with panel.canvas.before:
        Color(0.11, 0.12, 0.16, 1)
        pbg = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[dp(10)])
        Color(SEL_CYAN[0], SEL_CYAN[1], SEL_CYAN[2], 1)
        pline = Line(rounded_rectangle=[panel.x, panel.y, panel.width, panel.height, dp(10)], width=dp(1.6))

    def _sync(*a):
        pbg.pos, pbg.size = panel.pos, panel.size
        pline.rounded_rectangle = [panel.x, panel.y, panel.width, panel.height, dp(10)]

    panel.bind(pos=_sync, size=_sync)
    return panel


def _dark_input(**kw):
    return TextInput(
        background_normal="", background_active="", background_color=(0.19, 0.21, 0.27, 1),
        foreground_color=(1, 1, 1, 1), cursor_color=SEL_CYAN, hint_text_color=(1, 1, 1, 0.38),
        selection_color=(SEL_CYAN[0], SEL_CYAN[1], SEL_CYAN[2], 0.35),
        font_size=dp(16), padding=[dp(12), dp(10)], write_tab=False, **kw)


def _dark_button(text, color, on_release):
    b = Button(text=text, font_size=dp(15), bold=True, background_normal="", background_down="",
               background_color=color, color=(1, 1, 1, 1))
    b.bind(on_release=lambda *a: on_release())
    return b


class TextModal(_Scrim):
    """Base de los cuadros con campo de texto: oscurece el fondo, se cierra con Esc / botón B
    y avisa al resto de las pantallas (text_modal_open) mientras está abierto."""

    def __init__(self, **kw):
        super().__init__(size_hint=(1, 1), **kw)
        with self.canvas.before:
            Color(0, 0, 0, 0.72)
            self._shade = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda *a: setattr(self._shade, "pos", self.pos),
                  size=lambda *a: setattr(self._shade, "size", self.size))
        self._host = None
        self._counted = False
        self._old_sim = ""
        self.bind(parent=self._on_parent)

    def open_in(self, host, root):
        self._host = host
        root.add_widget(self)
        try:
            host._dlg = self      # así la pantalla no abre encima el cartel de "cerrar juego"
        except Exception:
            pass
        self.on_opened()

    def on_opened(self):
        pass

    def _on_parent(self, inst, parent):
        if parent is not None and not self._counted:
            self._counted = True
            _TEXT_MODALS[0] += 1
            Window.bind(on_key_down=self._modal_key, on_joy_button_down=self._modal_joy)
            try:
                self._old_sim = Window.softinput_mode
                Window.softinput_mode = "below_target"
            except Exception:
                pass
        elif parent is None and self._counted:
            self._counted = False
            _TEXT_MODALS[0] = max(0, _TEXT_MODALS[0] - 1)
            Window.unbind(on_key_down=self._modal_key, on_joy_button_down=self._modal_joy)
            try:
                Window.softinput_mode = self._old_sim
            except Exception:
                pass
            try:
                if getattr(self._host, "_dlg", None) is self:
                    self._host._dlg = None
            except Exception:
                pass
            self.on_closed()

    def on_closed(self):
        pass

    def dismiss(self):
        if self.parent is not None:
            self.parent.remove_widget(self)

    def cancel(self):
        self.dismiss()

    def _modal_key(self, window, key, scancode, codepoint, modifier):
        if key == 27:
            self.cancel()
            return True
        return False

    def _modal_joy(self, window, stickid, buttonid):
        if joy_canon(buttonid) == 1:
            self.cancel()

    def focus_later(self, widget, select=False):
        def _f(dt):
            widget.focus = True
            if select:
                try:
                    widget.select_all()
                except Exception:
                    pass
        Clock.schedule_once(_f, 0.2)


class NameDialog(TextModal):
    """Cuadro para cambiarle el nombre a un juego."""

    def __init__(self, data, **kw):
        super().__init__(**kw)
        self._data = data
        orig = original_name(data)
        has_custom = (data.get("name") or "") != orig

        panel = _modal_panel(min(dp(460), Window.width * 0.94), dp(188))
        panel.add_widget(Label(text="Nombre y favorito", font_size=dp(19), bold=True, color=(1, 1, 1, 1),
                               size_hint=(1, None), height=dp(28)))
        sub = Label(text=f"Nombre original: {orig}", font_size=dp(12), color=(1, 1, 1, 0.55),
                    size_hint=(1, None), height=dp(18), halign="center", valign="middle", shorten=True)
        sub.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        panel.add_widget(sub)

        self._input = _dark_input(text=data.get("name") or "", hint_text="Nombre del juego",
                                  multiline=False, size_hint=(1, None), height=dp(44))
        self._input.bind(text=self._limit)
        self._input.bind(on_text_validate=lambda *a: self._save())
        panel.add_widget(self._input)

        row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(44), spacing=dp(8))
        row.add_widget(_dark_button("Guardar", (0.10, 0.62, 0.30, 1), self._save))
        if has_custom:
            row.add_widget(_dark_button("Original", (0.80, 0.45, 0.10, 1), self._restore))
        row.add_widget(_dark_button("Cancelar", (0.30, 0.32, 0.38, 1), self.cancel))
        row.add_widget(_dark_button("Quitar fijo" if is_pinned(data) else "Fijar", (0.16, 0.42, 0.85, 1), self._pin))
        panel.add_widget(row)
        self.add_widget(panel)

    def _pin(self):
        ok = toggle_pinned(self._data)
        play_sound("Enter & Back.wav" if ok else "Error.wav")
        if ok:
            self.dismiss()

    def on_opened(self):
        self.focus_later(self._input, select=True)

    @staticmethod
    def _limit(inst, value):
        if len(value) > 40:
            inst.text = value[:40]

    def _save(self):
        set_custom_name(self._data, self._input.text)
        play_sound("Enter & Back.wav")
        self.dismiss()

    def _restore(self):
        set_custom_name(self._data, "")
        play_sound("Enter & Back.wav")
        self.dismiss()


def open_rename_dialog(host, data):
    """Abre el cuadro para renombrar un juego. host = pantalla que lo muestra (necesita _root)."""
    root = getattr(host, "_root", None)
    if (root is None or not data or data.get("action") or data.get("fn")
            or text_modal_open() or getattr(host, "_dlg", None) is not None):
        return
    play_sound("Enter & Back.wav")
    NameDialog(data).open_in(host, root)


class HomeScreen(CloseGameDialogMixin, Screen):
    game_sel = NumericProperty(0)
    dock_sel = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._gtiles = []
        self._dicons = []
        self._games_data = []
        self._focus  = "games"
        self._root = None
        self._stick_cooldown = 0.0
        self._dlg = None
        self._dlg_sel = 0   # 0 = Cerrar juego, 1 = Cancelar
        self._dlg_btns = []
        self._build()
        Window.bind(on_key_down=self._key)
        Window.bind(on_joy_button_down=self._joy_down,
                    on_joy_hat=self._joy_hat,
                    on_joy_axis=self._joy_axis)
        Window.bind(size=lambda *a: self._reflow())

    def _build(self):
        W = Window.width
        H = Window.height
        root = FloatLayout()
        self._root = root

        with root.canvas.before:
            self._bg_col = Color(*BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *a: setattr(self._bg, "pos", root.pos),
                  size=lambda *a: setattr(self._bg, "size", root.size))

        self._build_topbar(root, W, H)

        self._sel_title = Label(
            text="",
            font_size=dp(20),
            bold=True,
            color=SEL_CYAN,
            halign="left",
            valign="middle",
            size_hint=(None, None),
            size=(W - dp(120), dp(34)),
        )
        self._sel_title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self._sel_title)

        self.scroll = ScrollView(
            size_hint=(None, None),
            do_scroll_x=True,
            do_scroll_y=False,
            bar_width=0,
        )
        self.grid = GridLayout(
            rows=1,
            spacing=dp(18),
            padding=[dp(64), dp(18), dp(64), dp(18)],
            size_hint=(None, 1),
        )
        self.grid.bind(minimum_width=self.grid.setter("width"))
        self.scroll.add_widget(self.grid)
        root.add_widget(self.scroll)

        self._dock_tooltip = Label(
            text="",
            font_size=dp(13),
            bold=True,
            color=SEL_CYAN,
            halign="center",
            size_hint=(None, None),
            size=(dp(240), dp(24)),
            opacity=0,
        )
        root.add_widget(self._dock_tooltip)

        self._build_dock(root, W, H)

        self._footer_line = Widget(size_hint=(None, None))
        root.add_widget(self._footer_line)

        self._con_icon = Widget(size_hint=(None, None), size=(dp(34), dp(22)))
        root.add_widget(self._con_icon)

        self._hints = Label(
            text="(Y) Importar Apps    (X) Renombrar    (A) Iniciar",
            font_size=dp(13),
            bold=True,
            color=TEXT_MAIN,
            halign="right",
            valign="middle",
            size_hint=(None, None),
            size=(dp(640), dp(28)),
        )
        self._hints.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self._hints)

        self.add_widget(root)
        self.reload_games()
        self._reflow()

    def reload_games(self, select_first=False):
        cfg = _get_app_config()
        imported = cfg.get("imported_apps") or []
        hidden = set(cfg.get("hidden_apps") or [])

        combined = []
        seen_pkgs = set()

        for g in DEFAULT_GAMES:
            key = g.get("pkg") or g.get("name")
            if key in hidden:
                continue
            combined.append(g)
            if g.get("pkg"):
                seen_pkgs.add(g["pkg"].split("/", 1)[0])

        for imp in imported:
            pkg = imp.get("pkg") or ""
            base = pkg.split("/", 1)[0]
            if pkg in hidden or base in hidden or base in seen_pkgs:
                continue
            seen_pkgs.add(base)
            combined.append(imp)

        order = cfg.get("recent_order") or []
        if order:
            rank = {k: i for i, k in enumerate(order)}
            combined.sort(key=lambda g: rank.get(_stat_key(g), 10 ** 6))  # estable: el resto conserva su orden

        combined = [apply_custom_name(g) for g in pinned_first(combined)]
        combined = combined[:HOME_APP_LIMIT] + [dict(DRAWER_TILE)]
        self._games_data = combined
        if select_first:
            self.game_sel = 0
        self.grid.clear_widgets()
        self._gtiles.clear()

        for g in self._games_data:
            t = GameTile(data=g)
            t.bind(on_press=lambda tile=t: self._tile_down(tile),
                   on_release=lambda tile=t: self._tile_up(tile))
            self._gtiles.append(t)
            self.grid.add_widget(t)

        if self._gtiles:
            self.game_sel = min(self.game_sel, len(self._gtiles) - 1)
        else:
            self.game_sel = 0

        if select_first:
            try:
                self.scroll.scroll_x = 0
            except Exception:
                pass
        self._update_games()
        self._update_dock()

    def refresh_playtime(self):
        """Suma el tiempo de juego nuevo (UsageStats) en segundo plano y refresca el titulo."""
        if IS_PC or getattr(self, "_pt_busy", False) or not usage_access_granted():
            return
        app = App.get_running_app()
        if not app:
            return
        cfg = app.config_data
        snap_totals = dict(cfg.get("playtime_ms") or {})
        snap_active = list(cfg.get("pt_active") or [])
        snap_cursor = int(cfg.get("pt_cursor") or 0)
        self._pt_busy = True

        def worker():
            res = None
            try:
                now = int(time.time() * 1000)
                cursor = snap_cursor or (now - _PT_BACKFILL_MS)
                events = _query_usage_events(cursor + 1 if snap_cursor else cursor, now)
                totals, active = _accumulate(events, snap_totals, snap_active, cursor, now)
                res = (totals, active, now)
            except Exception as e:
                print(f"Error actualizando tiempo de juego: {e}")
            Clock.schedule_once(lambda dt: self._apply_playtime(res), 0)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_playtime(self, res):
        self._pt_busy = False
        app = App.get_running_app()
        if not res or not app:
            return
        totals, active, now = res
        old_totals = dict(app.config_data.get("playtime_ms") or {})
        new_totals = {k: v for k, v in totals.items() if v > 0}
        app.config_data["playtime_ms"] = new_totals
        credit_profile_playtime(old_totals, new_totals)
        app.config_data["pt_active"] = active
        app.config_data["pt_cursor"] = now
        app.save_config()
        self._update_games()
        refresh_profiles_screen()
        try:
            for nm in ("xmb", "ps5"):
                if self.manager and self.manager.has_screen(nm):
                    self.manager.get_screen(nm).refresh_subtitles()
        except Exception:
            pass

    def _reflow(self):
        if not self._root:
            return

        W = Window.width
        H = Window.height
        TOP_H    = dp(58)
        FOOTER_H = dp(44)
        DOCK_H   = dp(84)
        TITLE_H  = dp(36)

        # Arriba a la derecha, con jerarquía: hora + batería (lo principal) y,
        # más chico y apagado, "fecha · temperatura" debajo.
        right = W - dp(28)
        if hasattr(self, "_bat_w"):
            self._bat_w.pos = (right - dp(28), H - TOP_H + dp(30))
            self._redraw_bat()
        if hasattr(self, "_clk"):
            self._clk.pos = (right - dp(28) - dp(12) - self._clk.width, H - TOP_H + dp(26))
            self._clk.color = TEXT_MAIN
        if hasattr(self, "_date_lbl"):
            self._date_lbl.pos = (right - self._date_lbl.width, H - TOP_H + dp(8))
            self._date_lbl.color = TEXT_SUB

        # Tarjetas: se achican para que siempre quede lugar al titulo (nombre + horas jugadas)
        scroll_y = FOOTER_H + DOCK_H + dp(8)
        room = H - TOP_H - TITLE_H - dp(6) - scroll_y
        auto = max(dp(96), min(dp(180), room - dp(36)))   # tamaño actual = mínimo del regulador
        try:
            t = float(_get_app_config().get("tile_scale", 0.0) or 0.0)
        except Exception:
            t = 0.0
        t = max(0.0, min(1.0, t))
        sel = auto + t * (max(TILE_SEL_MAX, auto) - auto)   # tamaño anterior = máximo del regulador
        self._apply_tile_size(sel)
        tile_area_h = sel + dp(36)

        if hasattr(self, "scroll"):
            self.scroll.size = (W, tile_area_h)
            self.scroll.pos = (0, scroll_y)

        if hasattr(self, "_sel_title"):
            self._sel_title.size = (W - dp(128), TITLE_H)
            self._sel_title.pos = (dp(64), scroll_y + tile_area_h + dp(2))
            self._sel_title.color = SEL_CYAN

        if self._dicons:
            n = len(self._dicons)
            gap = dp(76)
            x0 = W / 2 - (n - 1) * gap / 2
            dock_y = FOOTER_H + dp(14)
            for i, ic in enumerate(self._dicons):
                ic.pos = (x0 + i * gap - ic.width / 2, dock_y)
            self._update_dock_tooltip()

        if hasattr(self, "_footer_line"):
            self._footer_line.canvas.clear()
            with self._footer_line.canvas:
                Color(*DIVIDER)
                Line(points=[dp(24), FOOTER_H, W - dp(24), FOOTER_H], width=dp(1.2))

        if hasattr(self, "_con_icon"):
            self._con_icon.pos = (dp(32), dp(11))
            self._redraw_console_icon()

        if hasattr(self, "_hints"):
            self._hints.pos = (W - dp(672), dp(8))
            self._hints.text_size = self._hints.size
            self._hints.color = TEXT_MAIN

    def _apply_tile_size(self, sel):
        if abs(GameTile.SEL_SIZE - sel) < 0.5:
            return
        GameTile.SEL_SIZE = sel
        GameTile.BASE_SIZE = sel * 0.92
        for t in self._gtiles:
            s = GameTile.SEL_SIZE if t.selected else GameTile.BASE_SIZE
            t.size = (s, s)

    def apply_tile_scale(self):
        """Se llama desde Ajustes cuando se mueve el regulador de tamaño de tarjetas."""
        self._reflow()
        self._update_games()

    def _redraw_bat(self):
        self._bat_w.canvas.clear()
        pct, charging = get_battery_info()
        with self._bat_w.canvas:
            Color(*TEXT_MAIN)
            Line(rounded_rectangle=[self._bat_w.x, self._bat_w.y + dp(2),
                                    dp(24), dp(13), dp(2)], width=dp(1.5))
            Rectangle(pos=(self._bat_w.x + dp(24), self._bat_w.y + dp(5.5)), size=(dp(3), dp(6)))
            Color(0.15, 0.78, 0.25, 1) if not charging else Color(0.10, 0.60, 0.95, 1)
            fill_w = max(dp(2), dp(19) * (pct / 100.0))
            RoundedRectangle(pos=(self._bat_w.x + dp(2.5), self._bat_w.y + dp(4.5)),
                             size=(fill_w, dp(8)), radius=[dp(1)])

    def _redraw_console_icon(self):
        self._con_icon.canvas.clear()
        x, y = self._con_icon.pos
        with self._con_icon.canvas:
            Color(*TEXT_MAIN)
            RoundedRectangle(pos=(x, y), size=(dp(7), dp(20)), radius=[dp(3), 0, 0, dp(3)])
            Line(rectangle=[x + dp(9), y + dp(1), dp(16), dp(18)], width=dp(1.3))
            RoundedRectangle(pos=(x + dp(27), y), size=(dp(7), dp(20)), radius=[0, dp(3), dp(3), 0])

    def _build_topbar(self, root, W, H):
        self._weather_txt = ""

        self._clk = Label(
            text="00:00",
            font_size=dp(20),
            bold=True,
            color=TEXT_MAIN,
            size_hint=(None, None),
            size=(dp(84), dp(26)),
            halign="right",
            valign="middle"
        )
        self._clk.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self._clk)

        self._bat_w = Widget(size_hint=(None, None), size=(dp(30), dp(18)))
        self._redraw_bat()
        root.add_widget(self._bat_w)

        self._date_lbl = Label(
            text="",
            font_size=dp(12),
            color=TEXT_SUB,
            size_hint=(None, None),
            size=(dp(260), dp(18)),
            halign="right",
            valign="middle"
        )
        self._date_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self._date_lbl)

        Clock.schedule_interval(self._tick, 1)
        Clock.schedule_interval(lambda dt: self._redraw_bat(), 30)

        fetch_weather_data(self._update_weather_text)
        Clock.schedule_interval(lambda dt: fetch_weather_data(self._update_weather_text), 900)
        self._tick(0)

    def _update_weather_text(self, text):
        # Solo el número: los emojis del clima no se dibujan bien con la fuente de Kivy.
        m = re.search(r"(-?\d+)\s*°", text or "")
        self._weather_txt = f"{m.group(1)}°C" if m else ""
        self._tick(0)

    def _tick(self, dt):
        now = datetime.datetime.now()
        self._clk.text = now.strftime("%H:%M")

        days = ["Lun.", "Mar.", "Mié.", "Jue.", "Vie.", "Sáb.", "Dom."]
        months = ["ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sep.", "oct.", "nov.", "dic."]
        parts = [f"{days[now.weekday()]} {now.day} {months[now.month - 1]}"]
        if self._weather_txt:
            parts.append(self._weather_txt)
        self._date_lbl.text = "  ·  ".join(parts)

    def _build_dock(self, root, W, H):
        for d in DOCK:
            ic = DockIcon(data=d)
            ic.bind(on_press=lambda ico=ic: self._dock_press(ico))
            self._dicons.append(ic)
            root.add_widget(ic)

    def _update_games(self):
        for i, t in enumerate(self._gtiles):
            t.selected = (i == self.game_sel) and (self._focus == "games")

        if self._gtiles and self._focus == "games":
            gdata = self._gtiles[self.game_sel].data
            ttxt = gdata.get("name", "")
            ms = (_get_app_config().get("playtime_ms") or {}).get(_stat_key(gdata), 0)
            if not IS_PC and ms >= 60000:
                ttxt += f"   -   {format_playtime(ms)} jugados"
            self._sel_title.text = ttxt
            self._sel_title.opacity = 1
        else:
            self._sel_title.opacity = 0

        tile_w = GameTile.BASE_SIZE + dp(18)
        total  = len(self._gtiles) * tile_w + dp(128)
        vis    = self.scroll.width
        if total > vis and len(self._gtiles) > 1:
            target = max(0.0, self.game_sel * tile_w - vis * 0.30)
            sv = min(max(target / (total - vis), 0.0), 1.0)
            Animation(scroll_x=sv, duration=0.16, t="out_quad").start(self.scroll)

    def _update_dock(self):
        for i, ic in enumerate(self._dicons):
            ic.selected = (i == self.dock_sel) and (self._focus == "dock")
        self._update_dock_tooltip()

    def _update_dock_tooltip(self):
        if not hasattr(self, "_dock_tooltip") or not self._dicons:
            return
        if self._focus == "dock":
            ic = self._dicons[self.dock_sel]
            self._dock_tooltip.text = ic.data.get("name", "")
            self._dock_tooltip.center_x = ic.center_x
            self._dock_tooltip.y = ic.top + dp(6)
            self._dock_tooltip.opacity = 1
        else:
            self._dock_tooltip.opacity = 0

    # ── toque largo en una tarjeta = cambiar el nombre del juego ───────────
    def _tile_down(self, tile):
        self._lp_cancel()
        self._lp_fired = False
        if tile.data.get("action"):
            return
        self._lp_ev = Clock.schedule_once(lambda dt: self._tile_long(tile), 0.65)

    def _tile_long(self, tile):
        self._lp_ev = None
        self._lp_fired = True
        if tile in self._gtiles:
            self.game_sel = self._gtiles.index(tile)
        self._focus = "games"
        self._update_games()
        self._update_dock()
        open_rename_dialog(self, tile.data)

    def _tile_up(self, tile):
        self._lp_cancel()
        if getattr(self, "_lp_fired", False):
            self._lp_fired = False
            return
        self._game_press(tile)

    def _lp_cancel(self):
        ev = getattr(self, "_lp_ev", None)
        if ev is not None:
            ev.cancel()
            self._lp_ev = None

    def _rename_selected(self):
        if self._focus == "games" and self._gtiles:
            open_rename_dialog(self, self._gtiles[self.game_sel].data)

    def _game_press(self, tile):
        play_sound("Run Title.wav")
        self.game_sel = self._gtiles.index(tile)
        self._focus = "games"
        self._update_games()
        self._update_dock()
        launch(tile.data)

    def _dock_press(self, icon):
        action = icon.data.get("action")
        if action == "quit":
            play_sound("Turn Off.wav")
            Clock.schedule_once(lambda dt: launch(icon.data), 0.5)
            return
        elif action == "controller_test":
            play_sound("Controller.wav")
        else:
            play_sound("Enter & Back.wav")

        self.dock_sel = self._dicons.index(icon)
        self._focus = "dock"
        self._update_games()
        self._update_dock()
        launch(icon.data)

    def _nav_left(self):
        play_sound("moverse entre tarjetas.wav")
        if self._focus == "games" and self._gtiles:
            self.game_sel = max(self.game_sel - 1, 0)
            self._update_games()
        elif self._focus == "dock":
            self.dock_sel = max(self.dock_sel - 1, 0)
            self._update_dock()

    def _nav_right(self):
        play_sound("moverse entre tarjetas.wav")
        if self._focus == "games" and self._gtiles:
            self.game_sel = min(self.game_sel + 1, len(self._gtiles) - 1)
            self._update_games()
        elif self._focus == "dock":
            self.dock_sel = min(self.dock_sel + 1, len(self._dicons) - 1)
            self._update_dock()

    def _nav_down(self):
        play_sound("moverse entre tarjetas.wav")
        if self._focus == "games":
            self._focus = "dock"
            self._update_games()
            self._update_dock()

    def _nav_up(self):
        play_sound("moverse entre tarjetas.wav")
        if self._focus == "dock":
            self._focus = "games"
            self._update_games()
            self._update_dock()

    def _refresh_hints(self):
        if not hasattr(self, "_hints"):
            return
        if get_running_game():
            self._hints.text = "(Y) Importar    (X) Renombrar    (A) Iniciar    (START) Cerrar juego"
        else:
            self._hints.text = "(Y) Importar Apps    (X) Renombrar    (A) Iniciar"

    def _activate_selected(self):
        if self._focus == "games" and self._gtiles:
            launch(self._gtiles[self.game_sel].data)
        elif self._focus == "dock" and self._dicons:
            launch(self._dicons[self.dock_sel].data)

    def _key(self, window, key, scancode, codepoint, modifier):
        if text_modal_open():
            return False
        if self.manager and self.manager.current != "home":
            return False

        if self._dlg is not None:
            if key in (276, ord('a'), 1073741930):
                self._dlg_move(-1)
            elif key in (275, ord('d'), 1073741931):
                self._dlg_move(+1)
            elif key in (13, ord('z'), ord(' '), 1073741925):
                self._dlg_confirm()
            elif key in (27, 1073741924, 1073741944):
                self._close_dialog()
            return True

        if key in (1073741944, ord('p')):
            self._open_close_dialog()
        elif key in (275, ord('d'), 1073741931):
            self._nav_right()
        elif key in (276, ord('a'), 1073741930):
            self._nav_left()
        elif key in (274, ord('s'), 1073741929):
            self._nav_down()
        elif key in (273, ord('w'), 1073741928):
            self._nav_up()
        elif key in (13, ord('z'), ord(' '), 1073741925):
            self._activate_selected()
        elif key in (ord('y'), 1073741921):
            launch({"action": "import_apps"})
        elif key == ord('x'):
            self._rename_selected()
        elif key in (ord('q'), 1073741939):
            if self._focus == "games" and self._gtiles:
                self.game_sel = max(self.game_sel - 3, 0)
                self._update_games()
        elif key in (ord('e'), 1073741940):
            if self._focus == "games" and self._gtiles:
                self.game_sel = min(self.game_sel + 3, len(self._gtiles) - 1)
                self._update_games()
        elif key in (27, 1073741924):
            if self._focus == "dock":
                self._nav_up()
        else:
            return False
        return True

    def _joy_down(self, window, stickid, buttonid):
        if text_modal_open():
            return
        buttonid = joy_canon(buttonid)
        if self.manager and self.manager.current != "home":
            return
        if self._dlg is not None:
            if buttonid == 0:
                self._dlg_confirm()
            elif buttonid in (1, 9):
                self._close_dialog()
            elif buttonid in (13, 4):
                self._dlg_move(-1)
            elif buttonid in (14, 5):
                self._dlg_move(+1)
            return
        if buttonid == 9:
            self._open_close_dialog()
        elif buttonid == 0:
            self._activate_selected()
        elif buttonid == 1:
            self._nav_up()
        elif buttonid == 3:
            launch({"action": "import_apps"})
        elif buttonid == 2:
            self._rename_selected()
        elif buttonid == 4:
            if self._focus == "games" and self._gtiles:
                self.game_sel = max(self.game_sel - 3, 0)
                self._update_games()
        elif buttonid == 5:
            if self._focus == "games" and self._gtiles:
                self.game_sel = min(self.game_sel + 3, len(self._gtiles) - 1)
                self._update_games()
        elif buttonid == 11:
            self._nav_up()
        elif buttonid == 12:
            self._nav_down()
        elif buttonid == 13:
            self._nav_left()
        elif buttonid == 14:
            self._nav_right()

    def _joy_hat(self, window, stickid, hatid, value):
        if text_modal_open():
            return
        if self.manager and self.manager.current != "home":
            return
        x, y = value
        if self._dlg is not None:
            if x < 0:
                self._dlg_move(-1)
            elif x > 0:
                self._dlg_move(+1)
            return
        if x < 0:
            self._nav_left()
        elif x > 0:
            self._nav_right()
        if y > 0:
            self._nav_up()
        elif y < 0:
            self._nav_down()

    def _joy_axis(self, window, stickid, axisid, value):
        if text_modal_open():
            return
        if self.manager and self.manager.current != "home":
            return
        norm = value / 32768.0 if abs(value) > 1.5 else float(value)
        if abs(norm) < 0.55:
            return

        now = Clock.get_time()
        if now - self._stick_cooldown < 0.18:
            return
        self._stick_cooldown = now

        if self._dlg is not None:
            if axisid == 0:
                self._dlg_move(-1 if norm < 0 else +1)
            return

        if axisid == 0:
            if norm < 0:
                self._nav_left()
            else:
                self._nav_right()
        elif axisid == 1:
            if norm < 0:
                self._nav_up()
            else:
                self._nav_down()

    def on_enter(self):
        play_sound("Home.wav")
        self.reload_games()
        self.refresh_playtime()
        self._close_dialog()
        self._refresh_hints()
        self.opacity = 0
        Animation(opacity=1, duration=0.35).start(self)

    def apply_theme(self):
        try:
            self._bg_col.rgba = BG
        except Exception:
            pass
        for t in self._gtiles:
            t._redraw()
        for ic in self._dicons:
            ic._redraw()
        self._reflow()


# ─────────────────────────────────────────────────────────────────────────────
# TEMA XMB (estilo PS3 / PSP): barra de categorias horizontal + lista vertical
# ─────────────────────────────────────────────────────────────────────────────

XMB_PALETTES = {
    # nombre: (arriba, abajo)  ->  degradado vertical del fondo
    "blue":   ("#06163f", "#2f86e0"),
    "orange": ("#3a1405", "#f0902a"),
    "green":  ("#05301a", "#5fd070"),
    "purple": ("#1c0b40", "#9a6fe8"),
    "red":    ("#3a0610", "#e0485e"),
    "gray":   ("#14161b", "#8e97a6"),
}
# Colores "segun el mes" (aproximados, inspirados en la XMB original)
XMB_MONTH_COLORS = ["gray", "orange", "green", "red", "green", "blue",
                    "orange", "orange", "purple", "orange", "gray", "red"]
XMB_COLOR_NAMES = [("auto", "Auto (según el mes)"), ("blue", "Azul"), ("orange", "Naranja"),
                   ("green", "Verde"), ("purple", "Violeta"), ("red", "Rojo"), ("gray", "Gris")]

XMB_STYLES = {
    # cat_y / sel_y: posicion vertical (fraccion del alto, desde arriba); cat_x: x del icono elegido (fraccion del ancho)
    "ps3": dict(cat_y=0.27, sel_y=0.575, cat_x=0.20, cat_gap=0.27, item_gap=0.108, sel_gap=0.150,
                cat_icon=0.165, item_icon=0.150, label_dy=0.135),
    "psp": dict(cat_y=0.25, sel_y=0.545, cat_x=0.24, cat_gap=0.23, item_gap=0.104, sel_gap=0.142,
                cat_icon=0.140, item_icon=0.135, label_dy=0.118),
}

_XMB_TEX = {}


def xmb_active_palette():
    cfg = _get_app_config()
    key = cfg.get("xmb_color", "auto")
    if key == "auto" or key not in XMB_PALETTES:
        key = XMB_MONTH_COLORS[datetime.datetime.now().month - 1]
    top, bottom = XMB_PALETTES[key]
    return get_color_from_hex(top), get_color_from_hex(bottom)


def _xmb_gradient_texture(top, bottom, n=96):
    """Textura 1xN vertical: la fila 0 es la de ABAJO (convencion de Kivy)."""
    from kivy.graphics.texture import Texture
    tex = Texture.create(size=(1, n), colorfmt="rgba")
    buf = bytearray()
    for i in range(n):
        t = i / float(n - 1)        # 0 = abajo, 1 = arriba
        k = t ** 0.9
        r = bottom[0] + (top[0] - bottom[0]) * k
        g = bottom[1] + (top[1] - bottom[1]) * k
        b = bottom[2] + (top[2] - bottom[2]) * k
        buf += bytes((int(r * 255), int(g * 255), int(b * 255), 255))
    tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
    tex.mag_filter = "linear"
    return tex


def _xmb_ribbon_texture():
    if "ribbon" in _XMB_TEX:
        return _XMB_TEX["ribbon"]
    from kivy.graphics.texture import Texture
    n = 64
    tex = Texture.create(size=(1, n), colorfmt="rgba")
    buf = bytearray()
    for i in range(n):
        v = i / float(n - 1)
        a = math.sin(math.pi * v) ** 2.2
        buf += bytes((255, 255, 255, int(a * 255)))
    tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
    tex.mag_filter = "linear"
    tex.min_filter = "linear"
    _XMB_TEX["ribbon"] = tex
    return tex


def _xmb_glow_texture():
    if "glow" in _XMB_TEX:
        return _XMB_TEX["glow"]
    from kivy.graphics.texture import Texture
    n = 64
    tex = Texture.create(size=(n, n), colorfmt="rgba")
    buf = bytearray()
    c = (n - 1) / 2.0
    for y in range(n):
        for x in range(n):
            d = math.hypot(x - c, y - c) / c
            a = max(0.0, 1.0 - d) ** 2.0
            buf += bytes((255, 255, 255, int(a * 255)))
    tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
    tex.mag_filter = "linear"
    _XMB_TEX["glow"] = tex
    return tex


def _xmb_shade_texture():
    """Degradado negro vertical (alfa 0 abajo -> 1 arriba) para oscurecer bordes sobre la imagen de fondo."""
    if "shade" in _XMB_TEX:
        return _XMB_TEX["shade"]
    from kivy.graphics.texture import Texture
    n = 32
    tex = Texture.create(size=(1, n), colorfmt="rgba")
    buf = bytearray()
    for i in range(n):
        t = i / float(n - 1)
        buf += bytes((0, 0, 0, int(255 * (t ** 1.6))))
    tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
    tex.mag_filter = "linear"
    _XMB_TEX["shade"] = tex
    return tex


def _xmb_bg_texture():
    """Imagen de fondo personalizada (solo modo XMB)."""
    cfg = _get_app_config()
    path = cfg.get("xmb_bg") or ""
    if not path or not os.path.exists(path):
        return None
    key = ("bg", path, os.path.getmtime(path))
    if key in _XMB_TEX:
        return _XMB_TEX[key]
    try:
        tex = CoreImage(path).texture
        for k in [k for k in _XMB_TEX if isinstance(k, tuple) and k[0] == "bg"]:
            _XMB_TEX.pop(k, None)
        _XMB_TEX[key] = tex
        return tex
    except Exception as e:
        print(f"Error cargando fondo XMB: {e}")
        return None


def _xmb_stroke(group, pts, w, a=1.0, close=False):
    """Trazo blanco con un halo suave detras (look 'brillante' de la XMB)."""
    group.add(Color(1, 1, 1, 0.10 * a))
    group.add(Line(points=pts, width=w * 2.3, close=close, cap="round", joint="round"))
    group.add(Color(1, 1, 1, 0.95 * a))
    group.add(Line(points=pts, width=w, close=close, cap="round", joint="round"))


def _xmb_stroke_circle(group, cx, cy, r, w, a=1.0, a0=None, a1=None):
    args = (cx, cy, r) if a0 is None else (cx, cy, r, a0, a1)
    group.add(Color(1, 1, 1, 0.10 * a))
    group.add(Line(circle=args, width=w * 2.3, cap="round"))
    group.add(Color(1, 1, 1, 0.95 * a))
    group.add(Line(circle=args, width=w, cap="round"))


def _xmb_rrect_pts(x, y, w, h, r, n=5):
    """Contorno de rectangulo redondeado como lista de puntos (para _xmb_stroke)."""
    pts = []
    corners = [(x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)]
    for cx, cy, a0 in corners:
        for i in range(n + 1):
            a = math.radians(a0 + 90.0 * i / n)
            pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return pts


def xmb_draw_glyph(group, kind, cx, cy, s):
    """Dibuja un glifo de la XMB (trazos blancos con brillo) centrado en (cx, cy), tamano s."""
    w = max(1.5, s * 0.046)
    if kind == "gear":
        pts = []
        R, r = s * 0.44, s * 0.34
        for i in range(8):
            a = i * 45.0
            for da, rad in ((-17, r), (-9, R), (9, R), (17, r)):
                t = math.radians(a + da)
                pts += [cx + rad * math.cos(t), cy + rad * math.sin(t)]
        _xmb_stroke(group, pts, w, close=True)
        _xmb_stroke_circle(group, cx, cy, s * 0.15, w)
    elif kind == "game":
        bw, bh = s * 0.92, s * 0.50
        x, y = cx - bw / 2, cy - bh / 2 - s * 0.02
        pts = _xmb_rrect_pts(x, y, bw, bh, s * 0.20)
        _xmb_stroke(group, pts, w, close=True)
        d = s * 0.075
        lx, ly = cx - bw * 0.27, cy - s * 0.02
        _xmb_stroke(group, [lx - d * 1.7, ly, lx + d * 1.7, ly], w)
        _xmb_stroke(group, [lx, ly - d * 1.7, lx, ly + d * 1.7], w)
        _xmb_stroke_circle(group, cx + bw * 0.20, cy - s * 0.01 + d, d * 0.9, w * 0.8)
        _xmb_stroke_circle(group, cx + bw * 0.31, cy - s * 0.01 - d * 0.9, d * 0.9, w * 0.8)
    elif kind == "wifi":
        oy = cy - s * 0.26
        for rr in (0.20, 0.36, 0.52):
            _xmb_stroke_circle(group, cx, oy, s * rr, w, a0=-48, a1=48)
        group.add(Color(1, 1, 1, 0.95))
        group.add(Ellipse(pos=(cx - s * 0.04, oy - s * 0.04), size=(s * 0.08, s * 0.08)))
    elif kind == "photo":
        bw, bh = s * 0.86, s * 0.62
        x, y = cx - bw / 2, cy - bh / 2
        _xmb_stroke(group, _xmb_rrect_pts(x, y, bw, bh, s * 0.07), w, close=True)
        _xmb_stroke(group, [x + bw * 0.08, y + bh * 0.14, x + bw * 0.38, y + bh * 0.58,
                            x + bw * 0.56, y + bh * 0.34, x + bw * 0.70, y + bh * 0.50,
                            x + bw * 0.92, y + bh * 0.14], w)
        _xmb_stroke_circle(group, x + bw * 0.72, y + bh * 0.74, s * 0.06, w * 0.8)
    elif kind == "power":
        _xmb_stroke_circle(group, cx, cy - s * 0.02, s * 0.32, w, a0=28, a1=332)
        _xmb_stroke(group, [cx, cy + s * 0.08, cx, cy + s * 0.46], w)
    elif kind == "display":
        bw, bh = s * 0.88, s * 0.56
        _xmb_stroke(group, _xmb_rrect_pts(cx - bw / 2, cy - bh / 2 + s * 0.08, bw, bh, s * 0.05), w, close=True)
        _xmb_stroke(group, [cx - s * 0.18, cy - bh / 2 + s * 0.02, cx + s * 0.18, cy - bh / 2 + s * 0.02], w)
    elif kind == "sound":
        _xmb_stroke(group, [cx - s * 0.40, cy - s * 0.12, cx - s * 0.22, cy - s * 0.12, cx - s * 0.02, cy - s * 0.32,
                            cx - s * 0.02, cy + s * 0.32, cx - s * 0.22, cy + s * 0.12, cx - s * 0.40, cy + s * 0.12], w, close=True)
        _xmb_stroke_circle(group, cx - s * 0.02, cy, s * 0.26, w, a0=52, a1=128)
        _xmb_stroke_circle(group, cx - s * 0.02, cy, s * 0.42, w, a0=52, a1=128)
    elif kind == "bluetooth":
        _xmb_stroke(group, [cx - s * 0.24, cy + s * 0.20, cx + s * 0.24, cy - s * 0.20, cx, cy - s * 0.42,
                            cx, cy + s * 0.42, cx + s * 0.24, cy + s * 0.20, cx - s * 0.24, cy - s * 0.20], w)
    elif kind == "info":
        _xmb_stroke_circle(group, cx, cy, s * 0.40, w)
        _xmb_stroke(group, [cx, cy - s * 0.18, cx, cy + s * 0.06], w)
        group.add(Color(1, 1, 1, 0.95))
        group.add(Ellipse(pos=(cx - s * 0.035, cy + s * 0.15), size=(s * 0.07, s * 0.07)))
    elif kind == "import":
        _xmb_stroke(group, [cx, cy + s * 0.34, cx, cy - s * 0.12], w)
        _xmb_stroke(group, [cx - s * 0.2, cy + s * 0.08, cx, cy - s * 0.14, cx + s * 0.2, cy + s * 0.08], w)
        _xmb_stroke(group, [cx - s * 0.36, cy - s * 0.10, cx - s * 0.36, cy - s * 0.34,
                            cx + s * 0.36, cy - s * 0.34, cx + s * 0.36, cy - s * 0.10], w)
    elif kind == "store":
        _xmb_stroke(group, [cx - s * 0.34, cy + s * 0.16, cx + s * 0.34, cy + s * 0.16,
                            cx + s * 0.28, cy - s * 0.36, cx - s * 0.28, cy - s * 0.36], w, close=True)
        _xmb_stroke_circle(group, cx, cy + s * 0.16, s * 0.18, w, a0=-90, a1=90)
    elif kind == "news":
        _xmb_stroke(group, _xmb_rrect_pts(cx - s * 0.40, cy - s * 0.36, s * 0.80, s * 0.72, s * 0.05), w, close=True)
        for k, yy in enumerate((0.18, 0.04, -0.10, -0.24)):
            xe = 0.22 if k < 1 else 0.24
            _xmb_stroke(group, [cx - s * 0.26, cy + s * yy, cx + s * xe, cy + s * yy], w * 0.8)
    elif kind == "profile":
        _xmb_stroke_circle(group, cx, cy + s * 0.16, s * 0.17, w)
        _xmb_stroke(group, [cx - s * 0.34, cy - s * 0.36, cx - s * 0.30, cy - s * 0.14, cx - s * 0.12, cy - s * 0.05,
                            cx + s * 0.12, cy - s * 0.05, cx + s * 0.30, cy - s * 0.14, cx + s * 0.34, cy - s * 0.36], w)
    elif kind == "pad":
        xmb_draw_glyph(group, "game", cx, cy, s)
    elif kind == "theme":
        _xmb_stroke(group, _xmb_rrect_pts(cx - s * 0.40, cy - s * 0.30, s * 0.80, s * 0.60, s * 0.08), w, close=True)
        _xmb_stroke(group, [cx - s * 0.40, cy + s * 0.04, cx + s * 0.40, cy + s * 0.04], w * 0.8)
    else:  # "app": cuadricula 2x2
        for i in range(2):
            for j in range(2):
                x = cx - s * 0.38 + i * s * 0.40
                y = cy - s * 0.38 + j * s * 0.40
                _xmb_stroke(group, _xmb_rrect_pts(x, y, s * 0.36, s * 0.36, s * 0.07), w * 0.9, close=True)


class XmbCategory(Widget):
    """Icono de categoria (se dibuja una sola vez a tamano 'elegido' y se escala)."""
    scale = NumericProperty(0.62)
    glow = NumericProperty(0.0)

    def __init__(self, kind, size_px, **kwargs):
        super().__init__(**kwargs)
        self.kind = kind
        self.size_hint = (None, None)
        self.size = (size_px, size_px)
        with self.canvas.before:
            PushMatrix()
            self._sc = Scale(self.scale, self.scale, 1, origin=self.center)
            self._glow_col = Color(1, 1, 1, 0)
            self._glow_rect = Rectangle(texture=_xmb_glow_texture(), pos=self.pos, size=self.size)
        self._grp = InstructionGroup()
        self.canvas.add(self._grp)
        with self.canvas.after:
            PopMatrix()
        self.bind(pos=self._sync, size=self._sync, scale=self._sync, glow=self._sync)
        self._draw()
        self._sync()

    def _draw(self):
        self._grp.clear()
        xmb_draw_glyph(self._grp, self.kind, self.center_x, self.center_y, self.width * 0.80)

    def _sync(self, *a):
        self._sc.origin = self.center
        self._sc.x = self._sc.y = self.scale
        g = self.width * 1.9
        self._glow_rect.size = (g, g)
        self._glow_rect.pos = (self.center_x - g / 2, self.center_y - g / 2)
        self._glow_col.a = 0.30 * self.glow
        self._grp.clear()
        xmb_draw_glyph(self._grp, self.kind, self.center_x, self.center_y, self.width * 0.80)


class XmbItem(Widget):
    """Fila de la lista vertical: icono + titulo + subtitulo. Escala alrededor del centro del icono."""
    scale = NumericProperty(0.72)
    sub_a = NumericProperty(0.0)

    def __init__(self, data, size_px, title_px, sub_px, **kwargs):
        super().__init__(**kwargs)
        self.data = data
        self.size_hint = (None, None)
        self.size = (size_px, size_px)
        self._loaded = False
        with self.canvas.before:
            PushMatrix()
            self._sc = Scale(self.scale, self.scale, 1, origin=self.center)
        self._grp = InstructionGroup()
        self.canvas.add(self._grp)
        with self.canvas.after:
            PopMatrix()

        self.lbl = Label(text=data.get("name", ""), font_size=title_px, color=(1, 1, 1, 1),
                         halign="left", valign="middle", size_hint=(None, None), shorten=True,
                         shorten_from="right")
        self.sub = Label(text=data.get("sub", ""), font_size=sub_px, color=(1, 1, 1, 0.80),
                         halign="left", valign="middle", size_hint=(None, None), shorten=True,
                         shorten_from="right")
        self._max_w = Window.width * 0.62
        for l in (self.lbl, self.sub):
            l.texture_update()
        self.add_widget(self.lbl)
        self.add_widget(self.sub)
        self.bind(pos=self._sync, scale=self._sync, sub_a=self._sync)
        self._sync()

    def set_sub(self, text):
        self.sub.text = text
        self.sub.texture_update()
        self._sync()

    def load_icon(self):
        if self._loaded:
            return
        self._loaded = True
        self._draw_icon()

    def _draw_icon(self):
        self._grp.clear()
        d = self.data
        s = self.width
        cx, cy = self.center_x, self.center_y
        g = self._grp
        native = None
        if d.get("pkg") and not is_pc_mode():
            native = _android_package_texture(d["pkg"])
        if native is not None or (not d.get("xmb_glyph") and (d.get("pkg") or d.get("icon"))):
            # icono real de la app (Android) o icono vectorial del proyecto
            tmp = Widget()
            draw_icon_on(tmp.canvas, d.get("icon", "android_app"), cx, cy, s * 0.92, pkg=d.get("pkg"))
            g.add(Color(0, 0, 0, 0.28))
            g.add(RoundedRectangle(pos=(cx - s * 0.46 + s * 0.02, cy - s * 0.46 - s * 0.04),
                                   size=(s * 0.92, s * 0.92), radius=[dp(8)]))
            g.add(tmp.canvas)
        else:
            g.add(Color(1, 1, 1, 0.10))
            g.add(RoundedRectangle(pos=(cx - s * 0.46, cy - s * 0.46), size=(s * 0.92, s * 0.92), radius=[s * 0.14]))
            g.add(Color(1, 1, 1, 0.55))
            g.add(Line(rounded_rectangle=(cx - s * 0.46, cy - s * 0.46, s * 0.92, s * 0.92, s * 0.14), width=max(1.0, s * 0.02)))
            xmb_draw_glyph(g, d.get("xmb_glyph", "app"), cx, cy, s * 0.62)

    def _sync(self, *a):
        self._sc.origin = self.center
        self._sc.x = self._sc.y = self.scale
        gap = self.width * 0.20
        x = self.right + gap
        w = max(dp(40), min(self._max_w, Window.width - x - dp(24)))
        self.lbl.texture_update()
        th = self.lbl.texture_size[1] or self.height * 0.4
        self.lbl.size = (w, th * 1.15)
        self.lbl.text_size = (w, None)
        self.sub.size = (w, (self.sub.texture_size[1] or self.height * 0.3) * 1.15)
        self.sub.text_size = (w, None)
        has_sub = bool(self.sub.text)
        if has_sub:
            self.lbl.pos = (x, self.center_y + self.lbl.height * 0.02)
            self.sub.pos = (x, self.center_y - self.sub.height * 1.0)
        else:
            self.lbl.pos = (x, self.center_y - self.lbl.height / 2)
        self.sub.opacity = self.sub_a if has_sub else 0
        if self._loaded:
            self._draw_icon()


class XmbScreen(CloseGameDialogMixin, Screen):
    """Pantalla principal en modo XMB."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._root = None
        self._dlg = None
        self._dlg_sel = 1
        self._dlg_btns = []
        self._cats = []
        self._cat_widgets = []
        self._items = []
        self._cs = 2           # categoria elegida (por defecto "Juegos")
        self._sel = {}         # indice elegido por categoria
        self._stick_cooldown = 0.0
        self._wave_ev = None
        self._t = 0.0
        self._built_size = None
        self._clock_txt = ""
        self._build()
        Window.bind(on_key_down=self._key)
        Window.bind(on_joy_button_down=self._joy_down, on_joy_hat=self._joy_hat, on_joy_axis=self._joy_axis)
        Window.bind(size=lambda *a: self._on_resize())

    # ── construccion ─────────────────────────────────────────────────────
    def _style(self):
        return XMB_STYLES.get(_get_app_config().get("xmb_style", "ps3"), XMB_STYLES["ps3"])

    def _build(self):
        self._root = FloatLayout()
        self.add_widget(self._root)
        self._bg = Widget(size_hint=(1, 1))
        self._root.add_widget(self._bg)
        self._setup_background()

        self._layer = FloatLayout(size_hint=(1, 1))
        self._root.add_widget(self._layer)

        self._cat_label = Label(text="", font_size=dp(18), color=(1, 1, 1, 1), size_hint=(None, None),
                                halign="center", valign="middle")
        self._layer.add_widget(self._cat_label)

        self._clock = Label(text="", font_size=dp(16), color=(1, 1, 1, 0.95), size_hint=(None, None),
                            halign="right", valign="middle")
        self._clock.bind(texture_size=lambda inst, val: setattr(inst, "size", val))
        self._layer.add_widget(self._clock)
        self._bat = Widget(size_hint=(None, None))
        self._layer.add_widget(self._bat)

        self._hints = Label(text="", font_size=dp(12), color=(1, 1, 1, 0.75), size_hint=(None, None),
                            halign="right", valign="middle")
        self._hints.bind(texture_size=lambda inst, val: setattr(inst, "size", val))
        self._layer.add_widget(self._hints)

        self._rebuild_categories()

    def _setup_background(self):
        self._bg.canvas.clear()
        top, bottom = xmb_active_palette()
        self._grad_tex = _xmb_gradient_texture(top, bottom)
        bgtex = _xmb_bg_texture()
        with self._bg.canvas:
            Color(1, 1, 1, 1)
            self._grad_rect = Rectangle(texture=self._grad_tex, pos=(0, 0), size=Window.size)
            self._img_rect = None
            self._ribbons = []
            if bgtex is not None:
                self._img_rect = Rectangle(texture=bgtex, pos=(0, 0), size=Window.size)
                # velo oscuro para que se lea el texto sobre cualquier imagen
                Color(0, 0, 0, 0.16)
                self._shade_all = Rectangle(pos=(0, 0), size=Window.size)
                stex = _xmb_shade_texture()
                Color(1, 1, 1, 0.55)
                self._shade_top = Rectangle(texture=stex, pos=(0, Window.height * 0.62), size=(Window.width, Window.height * 0.38))
                # abajo: el mismo degradado invertido (tex_coords con v al reves)
                self._shade_bot = Rectangle(texture=stex, pos=(0, 0), size=(Window.width, Window.height * 0.30),
                                            tex_coords=(0, 1, 1, 1, 1, 0, 0, 0))
            elif _get_app_config().get("xmb_waves", True):
                rtex = _xmb_ribbon_texture()
                wave = (min(1, bottom[0] * 0.55 + 0.55), min(1, bottom[1] * 0.55 + 0.55), min(1, bottom[2] * 0.55 + 0.55))
                specs = [  # base, amp, k1, w1, k2, w2, grosor, alpha
                    (0.30, 0.070, 1.15, 0.33, 2.30, -0.21, 0.22, 0.22),
                    (0.38, 0.090, 0.85, -0.27, 1.90, 0.31, 0.16, 0.18),
                    (0.46, 0.060, 1.55, 0.22, 3.10, -0.35, 0.12, 0.17),
                    (0.55, 0.080, 0.70, -0.18, 1.60, 0.26, 0.18, 0.14),
                    (0.24, 0.050, 1.90, 0.38, 2.70, -0.24, 0.09, 0.20),
                ]
                for sp in specs:
                    Color(wave[0], wave[1], wave[2], sp[7])
                    m = Mesh(vertices=[], indices=[], mode="triangle_strip", texture=rtex)
                    self._ribbons.append((m, sp))
        self._update_ribbons(0.0)
        self._layout_bg()

    def _layout_bg(self):
        W, H = Window.size
        self._grad_rect.size = (W, H)
        self._grad_rect.pos = (0, 0)
        if self._img_rect is not None:
            tex = self._img_rect.texture
            tw, th = tex.size
            sc = max(W / float(tw), H / float(th))
            w, h = tw * sc, th * sc
            self._img_rect.size = (w, h)
            self._img_rect.pos = ((W - w) / 2.0, (H - h) / 2.0)
            self._shade_all.size = (W, H)
            self._shade_top.pos = (0, H * 0.62)
            self._shade_top.size = (W, H * 0.38)
            self._shade_bot.size = (W, H * 0.30)

    def _update_ribbons(self, t):
        if not self._ribbons:
            return
        W, H = Window.size
        n = 26
        x0, x1 = -W * 0.05, W * 1.05
        for m, (base, amp, k1, w1, k2, w2, thick, _a) in self._ribbons:
            verts = []
            for i in range(n + 1):
                f = i / float(n)
                x = x0 + (x1 - x0) * f
                ph = f * 2 * math.pi
                y = (base + amp * math.sin(ph * k1 + t * w1 * 2.0)
                     + amp * 0.55 * math.sin(ph * k2 + t * w2 * 2.0 + 1.3)) * H
                th = thick * H * (0.55 + 0.45 * math.sin(ph * 1.3 + t * 0.45 + base * 9.0))
                verts += [x, y - th / 2, 0, 0, x, y + th / 2, 0, 1]
            m.vertices = verts
            m.indices = list(range(2 * (n + 1)))

    def _anim_bg(self, dt):
        self._t += dt
        self._update_ribbons(self._t)

    def _tick_clock(self, dt=0):
        now = datetime.datetime.now()
        self._clock.text = now.strftime("%d/%m   %H:%M")
        self._pos_top_right()

    def _pos_top_right(self):
        W, H = Window.size
        self._clock.font_size = H * 0.034
        self._clock.texture_update()
        self._clock.size = self._clock.texture_size
        cy = H - H * 0.075
        self._clock.pos = (W - self._clock.width - H * 0.05, cy - self._clock.height / 2)
        pct, charging = get_battery_info()
        bw, bh = H * 0.050, H * 0.024
        bx = self._clock.x - bw - H * 0.035
        by = cy - bh / 2
        self._bat.pos = (bx, by)
        self._bat.size = (bw, bh)
        self._bat.canvas.clear()
        with self._bat.canvas:
            Color(1, 1, 1, 0.95)
            Line(rectangle=(bx, by, bw, bh), width=max(1.0, H * 0.0025))
            Rectangle(pos=(bx + bw, by + bh * 0.3), size=(H * 0.006, bh * 0.4))
            fill = max(0.05, min(1.0, pct / 100.0))
            if pct <= 15 and not charging:
                Color(1, 0.3, 0.3, 1)
            Rectangle(pos=(bx + bw * 0.08, by + bh * 0.16), size=((bw * 0.84) * fill, bh * 0.68))

    # ── contenido (categorias e items) ───────────────────────────────────
    def _build_categories(self):
        def settings_item(name, sub, glyph, key):
            return {"name": name, "sub": sub, "xmb_glyph": glyph, "fn": lambda k=key: self._open_settings(k)}

        def sys_pkg(name, sub, glyph, pkg, icon):
            return {"name": name, "sub": sub, "xmb_glyph": glyph, "pkg": pkg if not is_pc_mode() else None,
                    "fn": lambda p=pkg: self._launch_pkg(p, name)}

        cats = [
            {"id": "settings", "name": "Ajustes", "glyph": "gear", "items": [
                settings_item("Pantalla y tema", "Brillo, tema del launcher y fondo XMB", "display", "pantalla"),
                settings_item("Sonido y volumen", "Efectos de la interfaz", "sound", "audio"),
                settings_item("Menú flotante", "Overlay sobre los juegos", "theme", "overlay"),
                settings_item("Internet", "Wi-Fi y red", "wifi", "internet"),
                settings_item("Mandos y Bluetooth", "Emparejar y probar mandos", "bluetooth", "bluetooth"),
                settings_item("Sistema y rendimiento", "Modo de ejecución, tiempo de juego", "gear", "sistema"),
                settings_item("Acerca de NXDeck", "Versión y actualizaciones", "info", "acerca"),
            ]},
            {"id": "photo", "name": "Foto", "glyph": "photo", "items": [
                {"name": "Capturas", "sub": "Capturas de pantalla", "xmb_glyph": "photo",
                 "fn": lambda: self._open_screen("captures")},
                sys_pkg("Galería", "Fotos del teléfono", "photo", "com.google.android.apps.photos", "gallery_dock"),
            ]},
            {"id": "game", "name": "Juegos", "glyph": "game", "items": []},
            {"id": "network", "name": "Red", "glyph": "wifi", "items": [
                {"name": "Wi-Fi", "sub": "Ajustes de red inalámbrica", "xmb_glyph": "wifi",
                 "fn": lambda: self._system("wifi")},
                {"name": "Bluetooth", "sub": "Emparejar dispositivos", "xmb_glyph": "bluetooth",
                 "fn": lambda: self._system("bluetooth")},
                {"name": "eShop", "sub": "Ports de PC a Android", "xmb_glyph": "store",
                 "fn": lambda: self._open_screen("eshop")},
            ]},
            {"id": "system", "name": "Sistema", "glyph": "power", "items": [
                {"name": "Perfiles", "sub": "Tu perfil, foto y logros", "xmb_glyph": "profile",
                 "fn": lambda: self._open_screen("profiles")},
                {"name": "Importar apps", "sub": "Elegí qué apps aparecen en Juegos", "xmb_glyph": "import",
                 "fn": lambda: launch({"action": "import_apps"})},
                {"name": "Probar mando", "sub": "Botones y sticks", "xmb_glyph": "pad",
                 "fn": lambda: launch({"action": "controller_test"})},
                {"name": "Tema Switch", "sub": "Volver al launcher clásico", "xmb_glyph": "theme",
                 "fn": lambda: self._switch_theme()},
                {"name": "Salir", "sub": "Cerrar NXDeck", "xmb_glyph": "power",
                 "fn": lambda: launch({"action": "quit"})},
            ]},
        ]
        return cats

    def _game_items(self):
        cfg = _get_app_config()
        imported = cfg.get("imported_apps") or []
        hidden = set(cfg.get("hidden_apps") or [])
        combined, seen = [], set()
        for g in DEFAULT_GAMES:
            key = g.get("pkg") or g.get("name")
            if key in hidden:
                continue
            combined.append(dict(g))
            if g.get("pkg"):
                seen.add(g["pkg"].split("/", 1)[0])
        for imp in imported:
            pkg = imp.get("pkg") or ""
            base = pkg.split("/", 1)[0]
            if pkg in hidden or base in hidden or base in seen:
                continue
            seen.add(base)
            combined.append(dict(imp))
        order = cfg.get("recent_order") or []
        if order:
            rank = {k: i for i, k in enumerate(order)}
            combined.sort(key=lambda g: rank.get(_stat_key(g), 10 ** 6))
        combined = [apply_custom_name(g) for g in pinned_first(combined)]
        ptm = cfg.get("playtime_ms") or {}
        for g in combined:
            ms = ptm.get(_stat_key(g), 0)
            g["sub"] = (f"{format_playtime(ms)} jugados" if (not IS_PC and ms >= 60000) else "")
        combined.append({"name": "Importar apps", "sub": "Elegí qué apps aparecen aquí", "xmb_glyph": "import",
                         "fn": lambda: launch({"action": "import_apps"})})
        return combined

    def _rebuild_categories(self):
        for w in self._cat_widgets:
            self._layer.remove_widget(w)
        self._cat_widgets = []
        self._cats = self._build_categories()
        # los juegos se arman aparte porque cambian (recientes / tiempo jugado)
        for c in self._cats:
            if c["id"] == "game":
                c["items"] = self._game_items()
        H = Window.height
        st = self._style()
        for c in self._cats:
            w = XmbCategory(c["glyph"], H * st["cat_icon"])
            self._layer.add_widget(w)
            self._cat_widgets.append(w)
        self._cs = min(self._cs, len(self._cats) - 1)
        self._built_size = Window.size
        self._rebuild_items(animate=False)
        self._layout_categories(animate=False)

    def reload_games(self, select_first=False):
        """Compatibilidad con HomeScreen: refresca la lista de Juegos."""
        for c in self._cats:
            if c["id"] == "game":
                c["items"] = self._game_items()
                if select_first:
                    self._sel["game"] = 0
        if self._cats and self._cats[self._cs]["id"] == "game":
            self._rebuild_items(animate=False)

    def refresh_subtitles(self):
        self.reload_games()

    def _cur_items(self):
        return self._cats[self._cs]["items"] if self._cats else []

    def _sel_idx(self):
        items = self._cur_items()
        cid = self._cats[self._cs]["id"]
        return max(0, min(self._sel.get(cid, 0), max(0, len(items) - 1)))

    def _rebuild_items(self, animate=True):
        for w in self._items:
            if animate:
                a = Animation(opacity=0, duration=0.12)
                a.bind(on_complete=lambda anim, wid: self._layer.remove_widget(wid))
                a.start(w)
            else:
                self._layer.remove_widget(w)
        self._items = []
        H = Window.height
        st = self._style()
        for it in self._cur_items():
            w = XmbItem(it, H * st["item_icon"], H * 0.052, H * 0.034)
            w.opacity = 0
            self._layer.add_widget(w)
            self._items.append(w)
        self._layout_items(animate=False)
        self._fade_in_items()

    def _fade_in_items(self):
        for w in self._items:
            target = getattr(w, "_target_op", 0.0)
            Animation.cancel_all(w, "opacity")
            Animation(opacity=target, duration=0.22, t="out_quad").start(w)

    # ── posicionamiento ──────────────────────────────────────────────────
    def _layout_categories(self, animate=True):
        W, H = Window.size
        st = self._style()
        x_sel = W * st["cat_x"]
        y = H - H * st["cat_y"]
        gap = H * st["cat_gap"]
        for i, w in enumerate(self._cat_widgets):
            d = i - self._cs
            sel = (d == 0)
            x = x_sel + d * gap
            tx, ty = x - w.width / 2, y - w.height / 2
            vis = 1.0 if abs(d) <= 3 and x > -gap and x < W + gap else 0.0
            op = (1.0 if sel else 0.62) * vis
            sc = 1.0 if sel else 0.66
            gl = 1.0 if sel else 0.0
            Animation.cancel_all(w)
            if animate:
                Animation(x=tx, y=ty, scale=sc, opacity=op, glow=gl, duration=0.20, t="out_cubic").start(w)
            else:
                w.pos = (tx, ty)
                w.scale, w.opacity, w.glow = sc, op, gl
        self._cat_label.text = self._cats[self._cs]["name"] if self._cats else ""
        self._cat_label.font_size = H * 0.045
        self._cat_label.texture_update()
        self._cat_label.size = self._cat_label.texture_size
        self._cat_label.center_x = x_sel
        self._cat_label.center_y = y - H * st["label_dy"]

    def _layout_items(self, animate=True):
        W, H = Window.size
        st = self._style()
        x_sel = W * st["cat_x"]
        sel = self._sel_idx()
        cat_y = H - H * st["cat_y"]
        sel_y = H - H * st["sel_y"]
        gap = H * st["item_gap"]
        sgap = H * st["sel_gap"]
        for i, w in enumerate(self._items):
            d = i - sel
            if d == 0:
                y = sel_y
            elif d > 0:
                y = sel_y - sgap - (d - 1) * gap
            else:
                y = cat_y + H * 0.135 * (-d)
            tx, ty = x_sel - w.width / 2, y - w.height / 2
            sc = 1.0 if d == 0 else 0.68
            ad = abs(d)
            op = 1.0 if d == 0 else (0.88 if ad == 1 else (0.62 if ad == 2 else (0.34 if ad == 3 else 0.0)))
            if d < 0:
                op = min(op, 0.85 if d == -1 else (0.45 if d == -2 else 0.0))
            sa = 1.0 if d == 0 else 0.0
            w._target_op = op
            if ad <= 7:
                w.load_icon()
            Animation.cancel_all(w)
            if animate:
                Animation(x=tx, y=ty, scale=sc, opacity=op, sub_a=sa, duration=0.18, t="out_cubic").start(w)
            else:
                w.pos = (tx, ty)
                w.scale, w.sub_a = sc, sa
                # la opacidad la maneja _fade_in_items al reconstruir

    def _on_resize(self):
        if self.manager and self.manager.current != "xmb" and self._built_size is not None:
            self._built_size = None
            return
        self._layout_bg()
        self._rebuild_categories()
        self._pos_top_right()

    def apply_theme(self):
        """Se llama al cambiar tema/color/fondo/estilo desde Ajustes."""
        self._setup_background()
        self._rebuild_categories()
        self._start_anim()

    # ── acciones ─────────────────────────────────────────────────────────
    def _open_settings(self, key):
        try:
            sm = self.manager
            st = sm.get_screen("settings")
            keys = [k for k, _ in st.CATEGORIES]
            sm.current = "settings"
            if key in keys:
                Clock.schedule_once(lambda dt: st._select_cat_idx(keys.index(key)), 0.05)
        except Exception as e:
            print(f"Error abriendo ajustes: {e}")

    def _system(self, kind):
        app = App.get_running_app()
        if app:
            app.open_system_settings(kind)

    def _open_screen(self, name):
        if self.manager and self.manager.has_screen(name):
            self.manager.current = name

    def _launch_pkg(self, pkg, name):
        if is_pc_mode():
            play_sound("Error.wav")
            return
        launch({"name": name, "pkg": pkg, "icon": "android_app"})

    def _switch_theme(self):
        app = App.get_running_app()
        if not app:
            return
        app.config_data["launcher_theme"] = "switch"
        app.save_config()
        self.manager.current = "home"

    def _activate(self):
        items = self._cur_items()
        if not items:
            return
        data = items[self._sel_idx()]
        if data.get("fn"):
            play_sound("Enter & Back.wav")
            data["fn"]()
        else:
            play_sound("Run Title.wav")
            launch(data)

    # ── navegacion ───────────────────────────────────────────────────────
    def _move_cat(self, delta):
        n = len(self._cats)
        new = self._cs + delta
        if new < 0 or new >= n:
            return
        play_sound("moverse entre tarjetas.wav")
        self._cs = new
        self._rebuild_items(animate=True)
        self._layout_categories()

    def _move_item(self, delta):
        items = self._cur_items()
        if not items:
            return
        cid = self._cats[self._cs]["id"]
        new = max(0, min(len(items) - 1, self._sel_idx() + delta))
        if new == self._sel_idx():
            return
        play_sound("moverse entre tarjetas.wav")
        self._sel[cid] = new
        self._layout_items(animate=True)

    def _rename_current(self):
        try:
            it = self._cur_items()[self._sel_idx()]
        except Exception:
            return
        open_rename_dialog(self, it)

    def _go_games(self):
        for i, c in enumerate(self._cats):
            if c["id"] == "game" and i != self._cs:
                self._move_cat(i - self._cs)
                return

    def _key(self, window, key, scancode, codepoint, modifier):
        if text_modal_open():
            return False
        if self.manager and self.manager.current != "xmb":
            return False
        if self._dlg is not None:
            if key in (276, ord('a'), 1073741930):
                self._dlg_move(-1)
            elif key in (275, ord('d'), 1073741931):
                self._dlg_move(+1)
            elif key in (13, ord('z'), ord(' '), 1073741925):
                self._dlg_confirm()
            elif key in (27, 1073741924, 1073741944):
                self._close_dialog()
            return True
        if key in (1073741944, ord('p')):
            self._open_close_dialog()
        elif key in (275, ord('d'), 1073741931):
            self._move_cat(+1)
        elif key in (276, ord('a'), 1073741930):
            self._move_cat(-1)
        elif key in (274, ord('s'), 1073741929):
            self._move_item(+1)
        elif key in (273, ord('w'), 1073741928):
            self._move_item(-1)
        elif key in (13, ord('z'), ord(' '), 1073741925):
            self._activate()
        elif key in (ord('y'), 1073741921):
            launch({"action": "import_apps"})
        elif key == ord('x'):
            self._rename_current()
        elif key in (ord('q'), 1073741939):
            self._move_item(-5)
        elif key in (ord('e'), 1073741940):
            self._move_item(+5)
        elif key in (27, 1073741924):
            self._go_games()
        else:
            return False
        return True

    def _joy_down(self, window, stickid, buttonid):
        if text_modal_open():
            return
        buttonid = joy_canon(buttonid)
        if self.manager and self.manager.current != "xmb":
            return
        if self._dlg is not None:
            if buttonid == 0:
                self._dlg_confirm()
            elif buttonid in (1, 9):
                self._close_dialog()
            elif buttonid in (13, 4):
                self._dlg_move(-1)
            elif buttonid in (14, 5):
                self._dlg_move(+1)
            return
        if buttonid == 9:
            self._open_close_dialog()
        elif buttonid == 0:
            self._activate()
        elif buttonid == 1:
            self._go_games()
        elif buttonid == 3:
            launch({"action": "import_apps"})
        elif buttonid == 2:
            self._rename_current()
        elif buttonid == 4:
            self._move_item(-5)
        elif buttonid == 5:
            self._move_item(+5)
        elif buttonid == 11:
            self._move_item(-1)
        elif buttonid == 12:
            self._move_item(+1)
        elif buttonid == 13:
            self._move_cat(-1)
        elif buttonid == 14:
            self._move_cat(+1)

    def _joy_hat(self, window, stickid, hatid, value):
        if text_modal_open():
            return
        if self.manager and self.manager.current != "xmb":
            return
        x, y = value
        if self._dlg is not None:
            if x < 0:
                self._dlg_move(-1)
            elif x > 0:
                self._dlg_move(+1)
            return
        if x < 0:
            self._move_cat(-1)
        elif x > 0:
            self._move_cat(+1)
        if y > 0:
            self._move_item(-1)
        elif y < 0:
            self._move_item(+1)

    def _joy_axis(self, window, stickid, axisid, value):
        if text_modal_open():
            return
        if self.manager and self.manager.current != "xmb":
            return
        norm = value / 32768.0 if abs(value) > 1.5 else float(value)
        if abs(norm) < 0.55:
            return
        now = Clock.get_time()
        if now - self._stick_cooldown < 0.18:
            return
        self._stick_cooldown = now
        if self._dlg is not None:
            if axisid == 0:
                self._dlg_move(-1 if norm < 0 else +1)
            return
        if axisid == 0:
            self._move_cat(-1 if norm < 0 else +1)
        elif axisid == 1:
            self._move_item(-1 if norm < 0 else +1)

    # ── toque ────────────────────────────────────────────────────────────
    def on_touch_down(self, touch):
        if self._dlg is not None:
            return super().on_touch_down(touch)
        for i, w in enumerate(self._cat_widgets):
            c = w.center
            r = w.width * 0.55
            if abs(touch.x - c[0]) < r and abs(touch.y - c[1]) < r and w.opacity > 0.05:
                if i != self._cs:
                    self._move_cat(i - self._cs)
                return True
        for i, w in enumerate(self._items):
            if w.opacity < 0.05:
                continue
            if w.x - w.width * 0.2 < touch.x < w.right + Window.width * 0.45 and abs(touch.y - w.center_y) < w.height * 0.42:
                if i == self._sel_idx():
                    self._activate()
                else:
                    self._move_item(i - self._sel_idx())
                return True
        return super().on_touch_down(touch)

    # ── ciclo de vida ────────────────────────────────────────────────────
    def _start_anim(self):
        self._stop_anim()
        if self._ribbons:
            self._wave_ev = Clock.schedule_interval(self._anim_bg, 1 / 24.0)
        self._clock_ev = Clock.schedule_interval(self._tick_clock, 20)
        self._tick_clock()

    def _stop_anim(self):
        if self._wave_ev is not None:
            self._wave_ev.cancel()
            self._wave_ev = None
        ev = getattr(self, "_clock_ev", None)
        if ev is not None:
            ev.cancel()
            self._clock_ev = None

    def _refresh_hints(self):
        self._hints.text = ("(A) Abrir   (Y) Importar   (X) Renombrar" + ("   (START) Cerrar juego" if get_running_game() else ""))
        self._hints.texture_update()
        W, H = Window.size
        self._hints.pos = (W - self._hints.width - H * 0.05, H * 0.035)

    def on_enter(self):
        play_sound("Home.wav")
        self._setup_background()
        self._rebuild_categories()
        self._start_anim()
        self._refresh_hints()
        self._close_dialog()
        try:
            self.manager.get_screen("home").refresh_playtime()
        except Exception:
            pass

    def on_leave(self):
        self._stop_anim()



# ── Tema PS5 ─────────────────────────────────────────────────────────────────
PS5_TOP = (0.020, 0.075, 0.175, 1)
PS5_BOT = (0.000, 0.015, 0.060, 1)
PS5_INK = (0.04, 0.06, 0.13, 1)       # texto oscuro sobre el boton blanco


class Ps5Screen(CloseGameDialogMixin, Screen):
    """Pantalla principal con el estilo de la PS5: pestañas arriba, fila de juegos con el elegido
    más grande y recuadro blanco, título + botón Jugar debajo y fondo con el arte del juego."""

    pos_f = NumericProperty(0.0)     # índice (con decimales) del juego elegido
    bd_a = NumericProperty(1.0)      # fundido del fondo al cambiar de juego
    TABS = ("Juegos", "Multimedia")
    TOP_KEYS = ("tab0", "tab1", "search", "settings", "power")
    _game_items = XmbScreen._game_items

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._root = None
        self._stage = None
        self._dlg = None
        self._dlg_sel = 1
        self._dlg_btns = []
        self._tab = 0
        self._focus = "row"          # "row" = fila de juegos, "top" = barra de arriba
        self._top_sel = 0
        self._lists = [[], []]
        self._sel = [0, 0]
        self._stick_cooldown = 0.0
        self._clock_ev = None
        self._bd_prev = None
        self._bd_cur = None
        self._hit = []
        self._label_key = None
        self._bat = (0.0, (100, False))
        self._trigger = Clock.create_trigger(lambda dt: self._redraw(), -1)
        self._shade_left = self._shade(0.80, 1.7, horizontal=True)
        self._shade_bottom = self._shade(0.78, 1.6)
        self._shade_top = self._shade(0.55, 1.5, from_top=True)
        self._grad_tex = _xmb_gradient_texture(PS5_TOP, PS5_BOT)
        self._build()
        Window.bind(on_key_down=self._key)
        Window.bind(on_joy_button_down=self._joy_down, on_joy_hat=self._joy_hat, on_joy_axis=self._joy_axis)
        Window.bind(size=lambda *a: self._on_resize())
        self.bind(pos_f=lambda *a: self._trigger(), bd_a=lambda *a: self._trigger())

    # ── construccion ─────────────────────────────────────────────────────
    def _mk(self, color=(1, 1, 1, 1), bold=False, halign="left"):
        lbl = Label(text="", color=color, bold=bold, size_hint=(None, None), halign=halign,
                    valign="middle", shorten=True, shorten_from="right")
        self._layer.add_widget(lbl)
        return lbl

    def _build(self):
        self._root = FloatLayout()
        self.add_widget(self._root)
        self._stage = Widget(size_hint=(1, 1))
        self._root.add_widget(self._stage)
        self._layer = FloatLayout(size_hint=(1, 1))
        self._root.add_widget(self._layer)
        self._tab_lbls = [self._mk(bold=True), self._mk(bold=True)]
        for i, l in enumerate(self._tab_lbls):
            l.text = self.TABS[i]
        self._clock = self._mk(halign="right", bold=True)
        self._title = self._mk(bold=True)
        self._sub = self._mk(color=(1, 1, 1, 0.72))
        self._play = self._mk(color=PS5_INK, bold=True)
        self._card_h = self._mk(color=(1, 1, 1, 0.62), bold=True)
        self._card_v = self._mk(bold=True)
        self._hints = self._mk(color=(1, 1, 1, 0.70), halign="right")

    # ── contenido ────────────────────────────────────────────────────────
    MAX_APPS = 5

    def _ps5_games(self):
        """Las 5 apps más recientes y al final el cajón con todas."""
        apps = [g for g in self._game_items() if not g.get("fn")][:self.MAX_APPS]
        apps.append({"name": "Todas las apps", "sub": "Cajón de aplicaciones", "xmb_glyph": "app",
                     "fn": lambda: self._open_screen("app_drawer")})
        return apps

    def _media_items(self):
        def pkg_item(name, sub, pkg):
            return {"name": name, "sub": sub, "pkg": pkg if not is_pc_mode() else None, "xmb_glyph": "photo",
                    "fn": lambda: (play_sound("Error.wav") if is_pc_mode()
                                   else launch({"name": name, "pkg": pkg, "icon": "android_app"}))}
        return [
            {"name": "Perfiles", "sub": "Tu perfil, foto y logros", "xmb_glyph": "profile",
             "fn": lambda: self._open_screen("profiles")},
            {"name": "Capturas", "sub": "Capturas de pantalla", "xmb_glyph": "photo",
             "fn": lambda: self._open_screen("captures")},
            pkg_item("Galería", "Fotos del teléfono", "com.google.android.apps.photos"),
            {"name": "eShop", "sub": "Ports de PC a Android", "xmb_glyph": "store",
             "fn": lambda: self._open_screen("eshop")},
            {"name": "Todas las apps", "sub": "Cajón de aplicaciones", "xmb_glyph": "app",
             "fn": lambda: self._open_screen("app_drawer")},
            {"name": "Probar mando", "sub": "Botones y sticks", "xmb_glyph": "pad",
             "fn": lambda: launch({"action": "controller_test"})},
            {"name": "Importar apps", "sub": "Elegí qué apps aparecen en Juegos", "xmb_glyph": "import",
             "fn": lambda: launch({"action": "import_apps"})},
            {"name": "Cambiar tema", "sub": "Switch · XMB · PS5", "xmb_glyph": "theme",
             "fn": lambda: self._next_theme()},
        ]

    def _rebuild_lists(self):
        self._lists = [self._ps5_games(), self._media_items()]
        for t in (0, 1):
            self._sel[t] = max(0, min(self._sel[t], max(0, len(self._lists[t]) - 1)))
        self.pos_f = float(self._sel[self._tab])
        self._bd_prev = None
        self._bd_cur = self._backdrop_for(self._cur_item())
        self.bd_a = 1.0
        self._redraw()

    def reload_games(self, select_first=False):
        """Compatibilidad con HomeScreen: refresca la lista de Juegos."""
        self._lists[0] = self._ps5_games()
        if select_first:
            self._sel[0] = 0
        self._sel[0] = max(0, min(self._sel[0], max(0, len(self._lists[0]) - 1)))
        if self._tab == 0:
            self.pos_f = float(self._sel[0])
            self._bd_cur = self._backdrop_for(self._cur_item())
        self._redraw()

    def refresh_subtitles(self):
        self.reload_games()

    def _items(self):
        return self._lists[self._tab]

    def _cur_item(self):
        items = self._items()
        return items[self._sel[self._tab]] if items else None

    def _backdrop_for(self, item):
        if not item:
            return None
        tex = None
        if item.get("pkg") and not is_pc_mode():
            tex = _android_package_texture(item["pkg"])
        return tex if tex is not None else _cover_gradient(item.get("name", ""))

    # ── geometria ────────────────────────────────────────────────────────
    def _g(self):
        W, H = Window.size
        x = max(W * 0.07, H * 0.10)
        pw, ph = H * 0.26, H * 0.070
        return {"W": W, "H": H, "S": H * 0.165, "SS": H * 0.30, "gap": H * 0.018,
                "x": x, "y": H * 0.50, "top": H * 0.915, "pw": pw, "ph": ph,
                "card_x": x + pw + ph + H * 0.02 + H * 0.045}

    def _size_of(self, i, g):
        w = max(0.0, 1.0 - abs(i - self.pos_f))
        return g["S"] + (g["SS"] - g["S"]) * w

    def _tile_positions(self, g, n):
        """x de cada ficha visible a partir del índice animado pos_f (la elegida queda fija a la izquierda)."""
        i0 = int(math.floor(self.pos_f))
        f = self.pos_f - i0
        xs = {i0: g["x"] - f * (g["S"] + g["gap"])}
        i = i0
        while i < i0 + 12 and xs[i] < g["W"]:
            xs[i + 1] = xs[i] + self._size_of(i, g) + g["gap"]
            i += 1
        i = i0
        while i > i0 - 6:
            xs[i - 1] = xs[i] - g["gap"] - self._size_of(i - 1, g)
            i -= 1
        return xs

    # ── dibujo ───────────────────────────────────────────────────────────
    def _redraw(self, *a):
        if self._stage is None:
            return
        g = self._g()
        W, H = g["W"], g["H"]
        c = self._stage.canvas
        c.clear()
        self._hit = []
        items = self._items()
        # medir textos es caro: solo si cambió algo, no en cada cuadro de la animación
        item = self._cur_item() or {}
        key = (W, H, self._tab, item.get("name"), item.get("sub"), _JOY["type"],
               bool(get_running_game()), datetime.datetime.now().strftime("%H:%M"))
        if key != self._label_key:
            self._label_key = key
            self._layout_labels(g, items)
        with c:
            self._draw_backdrop(c, g)
            self._draw_top(c, g)
            if items:
                self._draw_row(c, g, items)
                self._draw_selected(c, g, items)

    def _draw_backdrop(self, c, g):
        W, H = g["W"], g["H"]
        Color(1, 1, 1, 1)
        Rectangle(texture=self._grad_tex, pos=(0, 0), size=(W, H))
        # arte del juego elegido, agrandado (se ve borroso)
        for tex, a in ((self._bd_prev, 1.0 - self.bd_a), (self._bd_cur, self.bd_a)):
            if tex is None or a <= 0.01:
                continue
            Color(0.80, 0.84, 0.95, 0.55 * a)
            Rectangle(texture=tex, pos=(0, H * 0.60 - W / 2), size=(W, W))
        # sombras para que se lea el texto: izquierda, abajo y arriba
        Color(1, 1, 1, 1)
        Rectangle(texture=self._shade_left, pos=(0, 0), size=(W * 0.66, H))
        Rectangle(texture=self._shade_bottom, pos=(0, 0), size=(W, H * 0.46))
        Rectangle(texture=self._shade_top, pos=(0, H * 0.80), size=(W, H * 0.20))

    def _shade(self, alpha, power, horizontal=False, from_top=False):
        """Degradado transparente de 64 píxeles (reemplaza decenas de rectángulos)."""
        from kivy.graphics.texture import Texture
        n = 64
        tex = Texture.create(size=(n, 1) if horizontal else (1, n), colorfmt="rgba")
        buf = bytearray()
        for i in range(n):
            u = i / float(n - 1)
            k = u if from_top else 1.0 - u
            buf += bytes((0, 3, 10, int(255 * alpha * k ** power)))
        tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
        tex.mag_filter = "linear"
        return tex

    def _top_centers(self, g):
        """Centro y radio de cada elemento de la barra de arriba (pestañas e iconos)."""
        H, W = g["H"], g["W"]
        cy = g["top"]
        r = H * 0.036
        out = {}
        clk_w = self._clock.texture_size[0] or H * 0.12
        x = W - H * 0.06 - clk_w - H * 0.026
        bat_w = H * 0.05
        out["bat"] = (x - bat_w, cy, bat_w)
        x = x - bat_w - H * 0.04
        out["avatar"] = (x - r, cy, r)
        x = x - 2 * r - H * 0.035
        for key in ("power", "settings", "search"):
            out[key] = (x - r, cy, r)
            x = x - 2 * r - H * 0.035
        return out

    def _draw_top(self, c, g):
        W, H = g["W"], g["H"]
        cy = g["top"]
        pos = self._top_centers(g)
        focus_top = (self._focus == "top")
        # pestañas (los textos son Labels; acá van el subrayado y el resalte)
        for i, l in enumerate(self._tab_lbls):
            tw, th = l.texture_size if l.texture_size[0] else (H * 0.12, H * 0.04)
            tx = l.x
            if focus_top and self._top_sel == i:
                Color(1, 1, 1, 0.16)
                RoundedRectangle(pos=(tx - H * 0.02, cy - H * 0.034), size=(tw + H * 0.04, H * 0.068), radius=[H * 0.034])
            if i == self._tab:
                Color(1, 1, 1, 0.95)
                Rectangle(pos=(tx, cy - H * 0.048), size=(tw, max(2.0, H * 0.005)))
            self._hit.append((tx - H * 0.02, cy - H * 0.04, tw + H * 0.04, H * 0.08, lambda i=i: self._top_tap(i)))
        # iconos de la derecha
        for idx, key in ((2, "search"), (3, "settings"), (4, "power")):
            ix, iy, r = pos[key]
            if focus_top and self._top_sel == idx:
                Color(1, 1, 1, 0.20)
                Ellipse(pos=(ix - r * 1.25, iy - r * 1.25), size=(r * 2.5, r * 2.5))
            w = max(1.8, r * 0.14)
            Color(1, 1, 1, 0.95)
            if key == "search":
                Line(circle=(ix - r * 0.12, iy + r * 0.12, r * 0.52), width=w)
                Line(points=[ix + r * 0.26, iy - r * 0.26, ix + r * 0.70, iy - r * 0.70], width=w, cap="round")
            elif key == "settings":
                Line(circle=(ix, iy, r * 0.40), width=w)
                Line(circle=(ix, iy, r * 0.14), width=w)
                for k in range(8):
                    a = math.radians(k * 45.0)
                    Line(points=[ix + r * 0.62 * math.cos(a), iy + r * 0.62 * math.sin(a),
                                 ix + r * 0.84 * math.cos(a), iy + r * 0.84 * math.sin(a)], width=w * 1.15)
            else:
                Line(circle=(ix, iy - r * 0.04, r * 0.52, 35, 325), width=w)
                Line(points=[ix, iy + r * 0.08, ix, iy + r * 0.66], width=w, cap="round")
            self._hit.append((ix - r * 1.3, iy - r * 1.3, r * 2.6, r * 2.6, lambda k=idx: self._top_tap(k)))
        # avatar
        ax, ay, ar = pos["avatar"]
        Color(0.22, 0.52, 0.95, 1)
        Ellipse(pos=(ax - ar, ay - ar), size=(ar * 2, ar * 2))
        Color(1, 1, 1, 0.95)
        Ellipse(pos=(ax - ar * 0.26, ay + ar * 0.02), size=(ar * 0.52, ar * 0.52))
        Line(circle=(ax, ay - ar * 0.78, ar * 0.72, -52, 52), width=max(2.0, ar * 0.22))
        # bateria
        bx, by, bw = pos["bat"]
        bh = H * 0.022
        if time.time() - self._bat[0] > 15:
            self._bat = (time.time(), get_battery_info())
        pct, charging = self._bat[1]
        Color(1, 1, 1, 0.90)
        Line(rectangle=(bx, by - bh / 2, bw, bh), width=max(1.0, H * 0.0025))
        Rectangle(pos=(bx + bw, by - bh * 0.2), size=(H * 0.005, bh * 0.4))
        if pct <= 15 and not charging:
            Color(1, 0.3, 0.3, 1)
        Rectangle(pos=(bx + bw * 0.08, by - bh * 0.36), size=(bw * 0.84 * max(0.05, min(1.0, pct / 100.0)), bh * 0.72))

    def _draw_tile(self, c, item, x, y, sz, alpha, w):
        """Una ficha: fondo de color, icono de la app y velo para las no elegidas."""
        r = max(4.0, sz * 0.075)
        Color(0, 0, 0, 0.40 * alpha)
        RoundedRectangle(pos=(x + sz * 0.02, y - sz * 0.045), size=(sz, sz), radius=[r])
        Color(1, 1, 1, alpha)
        RoundedRectangle(texture=_cover_gradient(item.get("name", "")), pos=(x, y), size=(sz, sz), radius=[r])
        cx, cy = x + sz / 2.0, y + sz / 2.0
        native = _android_package_texture(item["pkg"]) if (item.get("pkg") and not is_pc_mode()) else None
        if native is not None:
            Color(1, 1, 1, alpha)
            RoundedRectangle(texture=native, pos=(x + sz * 0.10, y + sz * 0.10), size=(sz * 0.80, sz * 0.80),
                             radius=[sz * 0.16])
        elif item.get("xmb_glyph"):
            xmb_draw_glyph(c, item["xmb_glyph"], cx, cy, sz * 0.56)
        else:
            draw_icon_on(c, item.get("icon", "android_app"), cx, cy, sz * 0.70, pkg=item.get("pkg"))
        shade = 0.34 * (1.0 - w) * alpha
        if shade > 0.01:
            Color(0, 0, 0, shade)
            RoundedRectangle(pos=(x, y), size=(sz, sz), radius=[r])

    def _draw_row(self, c, g, items):
        W, H = g["W"], g["H"]
        n = len(items)
        xs = self._tile_positions(g, n)
        sel = self._sel[self._tab]
        for i in sorted(xs):
            if i < 0 or i >= n:
                continue
            x = xs[i]
            sz = self._size_of(i, g)
            if x > W or x + sz < 0:
                continue
            w = max(0.0, 1.0 - abs(i - self.pos_f))
            alpha = max(0.0, min(1.0, (x + sz) / (g["S"] * 0.9)))
            self._draw_tile(c, items[i], x, g["y"], sz, alpha, w)
            if w > 0.02 and self._focus == "row":
                r = max(5.0, sz * 0.075) + dp(3)
                Color(1, 1, 1, 0.14 * w)
                Line(rounded_rectangle=(x - dp(8), g["y"] - dp(8), sz + dp(16), sz + dp(16), r + dp(6)), width=dp(7))
                Color(1, 1, 1, 0.97 * w)
                Line(rounded_rectangle=(x - dp(3.5), g["y"] - dp(3.5), sz + dp(7), sz + dp(7), r), width=dp(2.4))
            self._hit.append((x, g["y"], sz, sz, lambda i=i: self._tile_tap(i)))

    def _draw_selected(self, c, g, items):
        W, H = g["W"], g["H"]
        item = self._cur_item()
        if not item:
            return
        x0, base = g["x"], g["y"]
        # boton Jugar / Abrir (pastilla blanca) y boton de opciones (...)
        ph, pw = g["ph"], g["pw"]
        py = base - H * 0.215
        Color(1, 1, 1, 0.98)
        RoundedRectangle(pos=(x0, py), size=(pw, ph), radius=[ph / 2])
        Color(*PS5_INK)
        tx, ty = x0 + ph * 0.42, py + ph / 2
        Triangle(points=[tx, ty - ph * 0.17, tx, ty + ph * 0.17, tx + ph * 0.28, ty])
        self._hit.append((x0, py, pw, ph, lambda: self._activate()))
        ox = x0 + pw + H * 0.02
        Color(1, 1, 1, 0.20)
        Ellipse(pos=(ox, py), size=(ph, ph))
        Color(1, 1, 1, 0.95)
        for k in (-1, 0, 1):
            d = ph * 0.075
            Ellipse(pos=(ox + ph / 2 - d + k * ph * 0.20, py + ph / 2 - d), size=(d * 2, d * 2))
        self._hit.append((ox, py, ph, ph, lambda: launch({"action": "import_apps"})))
        # tarjeta de informacion a la derecha
        cx0 = g["card_x"]
        cw = W * 0.94 - cx0
        cy0 = H * 0.245
        ch = H * 0.21
        if cw > H * 0.3:
            Color(1, 1, 1, 0.09)
            RoundedRectangle(pos=(cx0, cy0), size=(cw, ch), radius=[dp(14)])
            Color(1, 1, 1, 0.16)
            Line(rounded_rectangle=(cx0, cy0, cw, ch, dp(14)), width=dp(1.1))

    def _layout_labels(self, g, items):
        W, H = g["W"], g["H"]
        cy = g["top"]

        def place(lbl, text, size, x, y, w, h=None, halign=None):
            lbl.text = text
            lbl.font_size = size
            lbl.text_size = (w, None)
            lbl.size = (w, h or size * 1.5)
            if halign:
                lbl.halign = halign
            lbl.pos = (x, y)
        # pestañas
        tx = g["x"]
        for i, l in enumerate(self._tab_lbls):
            l.shorten = False
            l.text_size = (None, None)
            l.font_size = H * 0.038
            l.text = self.TABS[i]
            l.texture_update()
            tw = l.texture_size[0]
            l.text_size = (tw + 2, None)
            l.size = (tw + 2, H * 0.06)
            l.pos = (tx, cy - H * 0.03)
            l.color = (1, 1, 1, 1) if i == self._tab else (1, 1, 1, 0.55)
            tx += tw + H * 0.07
        # reloj
        self._clock.shorten = False
        self._clock.text_size = (None, None)
        self._clock.font_size = H * 0.034
        self._clock.text = datetime.datetime.now().strftime("%H:%M")
        self._clock.texture_update()
        cw_ = self._clock.texture_size[0]
        self._clock.text_size = (cw_ + 2, None)
        self._clock.size = (cw_ + 2, H * 0.06)
        self._clock.pos = (W - H * 0.06 - cw_, cy - H * 0.03)
        # titulo, subtitulo y boton
        item = self._cur_item()
        visible = item is not None
        for l in (self._title, self._sub, self._play, self._card_h, self._card_v):
            l.opacity = 1 if visible else 0
        if visible:
            x0, base = g["x"], g["y"]
            place(self._title, item.get("name", ""), H * 0.042, x0, base - H * 0.095, g["SS"] * 3.2, H * 0.06)
            place(self._sub, item.get("sub", ""),
                  H * 0.026, x0, base - H * 0.14, g["SS"] * 3.2, H * 0.04)
            ph, pw = g["ph"], g["pw"]
            py = base - H * 0.215
            place(self._play, "Jugar" if (item.get("pkg") or item.get("pc")) else "Abrir", H * 0.034,
                  x0 + ph * 0.95, py, pw - ph * 1.05, ph)
            cx0 = g["card_x"]
            cw = W * 0.94 - cx0
            if self._tab == 0 and item.get("pkg"):
                head = "TIEMPO DE JUEGO"
                val = (item.get("sub") or "").replace(" jugados", "") or "Sin registrar"
            else:
                head = "ACCESO RÁPIDO"
                val = item.get("sub") or item.get("name", "")
            place(self._card_h, head, H * 0.021, cx0 + H * 0.03, H * 0.245 + H * 0.135, max(10, cw - H * 0.06), H * 0.04)
            place(self._card_v, val, H * 0.040, cx0 + H * 0.03, H * 0.245 + H * 0.06, max(10, cw - H * 0.06), H * 0.06)
        self._refresh_hints(g)

    def _refresh_hints(self, g=None):
        g = g or self._g()
        lab = CTRL_LABELS.get(_JOY["type"], CTRL_LABELS["generic"])
        txt = f"({lab['a']}) Abrir   ({lab['y']}) Importar   ({lab['x']}) Renombrar   ({lab['lb']}/{lab['rb']}) Pestañas"
        if get_running_game():
            txt += f"   ({lab['start']}) Cerrar juego"
        H, W = g["H"], g["W"]
        self._hints.shorten = False
        self._hints.text_size = (None, None)
        self._hints.font_size = H * 0.026
        self._hints.text = txt
        self._hints.texture_update()
        hw = self._hints.texture_size[0]
        self._hints.text_size = (hw + 2, None)
        self._hints.size = (hw + 2, H * 0.05)
        self._hints.pos = (W - hw - H * 0.06, H * 0.03)

    # ── seleccion y acciones ─────────────────────────────────────────────
    def _set_sel(self, new, sound=True):
        items = self._items()
        if not items:
            return
        new = max(0, min(len(items) - 1, new))
        if new == self._sel[self._tab]:
            return
        if sound:
            play_sound("moverse entre tarjetas.wav")
        self._sel[self._tab] = new
        self._bd_prev = self._bd_cur
        self._bd_cur = self._backdrop_for(self._cur_item())
        Animation.cancel_all(self, "pos_f", "bd_a")
        self.bd_a = 0.0
        Animation(pos_f=float(new), duration=0.22, t="out_cubic").start(self)
        Animation(bd_a=1.0, duration=0.40, t="out_quad").start(self)

    def _set_tab(self, t):
        if t == self._tab or t not in (0, 1):
            return
        play_sound("Enter & Back.wav")
        self._tab = t
        Animation.cancel_all(self, "pos_f", "bd_a")
        self.pos_f = float(self._sel[t])
        self._bd_prev = self._bd_cur
        self._bd_cur = self._backdrop_for(self._cur_item())
        self.bd_a = 0.0
        Animation(bd_a=1.0, duration=0.35, t="out_quad").start(self)
        self._redraw()

    def _move(self, delta):
        if self._focus == "top":
            self._top_sel = max(0, min(len(self.TOP_KEYS) - 1, self._top_sel + delta))
            play_sound("moverse entre tarjetas.wav")
            self._redraw()
        else:
            self._set_sel(self._sel[self._tab] + delta)

    def _up(self):
        if self._focus == "row":
            self._focus = "top"
            self._top_sel = self._tab
            play_sound("moverse entre tarjetas.wav")
            self._redraw()

    def _down(self):
        if self._focus == "top":
            self._focus = "row"
            play_sound("moverse entre tarjetas.wav")
            self._redraw()

    def _back(self):
        if self._focus == "top":
            self._down()
        else:
            self._set_sel(0)

    def _top_tap(self, idx):
        self._focus = "top"
        self._top_sel = idx
        self._top_activate()

    def _top_activate(self):
        key = self.TOP_KEYS[self._top_sel]
        play_sound("Enter & Back.wav")
        if key in ("tab0", "tab1"):
            self._focus = "row"
            self._set_tab(0 if key == "tab0" else 1)
            self._redraw()
        elif key == "search":
            self._open_screen("app_drawer")
        elif key == "settings":
            self._open_screen("settings")
        elif key == "power":
            launch({"action": "quit"})

    def _tile_tap(self, i):
        self._focus = "row"
        if i == self._sel[self._tab]:
            self._activate()
        else:
            self._set_sel(i)

    def _activate(self):
        if self._focus == "top":
            self._top_activate()
            return
        data = self._cur_item()
        if not data:
            return
        if data.get("fn"):
            play_sound("Enter & Back.wav")
            data["fn"]()
        else:
            play_sound("Run Title.wav")
            launch(data)

    def _open_screen(self, name):
        if self.manager and self.manager.has_screen(name):
            self.manager.current = name

    def _next_theme(self):
        cur = _get_app_config().get("launcher_theme", "switch")
        nxt = LAUNCHER_THEMES[(LAUNCHER_THEMES.index(cur) + 1) % len(LAUNCHER_THEMES)] if cur in LAUNCHER_THEMES else "switch"
        set_launcher_theme(self.manager, nxt)
        self.manager.current = home_screen_name()

    def _rename_current(self):
        if self._tab != 0 or (self._cur_item() or {}).get("fn"):
            return
        open_rename_dialog(self, self._cur_item())

    def _import(self):
        launch({"action": "import_apps"})

    # ── teclado y mando ──────────────────────────────────────────────────
    def _key(self, window, key, scancode, codepoint, modifier):
        if text_modal_open():
            return False
        if self.manager and self.manager.current != "ps5":
            return False
        if self._dlg is not None:
            if key in (276, ord('a'), 1073741930):
                self._dlg_move(-1)
            elif key in (275, ord('d'), 1073741931):
                self._dlg_move(+1)
            elif key in (13, ord('z'), ord(' '), 1073741925):
                self._dlg_confirm()
            elif key in (27, 1073741924, 1073741944):
                self._close_dialog()
            return True
        if key in (1073741944, ord('p')):
            self._open_close_dialog()
        elif key in (275, ord('d'), 1073741931):
            self._move(+1)
        elif key in (276, ord('a'), 1073741930):
            self._move(-1)
        elif key in (274, ord('s'), 1073741929):
            self._down()
        elif key in (273, ord('w'), 1073741928):
            self._up()
        elif key in (13, ord('z'), ord(' '), 1073741925):
            self._activate()
        elif key in (ord('y'), 1073741921):
            self._import()
        elif key == ord('x'):
            self._rename_current()
        elif key in (ord('q'), 1073741939):
            self._set_tab(0)
        elif key in (ord('e'), 1073741940):
            self._set_tab(1)
        elif key in (27, 1073741924):
            self._back()
        else:
            return False
        return True

    def _joy_down(self, window, stickid, buttonid):
        if text_modal_open():
            return
        buttonid = joy_canon(buttonid)
        if self.manager and self.manager.current != "ps5":
            return
        if self._dlg is not None:
            if buttonid == 0:
                self._dlg_confirm()
            elif buttonid in (1, 9):
                self._close_dialog()
            elif buttonid in (13, 4):
                self._dlg_move(-1)
            elif buttonid in (14, 5):
                self._dlg_move(+1)
            return
        if buttonid == 9:
            self._open_close_dialog()
        elif buttonid == 0:
            self._activate()
        elif buttonid == 1:
            self._back()
        elif buttonid == 3:
            self._import()
        elif buttonid == 2:
            self._rename_current()
        elif buttonid == 4:
            self._set_tab(0)
        elif buttonid == 5:
            self._set_tab(1)
        elif buttonid == 11:
            self._up()
        elif buttonid == 12:
            self._down()
        elif buttonid == 13:
            self._move(-1)
        elif buttonid == 14:
            self._move(+1)

    def _joy_hat(self, window, stickid, hatid, value):
        if text_modal_open():
            return
        if self.manager and self.manager.current != "ps5":
            return
        x, y = value
        if self._dlg is not None:
            if x < 0:
                self._dlg_move(-1)
            elif x > 0:
                self._dlg_move(+1)
            return
        if x < 0:
            self._move(-1)
        elif x > 0:
            self._move(+1)
        if y > 0:
            self._up()
        elif y < 0:
            self._down()

    def _joy_axis(self, window, stickid, axisid, value):
        if text_modal_open():
            return
        if self.manager and self.manager.current != "ps5":
            return
        norm = value / 32768.0 if abs(value) > 1.5 else float(value)
        if abs(norm) < 0.55:
            return
        now = Clock.get_time()
        if now - self._stick_cooldown < 0.16:
            return
        self._stick_cooldown = now
        if self._dlg is not None:
            if axisid == 0:
                self._dlg_move(-1 if norm < 0 else +1)
            return
        if axisid == 0:
            self._move(-1 if norm < 0 else +1)
        elif axisid == 1:
            self._up() if norm < 0 else self._down()

    # ── toque ────────────────────────────────────────────────────────────
    def on_touch_down(self, touch):
        if self._dlg is not None:
            return super().on_touch_down(touch)
        touch.ud["ps5"] = (touch.x, touch.y)
        return True

    def on_touch_up(self, touch):
        if self._dlg is not None:
            return super().on_touch_up(touch)
        start = touch.ud.get("ps5")
        if not start:
            return super().on_touch_up(touch)
        dx, dy = touch.x - start[0], touch.y - start[1]
        H = Window.height
        if abs(dx) > H * 0.07 and abs(dx) > abs(dy) * 1.3:
            self._focus = "row"
            self._set_sel(self._sel[self._tab] + (1 if dx < 0 else -1))
            return True
        if abs(dx) < H * 0.03 and abs(dy) < H * 0.03:
            for hx, hy, hw, hh, cb in reversed(self._hit):
                if hx <= touch.x <= hx + hw and hy <= touch.y <= hy + hh:
                    cb()
                    return True
        return True

    # ── ciclo de vida ────────────────────────────────────────────────────
    def _on_resize(self):
        self._redraw()

    def apply_theme(self):
        self._rebuild_lists()

    def _tick_clock(self, dt=0):
        self._redraw()

    def on_enter(self):
        play_sound("Home.wav")
        self._focus = "row"
        self._rebuild_lists()
        if self._clock_ev is None:
            self._clock_ev = Clock.schedule_interval(self._tick_clock, 20)
        self._close_dialog()
        try:
            self.manager.get_screen("home").refresh_playtime()
        except Exception:
            pass

    def on_leave(self):
        if self._clock_ev is not None:
            self._clock_ev.cancel()
            self._clock_ev = None



# ─────────────────────────────────────────────────────────────────────────────
# PANTALLAS EXTRA: eSHOP (catalogo de ports), CAJON DE APPS y CAPTURAS
# ─────────────────────────────────────────────────────────────────────────────
import colorsys
import zlib
from kivy.uix.image import AsyncImage, Image as UixImage

try:
    from eshop_data import ESHOP_ITEMS, KIND_COMMUNITY, KIND_OFFICIAL
    from eshop_data import slug as _eshop_slug, store_of as _eshop_store, needs_files as _eshop_needs
except Exception as _e:   # sin el catalogo la tienda queda vacia pero la app sigue andando
    print(f"No se pudo cargar eshop_data: {_e}")
    ESHOP_ITEMS, KIND_COMMUNITY, KIND_OFFICIAL = [], "comunitario", "oficial"
    _eshop_slug = lambda n: str(n).lower()
    _eshop_store = lambda u: "Web"
    _eshop_needs = lambda i: False


def open_url(url):
    """Abre un enlace en el navegador (Android: intent; PC: webbrowser)."""
    if not url:
        return
    if IS_PC:
        try:
            webbrowser.open(url)
        except Exception as e:
            print(f"No se pudo abrir el enlace: {e}")
    else:
        _open_url_android(url)


# ── Caratulas ────────────────────────────────────────────────────────────────
_COVER_TEX = {}
_COVER_GRAD = {}


def _eshop_cover_texture(item):
    """Caratula real si existe: <datos de la app>/covers/<slug>.jpg|png o assets/covers/<slug>.jpg|png."""
    key = _eshop_slug(item["name"])
    if key in _COVER_TEX:
        return _COVER_TEX[key]
    dirs = [os.path.join(APP_DIR, "assets", "covers")]
    try:
        app = App.get_running_app()
        if app:
            dirs.insert(0, os.path.join(app.user_data_dir, "covers"))
    except Exception:
        pass
    tex = None
    for d in dirs:
        for ext in (".jpg", ".jpeg", ".png"):
            p = os.path.join(d, key + ext)
            if os.path.exists(p):
                try:
                    tex = CoreImage(p).texture
                except Exception:
                    tex = None
                if tex is not None:
                    break
        if tex is not None:
            break
    _COVER_TEX[key] = tex
    return tex


def _cover_region(tex, ratio):
    """Recorte centrado de la textura con la proporcion ancho/alto pedida."""
    tw, th = tex.size
    if tw / float(th) > ratio:
        nw, nh = th * ratio, th
    else:
        nw, nh = tw, tw / ratio
    return tex.get_region((tw - nw) / 2.0, (th - nh) / 2.0, nw, nh)


def _cover_gradient(name):
    c = zlib.crc32(name.encode("utf-8"))
    if c in _COVER_GRAD:
        return _COVER_GRAD[c]
    hue = (c % 360) / 360.0
    top = colorsys.hsv_to_rgb(hue, 0.52, 0.66) + (1,)
    bot = colorsys.hsv_to_rgb((hue + 0.04) % 1.0, 0.72, 0.26) + (1,)
    tex = _xmb_gradient_texture(top, bot, 16)
    _COVER_GRAD[c] = tex
    return tex



# ── Descarga de carátulas del mini eShop desde internet ─────────────────────
_COVER_UA = f"NXDeck/{CURRENT_VERSION} (https://github.com/{GITHUB_OWNER}/{GITHUB_REPO})"
_COVERS_AUTO_TRIED = False   # el eShop intenta bajar las que faltan una vez por sesión


def _invalidate_cover_cache(slug=None):
    if slug:
        _COVER_TEX.pop(slug, None)
    else:
        _COVER_TEX.clear()


def _covers_dir():
    app = App.get_running_app()
    return os.path.join(app.user_data_dir, "covers") if app else ""


def _cover_file_exists(item, covers_dir=None):
    d = covers_dir or _covers_dir()
    if not d:
        return False
    key = _eshop_slug(item["name"])
    return any(os.path.exists(os.path.join(d, key + ext)) for ext in (".jpg", ".jpeg", ".png"))


_COVER_ERRS = {}            # motivo -> cantidad (para mostrar por qué no bajan)
_COVER_SSL_RELAX = False    # si el teléfono no tiene certificados, las carátulas (imágenes públicas) bajan sin verificar


def _note_cover_err(e, where=""):
    if isinstance(e, urllib.error.HTTPError) and e.code == 404:
        return   # "no existe esa página" es normal al buscar
    key = f"{where}{type(e).__name__}: {str(e)[:80]}"
    _COVER_ERRS[key] = _COVER_ERRS.get(key, 0) + 1


def _cover_last_error():
    if not _COVER_ERRS:
        return ""
    return max(_COVER_ERRS.items(), key=lambda kv: kv[1])[0]


def _cover_urlopen(req, timeout, ctx):
    """urlopen para carátulas. Solo aquí, si falla la verificación SSL, se reintenta sin verificar."""
    global _COVER_SSL_RELAX
    import ssl
    if _COVER_SSL_RELAX:
        return urllib.request.urlopen(req, timeout=timeout, context=ssl._create_unverified_context())
    try:
        return urllib.request.urlopen(req, timeout=timeout, context=ctx)
    except Exception as e:
        reason = getattr(e, "reason", e)
        if isinstance(e, ssl.SSLError) or isinstance(reason, ssl.SSLError):
            _COVER_SSL_RELAX = True
            return urllib.request.urlopen(req, timeout=timeout, context=ssl._create_unverified_context())
        raise


def _clean_game_query(name, aggressive=False):
    """Limpia etiquetas de port/plataforma para mejorar la búsqueda."""
    s = re.sub(r"\([^)]*\)", "", str(name or ""))
    if aggressive:
        s = re.split(r"\s+—\s+|\s+–\s+|\s+/\s+|:|\s+-\s+", s)[0]
    else:
        s = re.split(r"\s+—\s+|\s+/\s+", s)[0]
    return re.sub(r"\s+", " ", s).strip()


def _http_get_json(url, ctx, timeout=5):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": _COVER_UA,
            "Accept": "application/json",
        },
    )
    with _cover_urlopen(req, timeout, ctx) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _http_get_text(url, ctx, timeout=7):
    req = urllib.request.Request(url, headers={"User-Agent": _COVER_UA, "Accept-Language": "en"})
    with _cover_urlopen(req, timeout, ctx) as resp:
        return resp.read(1500000).decode("utf-8", errors="ignore")


def _wiki_summary_image(title_query, lang, ctx):
    if not title_query:
        return None
    try:
        api_url = (
            f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/"
            + urllib.parse.quote(title_query.replace(" ", "_"))
        )
        data = _http_get_json(api_url, ctx, timeout=5)
        thumb = (data.get("thumbnail") or {}).get("source") or (data.get("originalimage") or {}).get("source")
        return thumb or None
    except Exception as e:
        _note_cover_err(e, "Wikipedia · ")
        return None


def _commons_search_image(query, ctx):
    if not query:
        return None
    try:
        search_url = (
            "https://commons.wikimedia.org/w/api.php?action=query&list=search&srnamespace=6"
            "&format=json&srlimit=1&srsearch=" + urllib.parse.quote(query)
        )
        sdata = _http_get_json(search_url, ctx, timeout=5)
        hits = ((sdata.get("query") or {}).get("search")) or []
        if not hits:
            return None
        title = hits[0].get("title")
        if not title:
            return None

        info_url = (
            "https://commons.wikimedia.org/w/api.php?action=query&prop=imageinfo&iiprop=url"
            "&format=json&titles=" + urllib.parse.quote(title)
        )
        idata = _http_get_json(info_url, ctx, timeout=5)
        pages = ((idata.get("query") or {}).get("pages")) or {}
        for _, p in pages.items():
            ii = p.get("imageinfo") or []
            if ii and ii[0].get("url"):
                return ii[0]["url"]
    except Exception:
        pass
    return None


def _steam_cover_urls(query, ctx):
    """Arte vertical de Steam (600x900) si hay un juego con ese nombre; lista de URLs a probar."""
    if not query:
        return []
    try:
        data = _http_get_json(
            "https://store.steampowered.com/api/storesearch/?cc=us&l=en&term=" + urllib.parse.quote(query),
            ctx, timeout=6)
    except Exception as e:
        _note_cover_err(e, "Steam · ")
        return []
    want = _norm_text(query)
    if not want:
        return []
    junk = ("soundtrack", "dlc", "demo", "artbook", "bundle", "playtest", " ost", "expansion")
    cands = []
    for it in (data.get("items") or [])[:8]:
        nm = _norm_text(it.get("name"))
        if it.get("id") and nm:
            cands.append((int(it["id"]), nm))
    pick = next((i for i, nm in cands if nm == want), None)          # 1) nombre exacto
    if pick is None:                                                   # 2) empieza igual, pero sin DLC/banda sonora
        pick = next((i for i, nm in cands
                     if (nm.startswith(want) or want.startswith(nm)) and not any(j in " " + nm for j in junk)), None)
    if pick is None:
        return []
    base = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{pick}/"
    return [base + "library_600x900.jpg", base + "header.jpg"]


def _play_icon_url(play_url, ctx):
    """Icono de la ficha de Google Play (para las versiones oficiales)."""
    try:
        pkg = (urllib.parse.parse_qs(urllib.parse.urlparse(play_url).query).get("id") or [""])[0]
        if not pkg:
            return None
        html = _http_get_text("https://play.google.com/store/apps/details?id=" + urllib.parse.quote(pkg)
                              + "&hl=en&gl=US", ctx)
        m = (re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html)
             or re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', html))
        if not m:
            return None
        u = m.group(1).replace("&amp;", "&")
        if "googleusercontent.com" in u:
            u = re.sub(r"=[^=/]*$", "=s512", u)   # sin -rw para que venga PNG/JPG y no WebP
        return u
    except Exception as e:
        _note_cover_err(e, "Google Play · ")
        return None


def _github_card_url(url):
    m = re.match(r"https://github\.com/([^/]+)/([^/#?]+)", str(url or ""))
    return f"https://opengraph.githubassets.com/1/{m.group(1)}/{m.group(2)}" if m else None


def _cover_candidates(item, ctx):
    """Genera URLs candidatas una a una (la primera que baje bien gana): Steam > Wikipedia > Play > GitHub > Commons."""
    name = item["name"]
    url = item.get("url", "")
    qs = []
    if item.get("q"):
        qs.append(item["q"])
    qs += [q for q in dict.fromkeys([_clean_game_query(name), _clean_game_query(name, aggressive=True)]) if q]
    qs = list(dict.fromkeys(qs))

    if "play.google.com" not in url or "details?id=" not in url:
        for q in qs[:2]:
            for u in _steam_cover_urls(q, ctx):
                yield u
    for q in qs:
        for lang in ("en", "es"):
            u = _wiki_summary_image(q, lang, ctx)
            if u:
                yield u
    if "details?id=" in url and "play.google.com" in url:
        u = _play_icon_url(url, ctx)
        if u:
            yield u
    u = _github_card_url(url)
    if u:
        yield u
    for q in (f"{qs[0]} cover OR box art", f"{qs[-1]} video game"):
        u = _commons_search_image(q, ctx)
        if u:
            yield u


def _sniff_image_ext(raw):
    """Solo aceptamos JPG y PNG reales (se comprueba el contenido, no la extensión)."""
    if raw[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    return None


def _download_cover(item, covers_dir, ctx):
    """Devuelve 'have', 'ok' o 'fail'. No toca OpenGL: la textura se crea después, en el hilo principal."""
    if _cover_file_exists(item, covers_dir):
        return "have"
    c_slug = _eshop_slug(item["name"])
    for img_url in _cover_candidates(item, ctx):
        try:
            req = urllib.request.Request(img_url, headers={"User-Agent": _COVER_UA})
            with _cover_urlopen(req, 8, ctx) as resp:
                raw = resp.read(8000000)
            ext = _sniff_image_ext(raw)
            if not ext or len(raw) < 1500:
                continue
            final_path = os.path.join(covers_dir, c_slug + ext)
            tmp_path = final_path + ".tmp"
            with open(tmp_path, "wb") as f:
                f.write(raw)
            os.replace(tmp_path, final_path)
            return "ok"
        except Exception as e:
            _note_cover_err(e, "Imagen · ")
            continue
    return "fail"


def download_eshop_covers_from_web(on_progress=None, on_done=None, on_cover=None):
    """Descarga las carátulas de ESHOP_ITEMS desde internet en segundo plano (4 a la vez)."""
    app = App.get_running_app()
    if not app:
        return

    covers_dir = os.path.join(app.user_data_dir, "covers")
    os.makedirs(covers_dir, exist_ok=True)
    items = list(ESHOP_ITEMS)
    total = len(items)
    state = {"done": 0, "ok": 0, "fail": 0}
    lock = threading.Lock()
    ctx = _ssl_context()
    _COVER_ERRS.clear()

    def _prog(done, ok, fail, current_name):
        if on_progress:
            Clock.schedule_once(
                lambda dt, d=done, o=ok, f=fail, nm=current_name: on_progress(d, total, o, f, nm),
                0,
            )

    def _done(ok, fail):
        try:
            with open(os.path.join(app.user_data_dir, "covers.log"), "w", encoding="utf-8") as lf:
                lf.write(f"listas={ok} sin_imagen={fail} ssl_sin_verificar={_COVER_SSL_RELAX}\n")
                for k, v in sorted(_COVER_ERRS.items(), key=lambda kv: -kv[1]):
                    lf.write(f"{v}x {k}\n")
        except Exception:
            pass
        _invalidate_cover_cache()
        try:
            sm = app.root
            if sm and sm.has_screen("eshop"):
                es = sm.get_screen("eshop")
                if es._active():
                    es._populate(keep_sel=True)
        except Exception:
            pass
        if on_done:
            Clock.schedule_once(lambda dt, o=ok, f=fail: on_done(o, f, total), 0)

    def one(item):
        try:
            res = _download_cover(item, covers_dir, ctx)
        except Exception:
            res = "fail"
        with lock:
            state["done"] += 1
            state["ok" if res in ("ok", "have") else "fail"] += 1
            d, o, f = state["done"], state["ok"], state["fail"]
        if res == "ok" and on_cover:
            Clock.schedule_once(lambda dt, it=item: on_cover(it), 0)
        _prog(d, o, f, item["name"])

    def worker():
        try:
            with ThreadPoolExecutor(max_workers=4) as ex:
                list(ex.map(one, items))
        finally:
            with lock:
                o, f = state["ok"], state["fail"]
            _prog(total, o, f, "")
            _done(o, f)

    threading.Thread(target=worker, daemon=True).start()


class EshopCover(ButtonBehavior, Widget):
    selected = BooleanProperty(False)

    def __init__(self, item, **kwargs):
        super().__init__(**kwargs)
        self.item = item
        self.size_hint = (None, None)
        self._title = Label(text=item["name"], font_size=dp(13), bold=True, color=(1, 1, 1, 1),
                            halign="center", valign="middle", size_hint=(None, None))
        self._store = Label(text=_eshop_store(item["url"]), font_size=dp(10), color=(1, 1, 1, 0.85),
                            halign="left", valign="middle", size_hint=(None, None))
        self.add_widget(self._title)
        self.add_widget(self._store)
        self.bind(pos=self._redraw, size=self._redraw, selected=self._redraw)

    def _redraw(self, *a):
        self.canvas.before.clear()
        x, y = self.pos
        w, h = self.size
        pad = dp(6)
        tex = _eshop_cover_texture(self.item)
        boxart = False
        with self.canvas.before:
            Color(0, 0, 0, 0.22)
            RoundedRectangle(pos=(x + dp(2), y - dp(3)), size=(w, h), radius=[dp(6)])
            Color(1, 1, 1, 1)
            boxart = tex is not None and (tex.size[0] / float(tex.size[1])) < 0.95   # vertical: ocupa toda la tarjeta
            if boxart:
                RoundedRectangle(texture=_cover_region(tex, w / float(h)), pos=self.pos, size=self.size, radius=[dp(6)])
            elif tex is not None:
                # icono cuadrado o imagen ancha: se muestra entera sobre un fondo de color
                RoundedRectangle(texture=_cover_gradient(self.item["name"]), pos=self.pos, size=self.size, radius=[dp(6)])
                tw, th = tex.size
                k = min((w - pad * 2) / float(tw), (h * 0.62) / float(th))
                iw, ih = tw * k, th * k
                Color(1, 1, 1, 1)
                Rectangle(texture=tex, pos=(x + (w - iw) / 2.0, y + h * 0.60 - ih / 2.0), size=(iw, ih))
            else:
                RoundedRectangle(texture=_cover_gradient(self.item["name"]), pos=self.pos, size=self.size, radius=[dp(6)])
                Color(1, 1, 1, 0.10)
                Line(rounded_rectangle=[x, y, w, h, dp(6)], width=dp(1))
            # franja inferior con la tienda + punto de "necesita archivos"
            Color(0, 0, 0, 0.38)
            RoundedRectangle(pos=(x, y), size=(w, dp(20)), radius=[0, 0, dp(6), dp(6)])
            if _eshop_needs(self.item):
                Color(1.0, 0.72, 0.15, 1)
            else:
                Color(0.30, 0.85, 0.45, 1)
            Ellipse(pos=(x + w - dp(14), y + dp(6)), size=(dp(8), dp(8)))
            if self.selected:
                Color(SEL_CYAN[0], SEL_CYAN[1], SEL_CYAN[2], 0.30)
                RoundedRectangle(pos=(x - dp(6), y - dp(6)), size=(w + dp(12), h + dp(12)), radius=[dp(10)])
                Color(*SEL_CYAN)
                Line(rounded_rectangle=[x - dp(4), y - dp(4), w + dp(8), h + dp(8), dp(8)], width=dp(3))
        if tex is None:
            self._title.font_size = dp(13)
            self._title.size = (w - pad * 2, h * 0.55)
            self._title.pos = (x + pad, y + h * 0.28)
        else:
            self._title.font_size = dp(10)
            self._title.size = (w - pad * 2, h * 0.20)
            self._title.pos = (x + pad, y + dp(21))
        self._title.max_lines = 2
        self._title.text_size = self._title.size
        self._title.opacity = 0 if boxart else 1
        self._store.size = (w - dp(28), dp(20))
        self._store.text_size = self._store.size
        self._store.pos = (x + pad, y)


class DrawerCell(ButtonBehavior, Widget):
    selected = BooleanProperty(False)

    def __init__(self, item, **kwargs):
        super().__init__(**kwargs)
        self.item = item
        self.size_hint = (None, None)
        self._lbl = Label(text=item.get("name", ""), font_size=dp(12), color=TEXT_MAIN, halign="center",
                          valign="top", size_hint=(None, None), max_lines=2)
        self.add_widget(self._lbl)
        self.bind(pos=self._redraw, size=self._redraw, selected=self._redraw)

    def _redraw(self, *a):
        self.canvas.before.clear()
        x, y = self.pos
        w, h = self.size
        tile = w * 0.80
        tx, ty = x + (w - tile) / 2.0, y + h - tile - dp(4)
        with self.canvas.before:
            if self.selected:
                Color(SEL_CYAN[0], SEL_CYAN[1], SEL_CYAN[2], 0.28)
                RoundedRectangle(pos=(tx - dp(7), ty - dp(7)), size=(tile + dp(14), tile + dp(14)), radius=[dp(10)])
                Color(*SEL_CYAN)
                Line(rounded_rectangle=[tx - dp(5), ty - dp(5), tile + dp(10), tile + dp(10), dp(8)], width=dp(2.6))
            Color(0, 0, 0, 0.16)
            RoundedRectangle(pos=(tx + dp(2), ty - dp(3)), size=(tile, tile), radius=[dp(6)])
            Color(*self.item.get("color", [0.15, 0.35, 0.75, 1]))
            RoundedRectangle(pos=(tx, ty), size=(tile, tile), radius=[dp(6)])
            factor = 0.72 if self.item.get("pkg") and not is_pc_mode() else 0.48
            draw_icon_on(self.canvas.before, self.item.get("icon", "android_app"), tx + tile / 2.0,
                         ty + tile / 2.0, size=tile * factor, pkg=self.item.get("pkg"))
        self._lbl.color = TEXT_MAIN
        self._lbl.size = (w, dp(30))
        self._lbl.text_size = self._lbl.size
        self._lbl.pos = (x, ty - dp(34))


class CaptureCell(ButtonBehavior, Widget):
    selected = BooleanProperty(False)

    def __init__(self, path, **kwargs):
        super().__init__(**kwargs)
        self.path = path
        self.size_hint = (None, None)
        self._img = AsyncImage(source=path, fit_mode="cover", size_hint=(None, None))
        self.add_widget(self._img)
        self.bind(pos=self._redraw, size=self._redraw, selected=self._redraw)

    def _redraw(self, *a):
        self._img.pos = self.pos
        self._img.size = self.size
        self.canvas.after.clear()
        if self.selected:
            with self.canvas.after:
                Color(*SEL_CYAN)
                Line(rectangle=[self.x - dp(2), self.y - dp(2), self.width + dp(4), self.height + dp(4)], width=dp(3))


def _captures_from_mediastore():
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Media = autoclass("android.provider.MediaStore$Images$Media")
        cr = PythonActivity.mActivity.getContentResolver()
        cur = cr.query(Media.EXTERNAL_CONTENT_URI, ["_data", "date_modified"], "_data LIKE ?",
                       ["%Screenshot%"], "date_modified DESC")
        res = []
        if cur is not None:
            while cur.moveToNext() and len(res) < 150:
                res.append((float(cur.getLong(1)), str(cur.getString(0))))
            cur.close()
        return res
    except Exception as e:
        print(f"No se pudo consultar MediaStore: {e}")
        return []


def list_captures(limit=150):
    """Capturas: carpeta de NXDeck + capturas del sistema (Pictures/Screenshots, DCIM/Screenshots)."""
    if IS_PC:
        home = os.path.expanduser("~")
        dirs = [os.path.join(home, "Pictures", "NXDeck"), os.path.join(home, "Pictures", "Screenshots")]
    else:
        root = "/storage/emulated/0"
        dirs = [root + "/Pictures/NXDeck", root + "/Pictures/Screenshots",
                root + "/DCIM/Screenshots", root + "/DCIM/Screenshot"]
    out = []
    for d in dirs:
        try:
            for fn in os.listdir(d):
                if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    p = os.path.join(d, fn)
                    out.append((os.path.getmtime(p), p))
        except Exception:
            pass
    if not out and not IS_PC:
        out = _captures_from_mediastore()
    out.sort(reverse=True)
    return [p for _, p in out[:limit]]


# ── Base: pantalla con cuadricula navegable (teclado / mando / toque) ────────
class _GridScreen(Screen):
    TITLE = ""
    CELL_DP = 130          # ancho objetivo de cada celda
    CELL_ASPECT = 1.0      # alto / ancho
    EMPTY_TEXT = "No hay nada para mostrar"
    HINT = "(A) Abrir    (B) Volver"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._sel = 0
        self._cells = []
        self._items = []
        self._built_cols = 0
        self._build_base()
        Window.bind(on_key_down=self._key)
        Window.bind(on_joy_button_down=self._joy_down, on_joy_hat=self._joy_hat, on_joy_axis=self._joy_axis)
        self._stick_cooldown = 0.0

    # ── construccion ─────────────────────────────────────────────────────
    def _build_base(self):
        self._stack = FloatLayout()
        self.add_widget(self._stack)
        col = BoxLayout(orientation="vertical", size_hint=(1, 1))
        with col.canvas.before:
            self._bg_col = Color(*BG)
            self._bg = Rectangle(pos=col.pos, size=col.size)
        col.bind(pos=lambda *a: setattr(self._bg, "pos", col.pos), size=lambda *a: setattr(self._bg, "size", col.size))
        self._col = col

        head = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(56),
                         padding=[dp(24), dp(8), dp(24), dp(8)], spacing=dp(10))
        self._title = Label(text=self.TITLE, font_size=dp(22), bold=True, color=TEXT_MAIN, halign="left",
                            valign="middle", size_hint=(None, 1), width=dp(200))
        self._title.bind(size=lambda inst, v: setattr(inst, "text_size", v))
        head.add_widget(self._title)
        self._head_extra = BoxLayout(orientation="horizontal", size_hint=(1, 1), spacing=dp(8))
        head.add_widget(self._head_extra)
        self._btn_back = Button(text="Volver", size_hint=(None, 1), width=dp(110), bold=True,
                                background_normal="", background_color=SEL_CYAN, color=WHITE)
        self._btn_back.bind(on_release=lambda *a: self._go_back())
        head.add_widget(self._btn_back)
        col.add_widget(head)

        self._scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False, bar_width=dp(4))
        self._grid = GridLayout(cols=4, spacing=dp(14), padding=[dp(24), dp(10), dp(24), dp(16)],
                                size_hint=(1, None))
        def _fit_grid(*a):
            self._grid.height = max(self._grid.minimum_height, self._scroll.height)
        self._grid.bind(minimum_height=_fit_grid)
        self._scroll.bind(height=_fit_grid)
        self._scroll.add_widget(self._grid)
        col.add_widget(self._scroll)

        foot = BoxLayout(orientation="vertical", size_hint=(1, None), height=dp(78),
                         padding=[dp(24), dp(4), dp(24), dp(6)])
        self._info1 = Label(text="", font_size=dp(16), bold=True, color=TEXT_MAIN, halign="left", valign="middle",
                            size_hint=(1, None), height=dp(26), shorten=True, shorten_from="right")
        self._info2 = Label(text="", font_size=dp(12), color=TEXT_SUB, halign="left", valign="middle",
                            size_hint=(1, None), height=dp(24), shorten=True, shorten_from="right")
        self._hint = Label(text=self.HINT, font_size=dp(11), color=TEXT_SUB, halign="right", valign="middle",
                           size_hint=(1, None), height=dp(20))
        for l in (self._info1, self._info2, self._hint):
            l.bind(size=lambda inst, v: setattr(inst, "text_size", v))
            foot.add_widget(l)
        col.add_widget(foot)
        self._stack.add_widget(col)

    def apply_theme(self):
        self._bg_col.rgba = BG
        self._title.color = TEXT_MAIN
        self._info1.color = TEXT_MAIN
        self._info2.color = TEXT_SUB
        self._hint.color = TEXT_SUB
        self._btn_back.background_color = SEL_CYAN

    # ── contenido (lo definen las subclases) ─────────────────────────────
    def get_items(self):
        return []

    def make_cell(self, item, w, h):
        raise NotImplementedError

    def on_select(self, item):
        pass

    def activate(self, item):
        pass

    def on_extra(self, kind):
        pass

    def modal_input(self, kind):
        return False

    # ── logica comun ─────────────────────────────────────────────────────
    def _populate(self, keep_sel=False):
        self._grid.clear_widgets()
        self._cells = []
        self._items = self.get_items()
        W = Window.width
        pad = dp(24) * 2
        gap = dp(14)
        cols = max(2, int((W - pad + gap) / (dp(self.CELL_DP) + gap)))
        cw = (W - pad - gap * (cols - 1)) / float(cols)
        ch = cw * self.CELL_ASPECT
        self._grid.cols = cols
        self._built_cols = cols
        for i, it in enumerate(self._items):
            c = self.make_cell(it, cw, ch)
            c.bind(on_release=lambda cell, idx=i: self._tap(idx))
            self._cells.append(c)
            self._grid.add_widget(c)
        if not keep_sel:
            self._sel = 0
        self._sel = max(0, min(self._sel, len(self._cells) - 1))
        if self._cells:
            self._select(self._sel, scroll=False)
        else:
            self._info1.text = self.EMPTY_TEXT
            self._info2.text = ""

    def _select(self, idx, scroll=True):
        if not self._cells:
            return
        for c in self._cells:
            c.selected = False
        self._sel = max(0, min(idx, len(self._cells) - 1))
        cell = self._cells[self._sel]
        cell.selected = True
        self.on_select(self._items[self._sel])
        if scroll:
            try:
                self._scroll.scroll_to(cell, padding=dp(40), animate=True)
            except Exception:
                pass

    def _tap(self, idx):
        if idx == self._sel:
            self.activate(self._items[idx])
        else:
            play_sound("moverse entre tarjetas.wav")
            self._select(idx)

    def _move(self, dx, dy):
        n = len(self._cells)
        if not n:
            return
        cols = max(1, self._built_cols)
        new = self._sel + dx + dy * cols
        if dy > 0 and new >= n and self._sel < n - 1 and (self._sel // cols) < ((n - 1) // cols):
            new = n - 1
        new = max(0, min(n - 1, new))
        if new != self._sel:
            play_sound("moverse entre tarjetas.wav")
            self._select(new)

    def _go_back(self):
        play_sound("back")
        if self.manager:
            self.manager.current = home_screen_name()

    def _input(self, kind):
        if self.modal_input(kind):
            return
        if kind == "left":
            self._move(-1, 0)
        elif kind == "right":
            self._move(1, 0)
        elif kind == "up":
            self._move(0, -1)
        elif kind == "down":
            self._move(0, 1)
        elif kind == "ok":
            if self._cells:
                self.activate(self._items[self._sel])
        elif kind == "back":
            self._go_back()
        else:
            self.on_extra(kind)

    def _active(self):
        return not self.manager or self.manager.current == self.name

    def _key(self, window, key, scancode, codepoint, modifier):
        if not self._active():
            return False
        if key in (276, ord('a'), 1073741930):
            kind = "left"
        elif key in (275, ord('d'), 1073741931):
            kind = "right"
        elif key in (273, ord('w'), 1073741928):
            kind = "up"
        elif key in (274, ord('s'), 1073741929):
            kind = "down"
        elif key in (13, ord('z'), ord(' '), 1073741925):
            kind = "ok"
        elif key in (27, 1073741924):
            kind = "back"
        elif key in (ord('q'), 1073741939):
            kind = "lb"
        elif key in (ord('e'), 1073741940):
            kind = "rb"
        elif key in (ord('y'), 1073741921):
            kind = "y"
        else:
            return False
        self._input(kind)
        return True

    def _joy_down(self, window, stickid, buttonid):
        buttonid = joy_canon(buttonid)
        if not self._active():
            return
        kind = {0: "ok", 1: "back", 3: "y", 4: "lb", 5: "rb", 11: "up", 12: "down", 13: "left", 14: "right"}.get(buttonid)
        if kind:
            self._input(kind)

    def _joy_hat(self, window, stickid, hatid, value):
        if not self._active():
            return
        x, y = value
        if x < 0:
            self._input("left")
        elif x > 0:
            self._input("right")
        if y > 0:
            self._input("up")
        elif y < 0:
            self._input("down")

    def _joy_axis(self, window, stickid, axisid, value):
        if not self._active():
            return
        norm = value / 32768.0 if abs(value) > 1.5 else float(value)
        if abs(norm) < 0.55:
            return
        now = Clock.get_time()
        if now - self._stick_cooldown < 0.18:
            return
        self._stick_cooldown = now
        if axisid == 0:
            self._input("left" if norm < 0 else "right")
        elif axisid == 1:
            self._input("up" if norm < 0 else "down")

    def _flash(self, text, secs=2.2):
        self._info2.text = text
        Clock.unschedule(self._restore_info)
        Clock.schedule_once(self._restore_info, secs)

    def _restore_info(self, dt=0):
        if self._cells:
            self.on_select(self._items[self._sel])

    def on_enter(self):
        self.apply_theme()
        self._populate()
        Window.unbind(size=self._on_size)
        Window.bind(size=self._on_size)

    def on_leave(self):
        Window.unbind(size=self._on_size)

    def _on_size(self, *a):
        Clock.unschedule(self._repop)
        Clock.schedule_once(self._repop, 0.15)

    def _repop(self, dt=0):
        if self._active():
            self._populate(keep_sel=True)


def _eshop_matches(item, q):
    """q ya viene normalizado (sin acentos, minúsculas). Cada palabra debe aparecer en nombre, tienda o requisito."""
    if not q:
        return True
    kind = "oficial google play" if item["kind"] == KIND_OFFICIAL else "comunitario port github"
    hay = _norm_text(" ".join([item["name"], _eshop_store(item["url"]), item["req"], kind]))
    return all(tok in hay for tok in q.split())


class EshopScreen(_GridScreen):
    TITLE = "eShop"
    CELL_DP = 128
    CELL_ASPECT = 1.30
    EMPTY_TEXT = "El catálogo está vacío"
    HINT = "(A) Abrir enlace    (LB/RB) Filtrar    (B) Volver    ·    Tocá el buscador para escribir"
    FILTERS = [("all", "Todos"), ("comunitario", "Comunitarios"), ("oficial", "Oficiales")]

    def __init__(self, **kwargs):
        self._filter = "all"
        self._query = ""
        self._tabs = {}
        super().__init__(**kwargs)
        for key, label in self.FILTERS:
            b = Button(text=label, bold=True, font_size=dp(12), size_hint=(None, 1), width=dp(104),
                       background_normal="", background_color=(0, 0, 0, 0))
            b.bind(on_release=lambda btn, k=key: self._set_filter(k))
            self._head_extra.add_widget(b)
            self._tabs[key] = b
        self._btn_dl = Button(
            text="Bajar carátulas",
            bold=True,
            font_size=dp(12),
            size_hint=(None, 1),
            width=dp(140),
            background_normal="",
            background_color=NGRN,
            color=WHITE,
        )
        self._btn_dl.bind(on_release=lambda *a: self._start_cover_download())
        self._head_extra.add_widget(self._btn_dl)
        self._head_extra.add_widget(Widget())

        # Buscador (fila propia debajo del encabezado)
        row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(46),
                        padding=[dp(24), dp(2), dp(24), dp(4)], spacing=dp(8))
        self._search = TextInput(
            hint_text="Buscar juego, motor, consola o tienda…", multiline=False, write_tab=False,
            font_size=dp(14), padding=[dp(12), dp(11)], size_hint=(1, 1),
        )
        self._search.bind(text=self._on_search_text)
        self._search.bind(on_text_validate=self._on_search_validate)
        row.add_widget(self._search)
        btn_clear = Button(text="Borrar", size_hint=(None, 1), width=dp(84), bold=True, font_size=dp(12),
                           background_normal="", background_color=(0, 0, 0, 0.18), color=TEXT_MAIN)
        btn_clear.bind(on_release=lambda *a: self._clear_search())
        row.add_widget(btn_clear)
        self._search_row = row
        self._col.add_widget(row, index=2)   # entre el encabezado y la grilla
        self._paint_tabs()

    # ── buscador ─────────────────────────────────────────────────────────
    def _on_search_text(self, *a):
        Clock.unschedule(self._apply_search)
        Clock.schedule_once(self._apply_search, 0.2)

    def _apply_search(self, dt=0):
        self._query = _norm_text(self._search.text)
        self._populate()
        try:
            self._scroll.scroll_y = 1
        except Exception:
            pass

    def _on_search_validate(self, *a):
        self._search.focus = False
        self._apply_search()

    def _clear_search(self):
        play_sound("Enter & Back.wav")
        self._search.text = ""
        self._search.focus = False
        self._apply_search()

    def _key(self, window, key, scancode, codepoint, modifier):
        s = getattr(self, "_search", None)
        if s is not None and s.focus:
            if self._active() and key == 27:
                s.focus = False
                return True
            return False   # mientras se escribe, las teclas son del buscador
        return super()._key(window, key, scancode, codepoint, modifier)

    # ── tabs / contenido ─────────────────────────────────────────────────
    def _paint_tabs(self):
        for key, b in self._tabs.items():
            on = (key == self._filter)
            b.background_color = SEL_CYAN if on else (0, 0, 0, 0.10)
            b.color = WHITE if on else TEXT_MAIN

    def apply_theme(self):
        super().apply_theme()
        self._paint_tabs()

    def get_items(self):
        return [i for i in ESHOP_ITEMS
                if (self._filter == "all" or i["kind"] == self._filter) and _eshop_matches(i, self._query)]

    def _populate(self, keep_sel=False):
        self.EMPTY_TEXT = (f"Sin resultados para \"{self._search.text.strip()}\"" if self._query
                           else "El catálogo está vacío")
        super()._populate(keep_sel)
        self._title.text = f"eShop · {len(self._items)}"

    def make_cell(self, item, w, h):
        return EshopCover(item, size=(w, h))

    def on_select(self, item):
        kind = "Port comunitario" if item["kind"] == KIND_COMMUNITY else "Versión oficial"
        self._info2.text = f"{kind}  ·  {_eshop_store(item['url'])}  ·  {item['req']}"
        self._info1.text = item["name"] + ("   (necesita archivos del juego)" if _eshop_needs(item) else "")

    def activate(self, item):
        play_sound("Run Title.wav")
        open_url(item["url"])
        self._flash("Abriendo " + _eshop_store(item["url"]) + "…")

    def _set_filter(self, key):
        if key == self._filter:
            return
        play_sound("Enter & Back.wav")
        self._filter = key
        self._paint_tabs()
        self._populate()
        try:
            self._scroll.scroll_y = 1
        except Exception:
            pass

    def on_extra(self, kind):
        keys = [k for k, _ in self.FILTERS]
        if kind in ("lb", "rb"):
            i = keys.index(self._filter) + (1 if kind == "rb" else -1)
            self._set_filter(keys[i % len(keys)])

    # ── carátulas ────────────────────────────────────────────────────────
    def _cover_arrived(self, item):
        """Llegó una carátula: se refresca solo esa tarjeta (así van apareciendo mientras baja)."""
        _invalidate_cover_cache(_eshop_slug(item["name"]))
        for c in self._cells:
            if getattr(c, "item", None) is item:
                c._redraw()
                break

    def _start_cover_download(self):
        if getattr(self, "_downloading_covers", False):
            return
        self._downloading_covers = True
        self._btn_dl.disabled = True
        self._btn_dl.text = "Bajando..."
        Clock.unschedule(self._restore_info)
        self._info2.text = f"Buscando carátulas en internet (0/{len(ESHOP_ITEMS)})..."

        def on_prog(done, total, ok, fail, current_name):
            if self._active():
                cur = f" · {current_name}" if current_name else ""
                self._info2.text = f"Carátulas: {done}/{total} · Listas: {ok} · Sin imagen: {fail}{cur}"

        def on_done(ok, fail, total):
            self._downloading_covers = False
            self._btn_dl.disabled = False
            self._btn_dl.text = "Bajar carátulas"
            if self._active():
                err = _cover_last_error()
                if fail and err:
                    self._info2.text = f"Carátulas: {ok}/{total} listas. Error más común: {err}"
                    Clock.schedule_once(self._restore_info, 12.0)
                else:
                    self._info2.text = f"Carátulas: {ok}/{total} listas ({fail} sin coincidencia)."
                    Clock.schedule_once(self._restore_info, 4.0)

        download_eshop_covers_from_web(on_progress=on_prog, on_done=on_done, on_cover=self._cover_arrived)

    def _auto_covers(self, dt=0):
        """Una vez por sesión, baja solas las carátulas que falten."""
        global _COVERS_AUTO_TRIED
        if _COVERS_AUTO_TRIED or not self._active():
            return
        _COVERS_AUTO_TRIED = True
        try:
            d = _covers_dir()
            if d and any(not _cover_file_exists(i, d) for i in ESHOP_ITEMS):
                self._start_cover_download()
        except Exception as e:
            print(f"Auto carátulas: {e}")

    def on_enter(self):
        super().on_enter()
        self._paint_tabs()
        if not _COVERS_AUTO_TRIED:
            Clock.schedule_once(self._auto_covers, 0.8)

    def on_leave(self):
        try:
            self._search.focus = False
        except Exception:
            pass
        super().on_leave()


class AppDrawerScreen(_GridScreen):
    TITLE = "Todas las apps"
    CELL_DP = 92
    CELL_ASPECT = 1.18
    EMPTY_TEXT = "Todavía no agregaste apps. Tocá Importar para sumar las que quieras."
    HINT = "(A) Abrir    (Y) Importar apps    (B) Volver"

    def get_items(self):
        cfg = _get_app_config()
        imported = cfg.get("imported_apps") or []
        hidden = set(cfg.get("hidden_apps") or [])
        out, seen = [], set()
        for g in list(DEFAULT_GAMES) + list(imported):
            pkg = g.get("pkg") or ""
            base = pkg.split("/", 1)[0]
            key = g.get("pkg") or g.get("name")
            if key in hidden or base in hidden or (base and base in seen):
                continue
            if base:
                seen.add(base)
            out.append(apply_custom_name(g))
        out.sort(key=lambda g: (g.get("name") or "").lower())
        return out

    def make_cell(self, item, w, h):
        return DrawerCell(item, size=(w, h))

    def on_select(self, item):
        self._info1.text = item.get("name", "")
        ms = (_get_app_config().get("playtime_ms") or {}).get(_stat_key(item), 0)
        self._info2.text = (f"{format_playtime(ms)} jugados" if (not IS_PC and ms >= 60000) else "")

    def activate(self, item):
        play_sound("Run Title.wav")
        launch(item)
        Clock.schedule_once(lambda dt: setattr(self.manager, "current", home_screen_name()) if self.manager else None, 0.4)

    def on_extra(self, kind):
        if kind == "y":
            launch({"action": "import_apps"})


class CapturesScreen(_GridScreen):
    TITLE = "Capturas"
    CELL_DP = 170
    CELL_ASPECT = 0.62
    EMPTY_TEXT = "Todavía no hay capturas. Las capturas de pantalla del teléfono aparecen acá."
    HINT = "(A) Ver    (Y) Abrir Galería    (B) Volver"

    def __init__(self, **kwargs):
        self._viewer = None
        self._view_idx = 0
        super().__init__(**kwargs)
        b = Button(text="Abrir Galería", bold=True, font_size=dp(13), size_hint=(None, 1), width=dp(150),
                   background_normal="", background_color=(0, 0, 0, 0.12), color=TEXT_MAIN)
        b.bind(on_release=lambda *a: self._open_gallery())
        self._head_extra.add_widget(Widget())
        self._head_extra.add_widget(b)
        self._btn_gallery = b

    def apply_theme(self):
        super().apply_theme()
        try:
            self._btn_gallery.color = TEXT_MAIN
        except Exception:
            pass

    def get_items(self):
        return list_captures()

    def make_cell(self, item, w, h):
        return CaptureCell(item, size=(w, h))

    def on_select(self, item):
        self._info1.text = os.path.basename(item)
        try:
            ts = datetime.datetime.fromtimestamp(os.path.getmtime(item)).strftime("%d/%m/%Y %H:%M")
        except Exception:
            ts = ""
        self._info2.text = f"{ts}    ·    {self._sel + 1} de {len(self._items)}"

    def activate(self, item):
        self._open_viewer(self._sel)

    def _open_gallery(self):
        launch({"name": "Fotos", "pkg": "com.google.android.apps.photos", "pc": "explorer"})

    def on_extra(self, kind):
        if kind == "y":
            self._open_gallery()

    # ── visor a pantalla completa ────────────────────────────────────────
    def _open_viewer(self, idx):
        if not self._items:
            return
        self._close_viewer()
        v = _Scrim(size_hint=(1, 1))
        with v.canvas.before:
            Color(0, 0, 0, 1)
            bg = Rectangle(pos=v.pos, size=v.size)
        v.bind(pos=lambda *a: setattr(bg, "pos", v.pos), size=lambda *a: setattr(bg, "size", v.size))
        self._view_img = UixImage(source=self._items[idx], fit_mode="contain", size_hint=(1, 1))
        v.add_widget(self._view_img)
        self._view_lbl = Label(text="", font_size=dp(13), color=(1, 1, 1, 0.85), size_hint=(1, None), height=dp(28),
                               pos_hint={"x": 0, "y": 0.01})
        v.add_widget(self._view_lbl)
        self._viewer = v
        self._view_idx = idx
        self._stack.add_widget(v)
        self._view_label()

    def _view_label(self):
        self._view_lbl.text = f"{self._view_idx + 1} / {len(self._items)}    (Izq / Der: cambiar    B: cerrar)"

    def _view_move(self, d):
        n = len(self._items)
        if not n:
            return
        self._view_idx = (self._view_idx + d) % n
        self._view_img.source = self._items[self._view_idx]
        self._sel = self._view_idx
        self._view_label()

    def _close_viewer(self):
        if self._viewer is not None:
            try:
                self._stack.remove_widget(self._viewer)
            except Exception:
                pass
        self._viewer = None
        if self._cells:
            self._select(self._sel)

    def modal_input(self, kind):
        if self._viewer is None:
            return False
        if kind in ("left", "up", "lb"):
            self._view_move(-1)
        elif kind in ("right", "down", "rb"):
            self._view_move(1)
        elif kind in ("back", "ok"):
            self._close_viewer()
        return True

    def on_enter(self):
        super().on_enter()
        if not IS_PC:
            try:
                from android.permissions import request_permissions
                request_permissions(["android.permission.READ_MEDIA_IMAGES",
                                     "android.permission.READ_EXTERNAL_STORAGE"])
            except Exception:
                pass

    def on_leave(self):
        self._close_viewer()
        super().on_leave()

    def refresh_if_active(self):
        """Se llama al volver a la app (por ejemplo, despues de conceder el permiso de fotos)."""
        if self._active():
            self._populate(keep_sel=True)



# ─────────────────────────────────────────────────────────────────────────────
# PANTALLA DE IMPORTAR APPS
# ─────────────────────────────────────────────────────────────────────────────

class ImportAppsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._installed = []
        self._view = []          # lo que se ve en la lista (instaladas filtradas por el buscador)
        self._selected_idx = 0
        self._rows = []
        self._scan_id = 0
        self._found = {"psp": 0, "nsw": 0, "ghb": 0}
        self._nfold = {"psp": 0, "nsw": 0, "ghb": 0}
        self._build()
        Window.bind(on_key_down=self._key, on_joy_button_down=self._joy_down, on_joy_hat=self._joy_hat)

    # ── construccion ──────────────────────────────────────────────────────
    def _build(self):
        root = FloatLayout()
        with root.canvas.before:
            self._bg_col = Color(*BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *a: setattr(self._bg, "pos", root.pos),
                  size=lambda *a: setattr(self._bg, "size", root.size))

        top = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(56),
                        padding=[dp(24), dp(10)], pos_hint={"top": 1})
        self._title = Label(text="Importar Aplicaciones Instaladas", font_size=dp(18), bold=True,
                            color=TEXT_MAIN, halign="left", valign="middle")
        self._title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        top.add_widget(self._title)

        btn_back = Button(text="(B) Volver", size_hint=(None, 1), width=dp(130),
                          background_normal="", background_color=SEL_CYAN, color=WHITE, bold=True)
        btn_back.bind(on_release=lambda *a: self._go_back())
        top.add_widget(btn_back)
        root.add_widget(top)

        self._info = Label(
            text="", font_size=dp(13), color=TEXT_SUB, size_hint=(0.88, None), height=dp(34),
            pos_hint={"center_x": 0.5, "top": 0.89}, halign="center", valign="middle",
        )
        self._info.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self._info)

        self._scroll = ScrollView(size_hint=(0.88, None), pos_hint={"center_x": 0.5}, height=dp(180))
        self._list_box = GridLayout(cols=1, spacing=dp(8), size_hint_y=None, padding=[dp(8), dp(8)])
        self._list_box.bind(minimum_height=self._list_box.setter("height"))
        self._scroll.add_widget(self._list_box)
        root.add_widget(self._scroll)

        # Barra inferior: añadir por paquete + reescanear
        bottom = BoxLayout(orientation="horizontal", size_hint=(0.88, None), height=dp(46),
                           spacing=dp(8), pos_hint={"center_x": 0.5}, y=dp(10))
        self._pkg_input = TextInput(
            hint_text="Buscar por nombre (ej: Moonlight) o paquete (ej: com.limelight)", multiline=False,
            write_tab=False, font_size=dp(14), padding=[dp(10), dp(12)],
        )
        self._pkg_input.bind(on_text_validate=lambda *a: self._add_manual())
        self._pkg_input.bind(text=self._on_query)
        bottom.add_widget(self._pkg_input)

        btn_add = Button(text="+ Añadir", size_hint=(None, 1), width=dp(110),
                         background_normal="", background_color=NGRN, color=WHITE, bold=True)
        btn_add.bind(on_release=lambda *a: self._add_manual())
        bottom.add_widget(btn_add)

        btn_rescan = Button(text="Reescanear", size_hint=(None, 1), width=dp(120),
                            background_normal="", background_color=SEL_CYAN, color=WHITE, bold=True)
        btn_rescan.bind(on_release=lambda *a: self._scan_apps())
        bottom.add_widget(btn_rescan)

        # Fila de juegos: PSP (PPSSPP) y Switch (Eden)
        roms = BoxLayout(orientation="horizontal", size_hint=(0.88, None), height=dp(40),
                         spacing=dp(8), pos_hint={"center_x": 0.5}, y=dp(64))
        for text, col, fn in (
            ("Carpeta PSP", (0.45, 0.32, 0.80, 1), lambda *a: self._pick_rom("psp")),
            ("Carpeta Switch", (0.80, 0.20, 0.25, 1), lambda *a: self._pick_rom("nsw")),
            ("Carpeta GameHub", (0.16, 0.52, 0.34, 1), lambda *a: self._pick_rom("ghb")),
            ("Añadir todos", (0.30, 0.30, 0.36, 1), lambda *a: self._add_all_roms(None)),
        ):
            bt = Button(text=text, background_normal="", background_color=col, color=WHITE, bold=True,
                        font_size=dp(14))
            bt.bind(on_release=fn)
            roms.add_widget(bt)
        root.add_widget(roms)

        def _lay(*a):
            self._scroll.y = dp(112)
            self._scroll.height = max(dp(90), root.height * 0.76 - dp(112))
        root.bind(size=_lay)
        _lay()
        root.add_widget(bottom)

        self.add_widget(root)

    def apply_theme(self):
        self._bg_col.rgba = BG
        self._title.color = TEXT_MAIN
        self._info.color = TEXT_SUB
        self._populate()

    def on_enter(self):
        play_sound("enter-User.wav")
        self._scan_apps()

    # ── escaneo (en segundo plano) ────────────────────────────────────────
    def _scan_apps(self):
        self._scan_id += 1
        sid = self._scan_id
        pc = is_pc_mode()
        self._info.text = "Escaneando aplicaciones..."

        def worker():
            try:
                if pc:
                    apps = [
                        _make_app_entry("com.android.chrome", "Google Chrome"),
                        _make_app_entry("com.google.android.youtube", "YouTube"),
                        _make_app_entry("com.spotify.music", "Spotify"),
                    ]
                    for a in apps:
                        a["pc"] = {"com.android.chrome": "https://google.com",
                                   "com.google.android.youtube": "https://youtube.com",
                                   "com.spotify.music": "https://open.spotify.com"}[a["pkg"]]
                    diag = ["modo PC"]
                else:
                    apps, diag = scan_installed_apps()
                    have = {a["pkg"] for a in apps}
                    for sysname in ("psp", "nsw", "ghb"):
                        folders = list(_get_app_config().get(sysname + "_folders") or [])
                        found = 0
                        for tree in folders:
                            roms, perr = scan_rom_folder(sysname, tree)
                            if perr:
                                diag.append(f"{sysname}: {perr}")
                            for r in roms:
                                if r["pkg"] not in have:
                                    apps.append(r)
                                    have.add(r["pkg"])
                                    found += 1
                        self._nfold[sysname] = len(folders)
                        self._found[sysname] = found
            except Exception as e:
                apps, diag = [], [f"scan: {e}"]
            Clock.schedule_once(lambda dt: self._apply_scan(sid, apps, diag), 0)
            try:
                fetch_psp_covers_async(
                    [a for a in apps if _rom_info(a)], force=True,
                    on_done=lambda n: setattr(self._info, "text", f"Carátulas nuevas: {n}" if n else "No se encontraron carátulas nuevas (revisá la conexión)"))
            except Exception as e:
                print(f"covers: {e}")

        threading.Thread(target=worker, daemon=True).start()

    def _apply_scan(self, sid, apps, diag):
        if sid != self._scan_id:
            return
        cfg = _get_app_config()
        scanned = {_pkg_base(a["pkg"]) for a in apps}
        # las ya importadas que no salieron en el escaneo (ej: añadidas a mano) siguen visibles
        extras = [x for x in (cfg.get("imported_apps") or []) if _pkg_base(x.get("pkg")) not in scanned]
        self._installed = list(apps) + extras
        self._selected_idx = 0
        if apps:
            psp_note = ""
            for sysname, exts in (("psp", ".iso .cso .zso .pbp .chd"), ("nsw", ".nsp .xci"),
                                  ("ghb", "archivos .txt/.steam/.iso con el ID adentro")):
                if self._nfold[sysname]:
                    lab = ROM_SYSTEMS[sysname]["label"]
                    psp_note += (f" Juegos de {lab}: {self._found[sysname]}." if self._found[sysname] else
                                 f" No encontré juegos de {lab} en la carpeta ({exts}).")
            self._info.text = f"{len(apps)} aplicaciones encontradas.{psp_note} Buscá por nombre abajo o elegí las que querés ver en el menú."
        else:
            self._info.text = ("No se encontraron aplicaciones.  " + " | ".join(diag))[:260]
        self._populate()

    # ── lista ─────────────────────────────────────────────────────────────
    def _imported_bases(self):
        cfg = _get_app_config()
        return {_pkg_base(x.get("pkg")) for x in (cfg.get("imported_apps") or [])}

    @staticmethod
    def _matches(app_item, q):
        """q ya viene normalizado. Cada palabra tiene que estar en el nombre o en el paquete."""
        if not q:
            return True
        hay = (_norm_text(app_item.get("name", "")) + " " + _norm_text(_pkg_base(app_item.get("pkg")))
               + " " + _norm_text(_rom_label(app_item)))
        return all(tok in hay for tok in q.split())

    def _on_query(self, *a):
        Clock.unschedule(self._apply_query)
        Clock.schedule_once(self._apply_query, 0.15)

    def _apply_query(self, dt=0):
        self._selected_idx = 0
        self._populate()
        raw = (self._pkg_input.text or "").strip()
        if raw:
            n = len(self._view)
            if n:
                self._info.text = f"{n} resultado(s) para \"{raw}\". Enter o + Añadir suma la primera."
            else:
                self._info.text = "Sin resultados. Si escribís el paquete completo (ej: com.limelight) y está instalada, tocá + Añadir."
        elif self._installed:
            self._info.text = f"{len(self._installed)} aplicaciones. Buscá por nombre abajo o elegí las que querés ver en el menú."
        try:
            self._scroll.scroll_y = 1
        except Exception:
            pass

    def _populate(self):
        self._list_box.clear_widgets()
        self._rows = []
        imported = self._imported_bases()
        q = _norm_text(self._pkg_input.text)
        self._view = [a for a in self._installed if self._matches(a, q)]
        self._selected_idx = max(0, min(self._selected_idx, len(self._view) - 1))

        for idx, app_item in enumerate(self._view):
            is_added = _pkg_base(app_item["pkg"]) in imported
            row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(52),
                            padding=[dp(14), dp(6)], spacing=dp(12))
            with row.canvas.before:
                bg_color = Color(*SURFACE)
                bg_rect = RoundedRectangle(pos=row.pos, size=row.size, radius=[dp(8)])
            row.bind(pos=lambda inst, val, r=bg_rect: setattr(r, "pos", val),
                     size=lambda inst, val, r=bg_rect: setattr(r, "size", val))

            lbl = Label(text=(f"[{_rom_label(app_item)}] " if _rom_info(app_item) else "") + app_item["name"], font_size=dp(15), color=TEXT_MAIN,
                        halign="left", valign="middle", shorten=True, shorten_from="right")
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            row.add_widget(lbl)

            status_btn = Button(
                size_hint=(None, 1), width=dp(135), background_normal="", color=WHITE, bold=True,
            )
            status_btn.bind(on_release=lambda *a, i=idx: self._toggle_app(i))
            row.add_widget(status_btn)

            self._list_box.add_widget(row)
            self._rows.append({"row": row, "bg": bg_color, "lbl": lbl, "btn": status_btn})
            self._style_btn(idx, is_added)

        self._select(self._selected_idx, scroll=False)

    def _style_btn(self, idx, is_added):
        btn = self._rows[idx]["btn"]
        btn.text = "✓ En el menú" if is_added else "+ Añadir"
        btn.background_color = NGRN if is_added else (0.30, 0.30, 0.36, 1)

    def _select(self, idx, scroll=True):
        if not self._rows:
            return
        idx = max(0, min(idx, len(self._rows) - 1))
        self._selected_idx = idx
        for i, r in enumerate(self._rows):
            sel = (i == idx)
            r["bg"].rgba = SEL_CYAN if sel else SURFACE
            r["lbl"].color = WHITE if sel else TEXT_MAIN
            r["lbl"].bold = sel
        if scroll:
            row = self._rows[idx]["row"]
            Clock.schedule_once(lambda dt: self._scroll.scroll_to(row, padding=dp(12), animate=False), 0)

    def _move(self, delta):
        if not self._view:
            return
        play_sound("moverse entre tarjetas.wav")
        self._select(self._selected_idx + delta)

    # ── añadir / quitar ───────────────────────────────────────────────────
    def _import_entry(self, entry):
        """Suma la app al menú. Devuelve False si ya estaba."""
        app = App.get_running_app()
        if not app:
            return False
        base = _pkg_base(entry["pkg"])
        imported = list(app.config_data.get("imported_apps") or [])
        if any(_pkg_base(x.get("pkg")) == base for x in imported):
            return False
        imported.append(dict(entry))
        app.config_data["imported_apps"] = imported
        app.save_config()
        reload_home_screens(self.manager)
        return True

    def _toggle_app(self, idx):
        if idx < 0 or idx >= len(self._view):
            return
        item = self._view[idx]
        app = App.get_running_app()
        if not app:
            return
        base = _pkg_base(item["pkg"])
        imported = list(app.config_data.get("imported_apps") or [])
        if any(_pkg_base(x.get("pkg")) == base for x in imported):
            imported = [x for x in imported if _pkg_base(x.get("pkg")) != base]
            added = False
        else:
            imported.append(dict(item))
            added = True
        app.config_data["imported_apps"] = imported
        app.save_config()
        self._select(idx, scroll=False)
        self._style_btn(idx, added)
        self._info.text = f"{item['name']}: {'añadida al menú' if added else 'quitada del menú'}"
        reload_home_screens(self.manager)

    def _pick_rom(self, sysname):
        play_sound("moverse entre tarjetas.wav")
        lab = ROM_SYSTEMS[sysname]["label"]
        if not is_pc_mode() and not _emu_target(sysname)[0]:
            emu = {"psp": "PPSSPP", "nsw": "Eden", "ghb": "GameHub Lite / BannerHub"}[sysname]
            self._info.text = f"{emu} no está instalado: sin él no se pueden lanzar juegos de {lab} (igual podés importarlos)."
        else:
            self._info.text = f"Elegí la carpeta donde tenés tus juegos de {lab}"
        self._pkg_input.focus = False
        pick_rom_folder(lambda uri, err=None, s_=sysname: self._on_rom_folder(s_, uri, err))

    def _on_rom_folder(self, sysname, uri, err=None):
        if err:
            play_sound("Error.wav")
            self._info.text = err
            return
        if not uri:
            self._info.text = "No se eligió ninguna carpeta"
            return
        app = App.get_running_app()
        if app:
            key = sysname + "_folders"
            folders = list(app.config_data.get(key) or [])
            if uri not in folders:
                folders.append(uri)
                app.config_data[key] = folders
                app.save_config()
        self._pkg_input.text = ""
        self._scan_apps()

    def _add_all_roms(self, sysname=None):
        """Suma al menú todos los juegos (PSP / Switch / GameHub) que se ven en la lista; respeta el buscador."""
        items = [a for a in self._view if _rom_info(a) and (sysname is None or _rom_info(a)[0] == sysname)]
        app = App.get_running_app()
        if not items or not app:
            play_sound("Error.wav")
            self._info.text = "No hay juegos en la lista. Elegí una carpeta con \"Carpeta PSP\", \"Switch\" o \"GameHub\"."
            return
        imported = list(app.config_data.get("imported_apps") or [])
        have = {_pkg_base(x.get("pkg")) for x in imported}
        n = 0
        for it in items:
            base = _pkg_base(it["pkg"])
            if base not in have:
                imported.append(dict(it))
                have.add(base)
                n += 1
        app.config_data["imported_apps"] = imported
        app.save_config()
        reload_home_screens(self.manager)
        self._populate()
        self._info.text = (f"{n} juego(s) añadidos al menú (están en Todas las apps)" if n
                           else "Esos juegos ya estaban en el menú")

    def _add_manual(self):
        """Enter / + Añadir: suma la primera coincidencia por nombre o paquete.
        Si no hay coincidencias y lo escrito parece un paquete, lo valida directo en el sistema."""
        text = (self._pkg_input.text or "").strip()
        if not text:
            play_sound("Error.wav")
            self._info.text = "Escribí el nombre de la app (ej: Moonlight) o su paquete (ej: com.limelight)"
            return
        q = _norm_text(text)
        entry = None
        if self._view:
            # primero una coincidencia exacta (nombre o paquete); si no, la primera de la lista
            for a in self._view:
                if _norm_text(a.get("name")) == q or _pkg_base(a.get("pkg")).lower() == text.lower():
                    entry = a
                    break
            if entry is None:
                entry = self._view[0]
        elif "." in text and " " not in text:
            entry, err = resolve_package_entry(text)
            if err:
                play_sound("Error.wav")
                self._info.text = err
                return
        else:
            play_sound("Error.wav")
            self._info.text = f"No hay ninguna app instalada que se llame \"{text}\""
            return

        added = self._import_entry(entry)
        if not any(_pkg_base(x["pkg"]) == _pkg_base(entry["pkg"]) for x in self._installed):
            self._installed.append(entry)
            self._installed.sort(key=lambda x: str(x.get("name", "")).lower())
        self._pkg_input.text = ""
        self._pkg_input.focus = False
        self._selected_idx = 0
        self._populate()
        self._info.text = f"{entry['name']}: {'añadida al menú' if added else 'ya estaba en el menú'}"

    # ── entrada de teclado / mando ────────────────────────────────────────
    def _key(self, window, key, scancode, codepoint, modifier):
        if self.manager and self.manager.current != "import_apps":
            return False
        if self._pkg_input.focus:
            if key == 27:
                self._pkg_input.focus = False
                return True
            return False
        play_sound("moverse entre tarjetas.wav")
        if key in (274, ord('s')):
            self._move(1)
        elif key in (273, ord('w')):
            self._move(-1)
        elif key in (13, ord('z'), ord(' ')):
            self._toggle_app(self._selected_idx)
        elif key == 27:
            self._go_back()
        else:
            return False
        return True

    def _joy_down(self, window, stickid, buttonid):
        buttonid = joy_canon(buttonid)
        if self.manager and self.manager.current != "import_apps":
            return
        if buttonid == 0:
            self._toggle_app(self._selected_idx)
        elif buttonid == 1:
            self._go_back()
        elif buttonid == 3:
            self._scan_apps()
        elif buttonid == 2:
            self._pick_rom("psp")
        elif buttonid == 5:
            self._pick_rom("nsw")
        elif buttonid == 4:
            self._pick_rom("ghb")
        elif buttonid == 11:
            self._move(-1)
        elif buttonid == 12:
            self._move(1)

    def _joy_hat(self, window, stickid, hatid, value):
        if self.manager and self.manager.current != "import_apps":
            return
        _, y = value
        if y > 0:
            self._move(-1)
        elif y < 0:
            self._move(1)

    def _go_back(self):
        play_sound("back")
        self._pkg_input.focus = False
        if self.manager:
            self.manager.current = home_screen_name()


# ─────────────────────────────────────────────────────────────────────────────
# PANTALLA DE AJUSTES REMASTERIZADA (SettingsScreen)
# ─────────────────────────────────────────────────────────────────────────────

class SettingsScreen(Screen):
    CATEGORIES = [
        ("internet",   "Internet y Conectividad"),
        ("bluetooth",  "Mandos y Bluetooth"),
        ("pantalla",   "Pantalla y Tema"),
        ("audio",      "Sonido y Volumen"),
        ("overlay",    "Menú Flotante (Overlay)"),
        ("sistema",    "Sistema y Rendimiento"),
        ("acerca",     "Acerca de NXDeck"),
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._cat_idx = 0
        self._toast = None
        self._cat_buttons = []
        self._build()
        Window.bind(size=lambda *a: self._reflow())
        Window.bind(on_key_down=self._key, on_joy_button_down=self._joy_down, on_joy_hat=self._joy_hat)

    def on_enter(self):
        play_sound("enter-Settings.wav")

    def _build(self):
        root = FloatLayout()

        with root.canvas.before:
            self._bg_col = Color(*BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *a: setattr(self._bg, "pos", root.pos),
                  size=lambda *a: setattr(self._bg, "size", root.size))

        TOP_H = dp(56)
        self._title = Label(
            text="Configuración de la Consola",
            font_size=dp(19),
            bold=True,
            color=TEXT_MAIN,
            size_hint=(None, None),
            size=(dp(360), TOP_H),
            pos=(dp(32), Window.height - TOP_H),
            halign="left",
            valign="middle",
        )
        self._title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self._title)

        self._btn_back = Button(
            text="(B) Volver",
            size_hint=(None, None),
            size=(dp(124), dp(38)),
            pos=(Window.width - dp(156), Window.height - TOP_H + dp(9)),
            background_normal="",
            background_color=SEL_CYAN,
            color=WHITE,
            bold=True,
        )
        self._btn_back.bind(on_release=lambda *a: self._go_back())
        root.add_widget(self._btn_back)

        self._body = BoxLayout(
            orientation="horizontal",
            spacing=dp(20),
            padding=[dp(32), dp(14), dp(32), dp(24)],
            size_hint=(1, None),
        )
        root.add_widget(self._body)

        self._left_scroll = ScrollView(size_hint=(None, 1), width=dp(270), bar_width=0)
        self._left = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        self._left.bind(minimum_height=self._left.setter("height"))
        self._left_scroll.add_widget(self._left)
        self._body.add_widget(self._left_scroll)

        self._right_scroll = ScrollView(size_hint=(1, 1), bar_width=dp(4))
        self._right = BoxLayout(orientation="vertical", spacing=dp(14), padding=[dp(22), dp(20), dp(22), dp(20)], size_hint_y=None)
        self._right.bind(minimum_height=self._right.setter("height"))
        self._right_scroll.add_widget(self._right)

        with self._right.canvas.before:
            self._right_col = Color(*SURFACE)
            self._right_bg = RoundedRectangle(pos=self._right.pos, size=self._right.size, radius=[dp(10)])
        self._right.bind(pos=lambda *a: setattr(self._right_bg, "pos", self._right.pos),
                         size=lambda *a: setattr(self._right_bg, "size", self._right.size))
        self._body.add_widget(self._right_scroll)

        for idx, (_, label) in enumerate(self.CATEGORIES):
            b = Button(
                text=label,
                size_hint=(1, None),
                height=dp(46),
                background_normal="",
                bold=True,
                font_size=dp(14),
            )
            b.bind(on_release=lambda btn, i=idx: self._select_cat_idx(i))
            self._left.add_widget(b)
            self._cat_buttons.append(b)

        self._toast = Label(
            text="",
            font_size=dp(13),
            bold=True,
            color=WHITE,
            size_hint=(None, None),
            size=(dp(460), dp(36)),
            pos=(Window.width / 2 - dp(230), dp(18)),
            opacity=0,
        )
        with self._toast.canvas.before:
            Color(0.10, 0.10, 0.14, 0.85)
            self._toast_bg = RoundedRectangle(pos=self._toast.pos, size=self._toast.size, radius=[dp(8)])
        self._toast.bind(pos=lambda *a: setattr(self._toast_bg, "pos", self._toast.pos),
                         size=lambda *a: setattr(self._toast_bg, "size", self._toast.size))
        root.add_widget(self._toast)

        self.add_widget(root)
        self._select_cat_idx(0)
        self._reflow()

    def _reflow(self):
        W = Window.width
        H = Window.height
        TOP_H = dp(56)
        self._body.size = (W, max(H - TOP_H - dp(8), dp(10)))
        self._body.pos = (0, 0)
        self._title.pos = (dp(32), H - TOP_H)
        self._btn_back.pos = (W - dp(156), H - TOP_H + dp(9))
        self._toast.pos = (W / 2 - self._toast.width / 2, dp(18))

    def apply_theme(self):
        self._bg_col.rgba = BG
        self._right_col.rgba = SURFACE
        self._title.color = TEXT_MAIN
        self._select_cat_idx(self._cat_idx)

    def _toast_msg(self, msg):
        Animation.cancel_all(self._toast)
        self._toast.text = msg
        self._toast.opacity = 1
        Animation(opacity=0, duration=1.8).start(self._toast)

    def _select_cat_idx(self, idx):
        self._cat_idx = idx % len(self.CATEGORIES)
        play_sound("moverse entre tarjetas.wav")
        for i, b in enumerate(self._cat_buttons):
            active = (i == self._cat_idx)
            b.background_color = SEL_CYAN if active else SURFACE
            b.color = WHITE if active else TEXT_MAIN
        self._build_detail(self.CATEGORIES[self._cat_idx][0])

    def _build_detail(self, cat):
        self._right.clear_widgets()

        def header(text):
            lbl = Label(text=text, font_size=dp(18), bold=True, color=TEXT_MAIN,
                        size_hint=(1, None), height=dp(36), halign="left", valign="middle")
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            self._right.add_widget(lbl)

        def row_button(text, on_press, accent=False):
            b = Button(
                text=text,
                size_hint=(1, None),
                height=dp(46),
                background_normal="",
                background_color=SEL_CYAN if accent else (0.26, 0.28, 0.34, 1),
                color=WHITE,
                bold=True,
            )
            b.bind(on_release=lambda *a: on_press())
            self._right.add_widget(b)
            return b

        def row_toggle(text, value, on_change):
            row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(44), spacing=dp(10))
            lbl = Label(text=text, font_size=dp(15), color=TEXT_MAIN, size_hint=(1, 1), halign="left", valign="middle")
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            row.add_widget(lbl)
            cb = CheckBox(active=bool(value), size_hint=(None, None), size=(dp(32), dp(32)))
            cb.bind(active=lambda inst, v: on_change(bool(v)))
            row.add_widget(cb)
            self._right.add_widget(row)

        def row_slider(text, value_0_1, on_change):
            box = BoxLayout(orientation="vertical", size_hint=(1, None), height=dp(72), spacing=dp(4))
            lbl = Label(text=text, font_size=dp(14), color=TEXT_MAIN, size_hint=(1, None), height=dp(24), halign="left")
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            box.add_widget(lbl)
            sld = Slider(min=0.0, max=1.0, value=float(value_0_1), step=0.02, size_hint=(1, None), height=dp(38))
            sld.bind(value=lambda inst, v: on_change(float(v)))
            box.add_widget(sld)
            self._right.add_widget(box)

        cfg = _get_app_config()

        if cat == "internet":
            header("Configuración de Red e Internet")
            row_button("Abrir ajustes Wi-Fi del dispositivo", lambda: self._open_system("wifi"), accent=True)
            row_button("Abrir ajustes de red generales", lambda: self._open_system("network"))

        elif cat == "bluetooth":
            header("Mandos y Periféricos Bluetooth")
            row_button("Abrir ajustes Bluetooth (Emparejar Mandos)", lambda: self._open_system("bluetooth"), accent=True)
            row_button("Probar botones y sticks del mando (Tester)", lambda: launch({"action": "controller_test"}))

        elif cat == "pantalla":
            header("Pantalla, Brillo y Temas")
            row_toggle("Tema Oscuro (Estilo Horizon Black)", cfg.get("dark_mode", False), self._set_launcher_dark)

            theme = cfg.get("launcher_theme", "switch")
            is_xmb = (theme == "xmb")
            row_button(f"Tema del launcher: {LAUNCHER_THEME_NAMES.get(theme, 'Switch')}   (tocá para cambiar)",
                       lambda: self._cycle_theme(), accent=True)
            if is_xmb:
                header("Opciones del tema XMB")
                style = cfg.get("xmb_style", "ps3")
                row_button(f"Estilo: {'PSP' if style == 'psp' else 'PS3'}   (tocá para cambiar)",
                           lambda: self._cycle_xmb("xmb_style", ["ps3", "psp"]))
                ckey = cfg.get("xmb_color", "auto")
                cname = dict(XMB_COLOR_NAMES).get(ckey, "Auto (según el mes)")
                row_button(f"Color del fondo: {cname}",
                           lambda: self._cycle_xmb("xmb_color", [k for k, _ in XMB_COLOR_NAMES]))
                row_toggle("Ondas animadas", cfg.get("xmb_waves", True),
                           lambda v: self._set_xmb("xmb_waves", v))
                row_button("Elegir imagen de fondo…", lambda: self._pick_xmb_bg(), accent=True)
                if cfg.get("xmb_bg"):
                    row_button("Quitar imagen de fondo", lambda: self._clear_xmb_bg())
            
            if theme == "switch":
                row_slider("Tamaño de las tarjetas  (izquierda: actual · derecha: el anterior, más grande)",
                           float(cfg.get("tile_scale", 0.0)), self._set_tile_scale)

            def _br(v):
                app = App.get_running_app()
                if app:
                    app.config_data["brightness"] = float(v)
                    app.set_system_brightness(v)

            row_slider("Brillo del Sistema", float(cfg.get("brightness", 0.80)), _br)
            row_button("Abrir ajustes de pantalla nativos", lambda: self._open_system("display"))

        elif cat == "audio":
            header("Sonido y Volumen")
            row_toggle("Efectos de sonido de interfaz", cfg.get("sound_enabled", True), self._set_sound_enabled)
            row_button("Abrir ajustes de volumen del sistema", lambda: self._open_system("sound") if hasattr(self, "_open_system") else self._toast_msg("No disponible"))

        elif cat == "overlay":
            header("Menú Flotante sobre Juegos (Overlay)")
            row_button("Activar Menú Flotante y Permisos", lambda: request_and_start_overlay(), accent=True)
            row_button("Detener Menú Flotante", lambda: stop_overlay())
            row_toggle("Iniciar el menú flotante al abrir la app",
                       cfg.get("overlay_autostart", True), self._set_overlay_autostart)
            row_button("Permiso para controlar el brillo", lambda: request_write_settings())
            row_button("Activar atajo L3+R3 y capturas (Accesibilidad)", lambda: open_accessibility_settings())

            diag_lbl = Label(
                text="", font_size=dp(11), color=TEXT_SUB, size_hint=(1, None), height=dp(320),
                halign="left", valign="top",
            )
            diag_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            row_button("Ver diagnóstico del Menú Flotante",
                       lambda: setattr(diag_lbl, "text", read_overlay_log()))
            self._right.add_widget(diag_lbl)
            
            info_lbl = Label(
                text="El menú flotante muestra hora, batería, temperatura, red y mando conectado, y permite subir o bajar volumen y brillo sin salir de tus juegos. Tocá el botón ⌂ para abrirlo y arrastralo para moverlo.",
                font_size=dp(13), color=TEXT_SUB, size_hint=(1, None), height=dp(60), halign="left", valign="top"
            )
            info_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            self._right.add_widget(info_lbl)

        elif cat == "sistema":
            header("Sistema y Plataforma")
            row_button("Escanear e importar apps instaladas", lambda: launch({"action": "import_apps"}), accent=True)

            lbl = Label(text="Modo de ejecución del Launcher:", font_size=dp(14), color=TEXT_SUB,
                        size_hint=(1, None), height=dp(24), halign="left")
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            self._right.add_widget(lbl)

            row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(44), spacing=dp(10))
            for m_key, m_lbl in [("auto", "Auto"), ("pc", "PC"), ("android", "Android")]:
                active = (cfg.get("force_mode") or "auto").lower() == m_key
                btn = Button(
                    text=m_lbl,
                    background_normal="",
                    background_color=SEL_CYAN if active else (0.26, 0.28, 0.34, 1),
                    color=WHITE,
                    bold=True,
                )
                btn.bind(on_release=lambda *a, mk=m_key: self._set_mode(mk))
                row.add_widget(btn)
            self._right.add_widget(row)
            row_button("Activar tiempo de juego (permiso de uso)", lambda: request_usage_access(), accent=True)
            row_button("Reiniciar tiempo de juego", lambda: self._reset_playtime())
            row_button("Guardar configuración actual", lambda: self._save())

        elif cat == "acerca":
            header("Acerca de NXDeck y Actualizaciones")
            desc = Label(
                text=f"NXDeck v{CURRENT_VERSION}\nLauncher estilo consola desarrollado con Kivy y Python.\n\n{WHATS_NEW}\n\nComprueba si hay nuevas versiones publicadas en GitHub.",
                font_size=dp(14), color=TEXT_MAIN, size_hint=(1, None), height=dp(190), halign="left", valign="top"
            )
            desc.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            self._right.add_widget(desc)

            def check_updates_action():
                self._toast_msg("Buscando actualizaciones...")
                def cb(has_update, new_version, apk_url):
                    if has_update is None:
                        self._toast_msg(f"No se pudo comprobar: {new_version}")
                    elif has_update:
                        self._toast_msg(f"¡Nueva versión v{new_version} disponible! Descargando...")
                        if apk_url:
                            download_and_install_update(apk_url, lambda msg: self._toast_msg(msg))
                        else:
                            self._toast_msg("No se encontró el archivo APK en la release.")
                    else:
                        self._toast_msg(f"Tu launcher está actualizado (v{CURRENT_VERSION}, última publicada v{new_version}).")
                
                check_github_update(CURRENT_VERSION, GITHUB_OWNER, GITHUB_REPO, cb)

            row_toggle("Buscar actualizaciones al abrir la app", cfg.get("auto_update_check", True),
                       self._set_auto_update)
            row_button("Buscar actualizaciones (OTA)", check_updates_action, accent=True)

    def _open_system(self, kind):
        app = App.get_running_app()
        if not app or not app.open_system_settings(kind):
            play_sound("Error.wav")
            self._toast_msg("Acceso directo no disponible en este dispositivo.")

    def _reset_playtime(self):
        app = App.get_running_app()
        if not app:
            return
        app.config_data["playtime_ms"] = {}
        app.config_data["pt_active"] = []
        app.config_data["pt_cursor"] = int(time.time() * 1000)
        app.save_config()
        play_sound("Enter & Back.wav")
        self._toast_msg("Tiempo de juego reiniciado.")

    def _set_sound_enabled(self, v):
        play_sound("Enter & Back.wav")
        app = App.get_running_app()
        if not app:
            return
        app.config_data["sound_enabled"] = bool(v)
        app.save_config()
        self._toast_msg(f"Efectos de sonido: {'ACTIVADOS' if v else 'DESACTIVADOS'}")

    def _set_auto_update(self, v):
        play_sound("Enter & Back.wav")
        app = App.get_running_app()
        if not app:
            return
        app.config_data["auto_update_check"] = bool(v)
        app.save_config()
        self._toast_msg(f"Buscar actualizaciones al abrir: {'ACTIVADO' if v else 'DESACTIVADO'}")

    def _set_overlay_autostart(self, v):
        play_sound("Enter & Back.wav")
        app = App.get_running_app()
        if not app:
            return
        app.config_data["overlay_autostart"] = bool(v)
        app.save_config()
        self._toast_msg(f"Menú flotante automático: {'ACTIVADO' if v else 'DESACTIVADO'}")

    def _set_tile_scale(self, v):
        app = App.get_running_app()
        if not app:
            return
        app.config_data["tile_scale"] = max(0.0, min(1.0, float(v)))
        Clock.unschedule(self._save_tile_scale)
        Clock.schedule_once(self._save_tile_scale, 0.6)
        try:
            if self.manager and self.manager.has_screen("home"):
                self.manager.get_screen("home").apply_tile_scale()
        except Exception as e:
            print(f"Error cambiando tamaño de tarjetas: {e}")

    def _save_tile_scale(self, dt=0):
        app = App.get_running_app()
        if app:
            app.save_config()

    # ── tema XMB ──────────────────────────────────────────────────────────
    def _after_xmb_change(self):
        try:
            for nm in ("xmb", "ps5"):
                if self.manager and self.manager.has_screen(nm):
                    self.manager.get_screen(nm).apply_theme()
        except Exception as e:
            print(f"Error aplicando tema: {e}")
        Clock.schedule_once(lambda dt: self._build_detail("pantalla"), 0)

    def _cycle_theme(self):
        app = App.get_running_app()
        if not app:
            return
        play_sound("Enter & Back.wav")
        cur = app.config_data.get("launcher_theme", "switch")
        new = LAUNCHER_THEMES[(LAUNCHER_THEMES.index(cur) + 1) % len(LAUNCHER_THEMES)] if cur in LAUNCHER_THEMES else "switch"
        set_launcher_theme(self.manager, new)
        self._toast_msg(f"Tema del launcher: {LAUNCHER_THEME_NAMES[new]}")
        self._after_xmb_change()

    def _cycle_xmb(self, key, options):
        app = App.get_running_app()
        if not app:
            return
        play_sound("Enter & Back.wav")
        cur = app.config_data.get(key, options[0])
        idx = (options.index(cur) + 1) % len(options) if cur in options else 0
        app.config_data[key] = options[idx]
        app.save_config()
        self._after_xmb_change()

    def _set_xmb(self, key, v):
        app = App.get_running_app()
        if not app:
            return
        play_sound("Enter & Back.wav")
        app.config_data[key] = bool(v)
        app.save_config()
        self._after_xmb_change()

    def _pick_xmb_bg(self):
        def done(path, err):
            if err:
                self._toast_msg(err)
                return
            if not path:
                return
            app = App.get_running_app()
            old = app.config_data.get("xmb_bg")
            app.config_data["xmb_bg"] = path
            app.save_config()
            if old and old != path:
                try:
                    os.remove(old)
                except Exception:
                    pass
            self._toast_msg("Fondo XMB actualizado")
            self._after_xmb_change()
        pick_xmb_background(done)

    def _clear_xmb_bg(self):
        app = App.get_running_app()
        old = app.config_data.pop("xmb_bg", None)
        app.save_config()
        if old:
            try:
                os.remove(old)
            except Exception:
                pass
        self._toast_msg("Imagen de fondo quitada")
        self._after_xmb_change()

    def _set_launcher_dark(self, v):
        play_sound("Enter & Back.wav")
        app = App.get_running_app()
        if not app:
            return
        app.config_data["dark_mode"] = bool(v)
        app.save_config()
        apply_theme_from_config()
        app.refresh_screens()

    def _set_mode(self, mode):
        play_sound("Enter & Back.wav")
        app = App.get_running_app()
        if not app:
            return
        app.config_data["force_mode"] = mode
        app.save_config()
        self._select_cat_idx(self._cat_idx)
        self._toast_msg(f"Modo cambiado a: {mode.upper()}")

    def _save(self):
        play_sound("Enter & Back.wav")
        app = App.get_running_app()
        if app:
            app.save_config()
            self._toast_msg("Configuración guardada correctamente.")

    def _key(self, window, key, scancode, codepoint, modifier):
        if self.manager and self.manager.current != "settings":
            return False
        if key in (274, ord('s')):
            self._select_cat_idx(self._cat_idx + 1)
        elif key in (273, ord('w')):
            self._select_cat_idx(self._cat_idx - 1)
        elif key == 27:
            self._go_back()
        else:
            return False
        return True

    def _joy_down(self, window, stickid, buttonid):
        buttonid = joy_canon(buttonid)
        if self.manager and self.manager.current != "settings":
            return
        if buttonid == 1:
            self._go_back()
        elif buttonid == 11:
            self._select_cat_idx(self._cat_idx - 1)
        elif buttonid == 12:
            self._select_cat_idx(self._cat_idx + 1)

    def _joy_hat(self, window, stickid, hatid, value):
        if self.manager and self.manager.current != "settings":
            return
        _, y = value
        if y > 0:
            self._select_cat_idx(self._cat_idx - 1)
        elif y < 0:
            self._select_cat_idx(self._cat_idx + 1)

    def _go_back(self):
        play_sound("back")
        if self.manager:
            self.manager.current = home_screen_name()


# ─────────────────────────────────────────────────────────────────────────────
# PERFILES: avatar, editor y pantalla con logros
# ─────────────────────────────────────────────────────────────────────────────

AVATAR_COLORS = [NBLU, NORG, NGRN, (0.56, 0.40, 0.92, 1), NRED, (0.95, 0.35, 0.65, 1)]
_PHOTO_TEX = {}


def _profile_photo_texture(path):
    if not path or not os.path.exists(path):
        return None
    try:
        key = (path, os.path.getmtime(path))
        tex = _PHOTO_TEX.get(key)
        if tex is None:
            tex = CoreImage(path).texture
            _PHOTO_TEX[key] = tex
        return tex
    except Exception:
        return None


def _mk_label(text="", size=14, color=None, bold=False, halign="left", valign="middle", height=None):
    kw = {}
    if height is not None:
        kw.update(size_hint_y=None, height=height)
    lab = Label(text=text, font_size=dp(size), bold=bold, color=color or TEXT_MAIN,
                halign=halign, valign=valign, **kw)
    lab.bind(size=lambda inst, val: setattr(inst, "text_size", val))
    return lab


class ProfileAvatar(ButtonBehavior, FloatLayout):
    """Foto de perfil redonda. Sin foto muestra la inicial del nombre sobre un color."""

    def __init__(self, photo="", name="", ring=None, **kw):
        super().__init__(**kw)
        self._photo = photo or ""
        self._name = name or ""
        self._ring = ring
        self._lbl = Label(text="", bold=True, color=WHITE, size_hint=(None, None))
        self.add_widget(self._lbl)
        self.bind(pos=self._redraw, size=self._redraw)
        self._redraw()

    def set(self, photo=None, name=None):
        if photo is not None:
            self._photo = photo
        if name is not None:
            self._name = name
        self._redraw()

    def _redraw(self, *a):
        self.canvas.before.clear()
        d = min(self.width, self.height)
        if d <= 1:
            return
        cx, cy = self.center
        r = d / 2.0
        tex = _profile_photo_texture(self._photo)
        inner = d
        with self.canvas.before:
            if self._ring is not None:
                Color(*self._ring)
                Ellipse(pos=(cx - r, cy - r), size=(d, d))
                inner = d - dp(5)
            ir = inner / 2.0
            if tex is not None:
                Color(1, 1, 1, 1)
                Ellipse(texture=_cover_region(tex, 1.0), pos=(cx - ir, cy - ir), size=(inner, inner))
            else:
                seed = sum(ord(c) for c in (self._name or "?"))
                Color(*AVATAR_COLORS[seed % len(AVATAR_COLORS)])
                Ellipse(pos=(cx - ir, cy - ir), size=(inner, inner))
        nm = (self._name or "").strip()
        self._lbl.text = nm[:1].upper() if nm else "?"
        self._lbl.opacity = 0 if tex is not None else 1
        self._lbl.font_size = inner * 0.46
        self._lbl.size = (inner, inner)
        self._lbl.center = (cx, cy)


class _Card(BoxLayout):
    """Tarjeta con esquinas redondeadas que sigue el tema claro/oscuro."""

    def __init__(self, tone=0, **kw):
        super().__init__(**kw)
        self._tone = tone
        self.bind(pos=self._paint, size=self._paint)
        self._paint()

    def _paint(self, *a):
        self.canvas.before.clear()
        with self.canvas.before:
            if self._tone == 0:
                Color(0, 0, 0, 0.10)
                RoundedRectangle(pos=(self.x + dp(1), self.y - dp(2)), size=self.size, radius=[dp(10)])
                Color(*CARD_BG)
            else:
                Color(*BG)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10) if self._tone == 0 else dp(8)])


class _Medal(FloatLayout):
    def __init__(self, text, tier, **kw):
        super().__init__(size_hint=(None, None), size=(dp(46), dp(46)), **kw)
        self._tier = tier
        self.add_widget(Label(text=text, bold=True, font_size=dp(13 if len(text) < 4 else 11),
                              color=(0.12, 0.12, 0.12, 1), size_hint=(1, 1), pos_hint={"x": 0, "y": 0}))
        self.bind(pos=self._paint, size=self._paint)
        self._paint()

    def _paint(self, *a):
        self.canvas.before.clear()
        col = TIER_COLORS.get(self._tier, TIER_COLORS["Bronce"])
        cx, cy = self.center
        r = min(self.width, self.height) / 2.0
        with self.canvas.before:
            Color(0, 0, 0, 0.18)
            Ellipse(pos=(cx - r + dp(1), cy - r - dp(1.5)), size=(r * 2, r * 2))
            Color(*col)
            Ellipse(pos=(cx - r, cy - r), size=(r * 2, r * 2))
            Color(1, 1, 1, 0.45)
            Line(circle=(cx, cy, r * 0.80), width=dp(1.3))


class BadgeRow(_Card):
    """Una fila de la lista de logros: medalla + 'Jugaste 5 horas a Batman' + nivel."""

    def __init__(self, badge, **kw):
        super().__init__(tone=1, orientation="horizontal", size_hint_y=None, height=dp(60),
                         padding=[dp(10), dp(7)], spacing=dp(12), **kw)
        self.add_widget(_Medal(badge["medal"], badge["tier"]))
        col = BoxLayout(orientation="vertical", spacing=dp(2))
        t = _mk_label(badge["title"], 14, TEXT_MAIN, True)
        t.shorten = True
        t.shorten_from = "right"
        s = _mk_label(badge["sub"], 12, TEXT_SUB)
        s.shorten = True
        s.shorten_from = "right"
        col.add_widget(t)
        col.add_widget(s)
        self.add_widget(col)


class ProfileEditDialog(TextModal):
    """Crear o editar un perfil: foto, nombre y descripción."""

    def __init__(self, profile, on_save, on_delete=None, is_new=False, **kw):
        super().__init__(**kw)
        profile = profile or {}
        self._on_save = on_save
        self._on_delete = on_delete
        self._photo = profile.get("photo") or ""
        self._orig_photo = self._photo
        self._del_armed = False
        self._saved = False

        panel = _modal_panel(min(dp(540), Window.width * 0.94), dp(290))
        self._title = Label(text="Nuevo perfil" if is_new else "Editar perfil", font_size=dp(19), bold=True,
                            color=(1, 1, 1, 1), size_hint=(1, None), height=dp(28))
        panel.add_widget(self._title)

        top = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(72), spacing=dp(12))
        self._avatar = ProfileAvatar(photo=self._photo, name=profile.get("name") or "", ring=SEL_CYAN,
                                     size_hint=(None, None), size=(dp(72), dp(72)))
        top.add_widget(self._avatar)
        col = BoxLayout(orientation="vertical", spacing=dp(6))
        col.add_widget(_dark_button("Elegir foto", (0.04, 0.55, 0.75, 1), self._pick_photo))
        col.add_widget(_dark_button("Quitar foto", (0.30, 0.32, 0.38, 1), self._clear_photo))
        top.add_widget(col)
        panel.add_widget(top)

        self._name = _dark_input(text=profile.get("name") or "", hint_text="Nombre", multiline=False,
                                 size_hint=(1, None), height=dp(42))
        self._name.bind(text=self._on_name)
        self._name.bind(on_text_validate=lambda *a: setattr(self._bio, "focus", True))
        panel.add_widget(self._name)

        self._bio = _dark_input(text=profile.get("bio") or "", hint_text="Descripción (opcional)",
                                multiline=True, size_hint=(1, None), height=dp(56))
        self._bio.bind(text=self._on_bio)
        panel.add_widget(self._bio)

        row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(42), spacing=dp(8))
        row.add_widget(_dark_button("Guardar", (0.10, 0.62, 0.30, 1), self._save))
        row.add_widget(_dark_button("Cancelar", (0.30, 0.32, 0.38, 1), self.cancel))
        self._del_btn = None
        if on_delete is not None:
            self._del_btn = _dark_button("Eliminar", (0.62, 0.20, 0.22, 1), self._delete)
            row.add_widget(self._del_btn)
        panel.add_widget(row)
        self.add_widget(panel)

    def on_opened(self):
        self.focus_later(self._name)

    # ── campos ────────────────────────────────────────────────────────────
    def _on_name(self, inst, value):
        if len(value) > PROFILE_NAME_MAX:
            inst.text = value[:PROFILE_NAME_MAX]
            return
        self._avatar.set(name=value)

    def _on_bio(self, inst, value):
        if len(value) > PROFILE_BIO_MAX:
            inst.text = value[:PROFILE_BIO_MAX]

    def _warn(self, text):
        self._title.text = text
        self._title.color = (1.0, 0.55, 0.45, 1)

    # ── foto ──────────────────────────────────────────────────────────────
    def _pick_photo(self):
        pick_xmb_background(self._photo_done, prefix="profile", max_dim=640)

    def _photo_done(self, path, err):
        if path:
            self._drop_unsaved_photo()
            self._photo = path
            self._avatar.set(photo=path)
        elif err:
            self._warn(str(err)[:60])

    def _clear_photo(self):
        self._drop_unsaved_photo()
        self._photo = ""
        self._avatar.set(photo="")

    def _drop_unsaved_photo(self):
        """Borra la foto elegida en este cuadro si todavía no se guardó (la original no se toca)."""
        if self._photo and self._photo != self._orig_photo:
            _remove_profile_photo(self._photo)

    # ── botones ───────────────────────────────────────────────────────────
    def _save(self):
        name = " ".join(self._name.text.split())[:PROFILE_NAME_MAX]
        if not name:
            self._warn("Poné un nombre para el perfil")
            return
        bio = " ".join(self._bio.text.split())[:PROFILE_BIO_MAX]
        self._saved = True
        self._on_save(name, bio, self._photo)
        self.dismiss()

    def _delete(self):
        if not self._del_armed:
            self._del_armed = True
            self._del_btn.text = "¿Seguro? Tocá de nuevo"
            self._del_btn.background_color = (0.85, 0.20, 0.25, 1)
            Clock.schedule_once(self._disarm, 3.0)
            return
        self._saved = True
        self._on_delete()
        self.dismiss()

    def _disarm(self, dt):
        if self._del_btn is not None and self.parent is not None:
            self._del_armed = False
            self._del_btn.text = "Eliminar"
            self._del_btn.background_color = (0.62, 0.20, 0.22, 1)

    def on_closed(self):
        if not self._saved:
            self._drop_unsaved_photo()


class ProfilesScreen(Screen):
    """Perfil del jugador: foto, nombre, descripción y logros por horas jugadas."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._root = None
        self._dlg = None
        self._cards = []
        self._build()
        Window.bind(on_key_down=self._key, on_joy_button_down=self._joy_down, on_joy_hat=self._joy_hat)

    # ── construcción ──────────────────────────────────────────────────────
    def _build(self):
        root = FloatLayout()
        self._root = root
        with root.canvas.before:
            self._bg_col = Color(*BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *a: setattr(self._bg, "pos", root.pos),
                  size=lambda *a: setattr(self._bg, "size", root.size))

        main = BoxLayout(orientation="vertical", size_hint=(1, 1),
                         padding=[dp(22), dp(14), dp(22), dp(10)], spacing=dp(10))

        # barra superior: título, selector de perfiles, Editar y Volver
        top = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(48), spacing=dp(10))
        self._title = _mk_label("Perfiles", 20, TEXT_MAIN, True)
        self._title.size_hint_x = None
        self._title.width = dp(104)
        top.add_widget(self._title)
        self._strip = BoxLayout(orientation="horizontal", spacing=dp(6))
        top.add_widget(self._strip)
        btn_edit = Button(text="Editar", size_hint=(None, 1), width=dp(104), background_normal="",
                          background_color=NGRN, color=WHITE, bold=True)
        btn_edit.bind(on_release=lambda *a: self._edit())
        top.add_widget(btn_edit)
        btn_back = Button(text="(B) Volver", size_hint=(None, 1), width=dp(124), background_normal="",
                          background_color=SEL_CYAN, color=WHITE, bold=True)
        btn_back.bind(on_release=lambda *a: self._go_back())
        top.add_widget(btn_back)
        main.add_widget(top)

        body = BoxLayout(orientation="horizontal", spacing=dp(14))

        # tarjeta del perfil (para mostrarle a los amigos)
        left = _Card(orientation="vertical", size_hint=(0.36, 1), padding=dp(14), spacing=dp(6))
        box = AnchorLayout(anchor_x="center", anchor_y="center", size_hint=(1, None), height=dp(100))
        self._avatar = ProfileAvatar(size_hint=(None, None), size=(dp(92), dp(92)), ring=SEL_CYAN)
        box.add_widget(self._avatar)
        left.add_widget(box)
        self._name_lbl = _mk_label("", 21, TEXT_MAIN, True, "center", height=dp(30))
        self._name_lbl.shorten = True
        left.add_widget(self._name_lbl)
        self._bio_lbl = _mk_label("", 13, TEXT_SUB, False, "center", "top")
        left.add_widget(self._bio_lbl)
        self._stats_lbl = _mk_label("", 12, TEXT_MAIN, True, "center", height=dp(36))
        left.add_widget(self._stats_lbl)
        body.add_widget(left)

        # logros
        right = _Card(orientation="vertical", size_hint=(0.64, 1), padding=dp(14), spacing=dp(8))
        self._badges_title = _mk_label("Logros", 17, TEXT_MAIN, True, height=dp(26))
        right.add_widget(self._badges_title)
        self._perm_btn = Button(text="Activar tiempo de juego (permiso de uso)", size_hint=(1, None), height=0,
                                opacity=0, disabled=True, background_normal="", background_color=NORG,
                                color=WHITE, bold=True)
        self._perm_btn.bind(on_release=lambda *a: request_usage_access())
        right.add_widget(self._perm_btn)
        self._scroll = ScrollView(size_hint=(1, 1), bar_width=dp(3), do_scroll_x=False)
        self._list = GridLayout(cols=1, spacing=dp(6), size_hint_y=None)
        self._list.bind(minimum_height=self._list.setter("height"))
        self._scroll.add_widget(self._list)
        right.add_widget(self._scroll)
        body.add_widget(right)
        self._cards = [left, right]
        main.add_widget(body)

        self._hints = _mk_label("", 12, TEXT_SUB, False, "center", height=dp(20))
        main.add_widget(self._hints)

        root.add_widget(main)
        self.add_widget(root)
        self.refresh()

    # ── contenido ─────────────────────────────────────────────────────────
    def refresh(self):
        p = get_active_profile()
        if not p:
            return
        badges = compute_badges(p)
        total_ms, games = profile_stats(p)
        self._avatar.set(photo=p.get("photo") or "", name=p.get("name") or "")
        self._name_lbl.text = p.get("name") or "Jugador"
        self._name_lbl.color = TEXT_MAIN
        self._bio_lbl.text = p.get("bio") or "Sin descripción todavía. Tocá Editar para agregar una."
        self._bio_lbl.color = TEXT_SUB
        horas = format_playtime(total_ms) if total_ms >= 60000 else "0 min"
        self._stats_lbl.text = f"{horas} jugadas\n{games} {'juego' if games == 1 else 'juegos'} · {len(badges)} {'logro' if len(badges) == 1 else 'logros'}"
        self._stats_lbl.color = TEXT_MAIN
        self._title.color = TEXT_MAIN
        self._badges_title.color = TEXT_MAIN
        self._hints.color = TEXT_SUB
        multi = len(get_profiles()) > 1
        self._hints.text = ("(LB/RB) Cambiar perfil    " if multi else "") + "(A) Editar    (Y) Nuevo perfil    (B) Volver"
        self._rebuild_strip(p)
        self._fill_badges(badges)

    def _rebuild_strip(self, active):
        self._strip.clear_widgets()
        profs = get_profiles()
        for p in profs:
            on = p.get("id") == active.get("id")
            d = dp(42) if on else dp(34)
            wrap = AnchorLayout(anchor_x="center", anchor_y="center", size_hint=(None, 1), width=dp(46))
            av = ProfileAvatar(photo=p.get("photo") or "", name=p.get("name") or "",
                               ring=SEL_CYAN if on else None, size_hint=(None, None), size=(d, d))
            av.bind(on_release=lambda inst, pid=p.get("id"): self._select(pid))
            wrap.add_widget(av)
            self._strip.add_widget(wrap)
        if len(profs) < MAX_PROFILES:
            wrap = AnchorLayout(anchor_x="center", anchor_y="center", size_hint=(None, 1), width=dp(46))
            b = Button(text="+", font_size=dp(20), bold=True, size_hint=(None, None), size=(dp(34), dp(34)),
                       background_normal="", background_color=(0.55, 0.58, 0.65, 1), color=WHITE)
            b.bind(on_release=lambda *a: self._new())
            wrap.add_widget(b)
            self._strip.add_widget(wrap)
        self._strip.add_widget(Widget())

    def _set_perm_visible(self, show):
        self._perm_btn.height = dp(38) if show else 0
        self._perm_btn.opacity = 1 if show else 0
        self._perm_btn.disabled = not show

    def _fill_badges(self, badges):
        self._list.clear_widgets()
        perm_missing = (not IS_PC) and (not usage_access_granted())
        self._set_perm_visible(perm_missing)
        if badges:
            for b in badges:
                self._list.add_widget(BadgeRow(b))
        else:
            if IS_PC:
                msg = "El tiempo de juego solo se mide en Android, por eso en PC no hay logros por horas."
            elif perm_missing:
                msg = "Activá el permiso de uso para que NXDeck cuente tus horas y puedas ganar logros."
            else:
                msg = "Todavía no ganaste logros. Jugá una hora a cualquier juego y aparece el primero."
            self._list.add_widget(_mk_label(msg, 13, TEXT_SUB, False, "center", "middle", height=dp(110)))
        self._scroll.scroll_y = 1

    # ── acciones ──────────────────────────────────────────────────────────
    def _select(self, pid):
        p = get_active_profile()
        if p and p.get("id") == pid:
            return
        play_sound("moverse entre tarjetas.wav")
        set_active_profile(pid)
        self.refresh()

    def _cycle(self, delta):
        profs = get_profiles()
        if len(profs) < 2:
            return
        cur = get_active_profile()
        ids = [p.get("id") for p in profs]
        i = ids.index(cur.get("id")) if cur and cur.get("id") in ids else 0
        self._select(ids[(i + delta) % len(ids)])

    def _edit(self):
        p = get_active_profile()
        if not p or text_modal_open() or self._dlg is not None:
            return
        play_sound("Enter & Back.wav")
        pid = p.get("id")
        can_delete = len(get_profiles()) > 1
        ProfileEditDialog(p, on_save=lambda n, b, ph: self._saved(pid, n, b, ph),
                          on_delete=(lambda: self._deleted(pid)) if can_delete else None).open_in(self, self._root)

    def _new(self):
        if text_modal_open() or self._dlg is not None:
            return
        if len(get_profiles()) >= MAX_PROFILES:
            play_sound("Error.wav")
            return
        play_sound("Enter & Back.wav")
        ProfileEditDialog({}, on_save=self._created, is_new=True).open_in(self, self._root)

    def _saved(self, pid, name, bio, photo):
        update_profile(pid, name, bio, photo)
        self.refresh()

    def _created(self, name, bio, photo):
        create_profile(name, bio, photo)
        self.refresh()

    def _deleted(self, pid):
        delete_profile(pid)
        self.refresh()

    def _scroll_by(self, delta):
        self._scroll.scroll_y = max(0.0, min(1.0, self._scroll.scroll_y + delta))

    def _go_back(self):
        play_sound("back")
        if self.manager:
            self.manager.current = home_screen_name()

    # ── teclado y mando ───────────────────────────────────────────────────
    def _key(self, window, key, scancode, codepoint, modifier):
        if self.manager and self.manager.current != "profiles":
            return False
        if text_modal_open():
            return False
        if key in (27, 1073741924):
            self._go_back()
        elif key in (276, ord('a'), 1073741930, ord('q'), 1073741939):
            self._cycle(-1)
        elif key in (275, ord('d'), 1073741931, ord('e'), 1073741940):
            self._cycle(+1)
        elif key in (13, ord('z'), ord(' '), 1073741925):
            self._edit()
        elif key in (ord('y'), 1073741921):
            self._new()
        elif key in (273, ord('w'), 1073741928):
            self._scroll_by(+0.25)
        elif key in (274, ord('s'), 1073741929):
            self._scroll_by(-0.25)
        else:
            return False
        return True

    def _joy_down(self, window, stickid, buttonid):
        buttonid = joy_canon(buttonid)
        if self.manager and self.manager.current != "profiles":
            return
        if text_modal_open():
            return
        if buttonid == 1:
            self._go_back()
        elif buttonid == 0:
            self._edit()
        elif buttonid == 3:
            self._new()
        elif buttonid in (4, 13):
            self._cycle(-1)
        elif buttonid in (5, 14):
            self._cycle(+1)
        elif buttonid == 11:
            self._scroll_by(+0.25)
        elif buttonid == 12:
            self._scroll_by(-0.25)

    def _joy_hat(self, window, stickid, hatid, value):
        if self.manager and self.manager.current != "profiles":
            return
        if text_modal_open():
            return
        x, y = value
        if x < 0:
            self._cycle(-1)
        elif x > 0:
            self._cycle(+1)
        if y > 0:
            self._scroll_by(+0.25)
        elif y < 0:
            self._scroll_by(-0.25)

    # ── ciclo de vida ─────────────────────────────────────────────────────
    def apply_theme(self):
        self._bg_col.rgba = BG
        for c in self._cards:
            c._paint()
        self.refresh()

    def on_enter(self):
        play_sound("enter-User.wav")
        self.refresh()
        try:
            self.manager.get_screen("home").refresh_playtime()   # suma las horas nuevas antes de mostrar los logros
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# PANTALLA DE BOOT (Animación de Inicio)
# ─────────────────────────────────────────────────────────────────────────────

class BootScreen(Screen):
    """Animación de arranque distinta para cada tema (Switch, XMB, PS5)."""

    # tema: (color de fondo, sonido, duración en segundos)
    STYLES = {
        "switch": ((0.90, 0.00, 0.07, 1), "switch_start.wav", 1.8),
        "xmb": ((0.02, 0.07, 0.22, 1), "xmb_start.wav", 3.0),
        "ps5": ((0, 0, 0, 1), "ps5_start.wav", 3.3),
    }
    frame = NumericProperty(0.0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        theme = _get_app_config().get("launcher_theme", "switch")
        self.theme = theme if theme in self.STYLES else "switch"
        self._root = FloatLayout()
        self._art = Widget()
        self._root.add_widget(self._art)
        self._txt = Label(text="NXDECK", bold=self.theme == "switch",
                          font_size=dp(20 if self.theme == "switch" else 40),
                          color=WHITE, opacity=0,
                          pos_hint={"center_x": 0.5,
                                    "center_y": 0.36 if self.theme == "switch" else 0.5})
        self._root.add_widget(self._txt)
        self.add_widget(self._root)
        self.bind(frame=self._draw, size=self._draw, pos=self._draw)

    def _draw(self, *a):
        c = self._art.canvas
        c.clear()
        x, y = self.pos
        w, h = self.size
        t = self.frame
        with c:
            Color(*self.STYLES[self.theme][0])
            Rectangle(pos=self.pos, size=self.size)
            getattr(self, "_draw_" + self.theme)(x, y, w, h, t)

    def _draw_switch(self, x, y, w, h, t):
        # Cuatro tarjetas que se juntan en una grilla (marca propia de NXDeck)
        k = min(1.0, t / 0.55)
        away = dp(60) * (1 - k) ** 3
        cx, cy = x + w / 2, y + h * 0.56
        side, gap = dp(34), dp(5)
        Color(1, 1, 1, min(1.0, k * 2))
        for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            px = cx + (gap if sx > 0 else -gap - side) + sx * away
            py = cy + (gap if sy > 0 else -gap - side) + sy * away
            RoundedRectangle(pos=(px, py), size=(side, side), radius=[dp(9)])

    def _draw_xmb(self, x, y, w, h, t):
        # Ondas de luz que cruzan la pantalla
        fade = min(1.0, t / 0.9)
        for i in range(7):
            pts = []
            for n in range(49):
                u = n / 48.0
                wave_y = math.sin(u * 5.0 + t * 1.6 + i * 0.35) * h * 0.07
                wave_y += math.sin(u * 2.3 - t * 0.9 + i * 0.2) * h * 0.05
                pts += [x + u * w, y + h * 0.36 + wave_y + i * dp(5)]
            Color(0.45, 0.72, 1.0, fade * (0.32 - i * 0.035))
            Line(points=pts, width=dp(1.3))

    def _draw_ps5(self, x, y, w, h, t):
        # Resplandor central y partículas que suben
        glow = min(1.0, t / 1.2)
        for i in range(9, 0, -1):
            r = h * 0.07 * i
            Color(0.10, 0.32, 0.85, 0.028 * glow)
            Ellipse(pos=(x + w / 2 - r * 1.6, y + h / 2 - r), size=(r * 3.2, r * 2))
        for i in range(70):
            px = (i * 0.618034) % 1.0
            py = ((i * 0.754878) + t * (0.03 + (i % 5) * 0.012)) % 1.0
            a = glow * (0.25 + 0.35 * abs(math.sin(t * 2 + i)))
            d = dp(1.5 + i % 3)
            Color(0.75, 0.86, 1.0, a)
            Ellipse(pos=(x + px * w, y + py * h), size=(d, d))

    def on_enter(self):
        self._draw()
        Clock.schedule_once(self._anim, 0.25)

    def _anim(self, dt):
        _color, sound, length = self.STYLES[self.theme]
        play_sound(sound)
        Animation(frame=length, duration=length).start(self)
        delay = 0.35 if self.theme == "switch" else 0.8
        Clock.schedule_once(lambda dt: Animation(opacity=1, duration=0.6).start(self._txt), delay)
        Clock.schedule_once(self._go, length)

    def _go(self, dt):
        anim = Animation(opacity=0, duration=0.35)
        anim.bind(on_complete=lambda *a: setattr(self.manager, "current", home_screen_name()))
        anim.start(self)


class ButtonBehaviorLabel(ButtonBehavior, Label):
    pass


# ─────────────────────────────────────────────────────────────────────────────
# PANTALLA DE PRUEBA DE MANDOS REMASTERIZADA (ControllerTestScreen)
# ─────────────────────────────────────────────────────────────────────────────

class ControllerTestScreen(Screen):
    KEYMAP = {
        273: "up",    274: "down",  275: "right", 276: "left",
        13:  "a",     27:  "b",     ord('x'): "x", ord('y'): "y",
        ord(' '): "a",
        1073741928: "up",   1073741929: "down",
        1073741930: "left", 1073741931: "right",
        1073741925: "a",    1073741924: "b",
        1073741922: "x",    1073741921: "y",
        1073741939: "lb",   1073741940: "rb",
        1073741941: "lt",   1073741942: "rt",
        1073741943: "select", 1073741944: "start",
        1073741945: "l3",   1073741946: "r3",
    }

    WIZ_STEPS = ["a", "b", "x", "y", "lb", "rb", "lt", "rt", "select", "start", "l3", "r3",
                 "up", "down", "left", "right"]
    WIZ_HELP = {"a": "confirmar", "b": "volver", "y": "importar apps", "lb": "pestaña anterior",
                "rb": "pestaña siguiente", "start": "cerrar juego"}
    DIR_NAMES = {"up": "Arriba", "down": "Abajo", "left": "Izquierda", "right": "Derecha"}
    WIZ_TIMEOUT = 10

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._pressed = set()
        self._btn_labels = {}
        self._last_pressed = "Ninguno"
        self._ls = [0.0, 0.0]
        self._rs = [0.0, 0.0]
        self._wiz = False
        self._wiz_i = 0
        self._wiz_map = {}
        self._poll_ev = None
        self._build()

        Window.bind(on_key_down=self._kdown, on_key_up=self._kup)
        try:
            Window.bind(
                on_joy_button_down=self._joy_down,
                on_joy_button_up=self._joy_up,
                on_joy_hat=self._joy_hat,
                on_joy_axis=self._joy_axis,
            )
        except Exception:
            pass

    def on_enter(self):
        play_sound("Controller.wav")
        self._pressed.clear()
        self._ls = [0.0, 0.0]
        self._rs = [0.0, 0.0]
        self._last_pressed = "Ninguno"
        refresh_controller()
        self._wiz_stop(silent=True)
        self._refresh_ui()
        self._status.text = "Presioná cualquier botón o mové los sticks"
        self._status.color = TEXT_MAIN
        Clock.unschedule(self._poll)
        self._poll_ev = Clock.schedule_interval(self._poll, 3)

    def on_leave(self):
        Clock.unschedule(self._poll)
        self._wiz_stop(silent=True)

    # ── mando detectado / tipo ────────────────────────────────────────────
    def _poll(self, dt):
        before = (_JOY["name"], _JOY["type"])
        refresh_controller()
        if before != (_JOY["name"], _JOY["type"]):
            self._refresh_ui()

    def _label_of(self, key):
        return CTRL_LABELS.get(_JOY["type"], CTRL_LABELS["generic"]).get(key) or self.DIR_NAMES.get(key) or key.upper()

    def _refresh_ui(self):
        for key, lbl in self._btn_labels.items():
            lbl.text = self._label_of(key)
            lbl.font_size = dp(9) if len(lbl.text) > 4 else dp(12)
        over = ((_get_app_config().get("controller_types") or {}).get(_JOY["key"]))
        kind = CTRL_NAMES[_JOY["type"]] + ("" if over not in CTRL_TYPES else " (manual)")
        self._btn_type.text = "Tipo: " + (kind if _JOY["name"] or over in CTRL_TYPES else "Auto")
        prof = "personalizados" if _JOY.get("map") is not None else "predeterminados"
        nm = _JOY["name"] or "ninguno detectado"
        self._hint.text = f"Mando: {nm}  ·  {kind}  ·  Botones {prof}  ·  ESC / B para volver"
        self._redraw_pad()

    def _cycle_type(self):
        play_sound("Enter & Back.wav")
        order = ["auto"] + list(CTRL_TYPES)
        cur = (_get_app_config().get("controller_types") or {}).get(_JOY["key"], "auto")
        nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "auto"
        set_controller_type(nxt)
        self._refresh_ui()

    def _detect(self):
        play_sound("Enter & Back.wav")
        dev = refresh_controller()
        self._refresh_ui()
        if dev:
            self._status.text = f"Detectado: {dev['name']}  →  {CTRL_NAMES[_JOY['type']]}"
            self._status.color = SEL_CYAN
        else:
            self._status.text = "No se detectó ningún mando. Conectalo y tocá Detectar (o presioná un botón)"
            self._status.color = TEXT_MAIN

    def _reset_profile(self):
        play_sound("Enter & Back.wav")
        reset_controller_profile()
        self._refresh_ui()
        self._status.text = "Botones restablecidos a los predeterminados"
        self._status.color = TEXT_MAIN

    # ── asistente: asignar botones ────────────────────────────────────────
    def _wiz_toggle(self):
        if self._wiz:
            self._wiz_stop()
        else:
            self._wiz_start()

    def _wiz_start(self):
        play_sound("Enter & Back.wav")
        refresh_controller()
        self._wiz = True
        self._wiz_i = 0
        self._wiz_map = {}
        self._btn_wiz.text = "Cancelar"
        self._refresh_ui()
        self._wiz_prompt()

    def _wiz_prompt(self):
        step = self.WIZ_STEPS[self._wiz_i]
        extra = self.WIZ_HELP.get(step)
        self._status.text = (f"Asignar {self._wiz_i + 1}/{len(self.WIZ_STEPS)}:  presioná  {self._label_of(step)}"
                             + (f"  ({extra})" if extra else "") + f"   · se salta en {self.WIZ_TIMEOUT}s")
        self._status.color = SEL_CYAN
        Clock.unschedule(self._wiz_timeout)
        Clock.schedule_once(self._wiz_timeout, self.WIZ_TIMEOUT)

    def _wiz_timeout(self, dt):
        if self._wiz:
            self._wiz_advance()

    def _wiz_advance(self):
        Clock.unschedule(self._wiz_timeout)
        self._wiz_i += 1
        if self._wiz_i >= len(self.WIZ_STEPS):
            self._wiz_finish()
        else:
            self._wiz_prompt()

    def _wiz_finish(self):
        self._wiz = False
        self._btn_wiz.text = "Asignar botones"
        if self._wiz_map:
            save_controller_profile(self._wiz_map)
            self._status.text = f"Listo: {len(self._wiz_map)} botones guardados para este mando"
            play_sound("Controller.wav")
        else:
            self._status.text = "No se asignó ningún botón (no se guardó nada)"
        self._status.color = TEXT_MAIN
        self._refresh_ui()

    def _wiz_stop(self, silent=False):
        Clock.unschedule(self._wiz_timeout)
        if self._wiz:
            self._wiz = False
            if not silent:
                self._status.text = "Asignación cancelada"
                self._status.color = TEXT_MAIN
        self._btn_wiz.text = "Asignar botones"

    def _wiz_input(self, raw):
        step = self.WIZ_STEPS[self._wiz_i]
        if raw in self._wiz_map:
            self._status.text = f"El botón #{raw} ya está asignado a {self._label_of(self._wiz_map[raw])}. Probá con otro"
            return
        self._wiz_map[raw] = step
        self._wiz_advance()

    def _build(self):
        root = FloatLayout()

        with root.canvas.before:
            self._bg_col = Color(*BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *a: setattr(self._bg, "pos", root.pos),
                  size=lambda *a: setattr(self._bg, "size", root.size))

        topbar = BoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=dp(56),
            spacing=dp(6),
            padding=[dp(28), dp(10)],
            pos_hint={"top": 1},
        )
        self._title = Label(
            text="Mandos",
            font_size=dp(19),
            bold=True,
            color=TEXT_MAIN,
            halign="left",
            valign="middle",
        )
        self._title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        topbar.add_widget(self._title)

        def _mk(text, width, cb):
            b = Button(text=text, size_hint=(None, 1), width=dp(width), background_normal="",
                       background_color=(0.30, 0.32, 0.40, 1), color=WHITE, bold=True, font_size=dp(12))
            b.bind(on_release=lambda *a: cb())
            topbar.add_widget(b)
            return b

        _mk("Detectar", 86, self._detect)
        self._btn_wiz = _mk("Asignar botones", 128, self._wiz_toggle)
        self._btn_type = _mk("Tipo: Auto", 140, self._cycle_type)
        _mk("Restablecer", 100, self._reset_profile)

        btn_back = Button(
            text="Volver",
            size_hint=(None, 1),
            width=dp(90),
            background_normal="",
            background_color=SEL_CYAN,
            color=WHITE,
            bold=True,
        )
        btn_back.bind(on_release=lambda *a: self._go_back())
        topbar.add_widget(btn_back)
        root.add_widget(topbar)

        self._status = Label(
            text="Presiona cualquier botón o mueve los sticks",
            font_size=dp(15),
            bold=True,
            color=TEXT_MAIN,
            halign="center",
            valign="middle",
            size_hint=(1, None),
            height=dp(30),
            pos_hint={"center_x": 0.5, "top": 0.89},
        )
        root.add_widget(self._status)

        self._pad = Widget(size_hint=(0.90, 0.68), pos_hint={"center_x": 0.5, "center_y": 0.48})
        self._pad.bind(pos=self._redraw_pad, size=self._redraw_pad)
        root.add_widget(self._pad)

        for key in ["a", "b", "x", "y", "lb", "rb", "lt", "rt", "select", "start"]:
            lbl = Label(
                text=key.upper(),
                font_size=dp(12),
                bold=True,
                color=WHITE,
                halign="center",
                valign="middle",
                size_hint=(None, None),
                size=(dp(50), dp(30)),
            )
            root.add_widget(lbl)
            self._btn_labels[key] = lbl

        self._stick_info = Label(
            text="Stick Izq: (0.00, 0.00)    |    Stick Der: (0.00, 0.00)",
            font_size=dp(13),
            bold=True,
            color=TEXT_SUB,
            halign="center",
            size_hint=(1, None),
            height=dp(26),
            pos_hint={"center_x": 0.5, "y": 0.07},
        )
        root.add_widget(self._stick_info)

        self._hint = Label(
            text="",
            font_size=dp(12),
            color=TEXT_SUB,
            halign="center",
            shorten=True,
            size_hint=(1, None),
            height=dp(22),
            pos_hint={"center_x": 0.5, "y": 0.025},
        )
        self._hint.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        root.add_widget(self._hint)

        self.add_widget(root)

    def apply_theme(self):
        self._bg_col.rgba = BG
        self._title.color = TEXT_MAIN
        self._status.color = TEXT_MAIN
        self._stick_info.color = TEXT_SUB
        self._hint.color = TEXT_SUB
        self._redraw_pad()

    def _redraw_pad(self, *a):
        pw = self._pad
        pw.canvas.clear()
        if pw.width <= 10 or pw.height <= 10:
            return

        cx, cy = pw.center_x, pw.center_y
        unit = min(pw.width * 0.46, pw.height * 0.52)

        body_w = unit * 1.95
        body_h = unit * 1.05
        bx = cx - body_w / 2
        by = cy - body_h / 2

        c_body   = (0.16, 0.17, 0.20, 1)
        c_grip   = (0.13, 0.14, 0.17, 1)
        c_idle   = (0.24, 0.25, 0.30, 1)
        c_border = (0.32, 0.34, 0.40, 1)

        with pw.canvas:
            Color(0, 0, 0, 0.22)
            RoundedRectangle(pos=(bx + dp(3), by - dp(6)), size=(body_w, body_h), radius=[unit * 0.28])

            for key, gx in [("lt", bx + body_w * 0.10), ("rt", bx + body_w * 0.72)]:
                active = key in self._pressed
                Color(*(SEL_CYAN if active else (0.20, 0.21, 0.25, 1)))
                RoundedRectangle(
                    pos=(gx, by + body_h * 0.96),
                    size=(body_w * 0.18, unit * 0.14),
                    radius=[dp(10), dp(10), 0, 0],
                )
                self._pos_label(key, gx + body_w * 0.09, by + body_h * 1.03, active)

            for key, gx in [("lb", bx + body_w * 0.08), ("rb", bx + body_w * 0.70)]:
                active = key in self._pressed
                Color(*(SEL_CYAN if active else (0.26, 0.27, 0.32, 1)))
                RoundedRectangle(
                    pos=(gx, by + body_h * 0.88),
                    size=(body_w * 0.22, unit * 0.12),
                    radius=[dp(8)],
                )
                self._pos_label(key, gx + body_w * 0.11, by + body_h * 0.94, active)

            Color(*c_grip)
            Ellipse(pos=(bx + body_w * 0.02, by - unit * 0.14), size=(unit * 0.62, unit * 0.78))
            Ellipse(pos=(bx + body_w * 0.66, by - unit * 0.14), size=(unit * 0.62, unit * 0.78))

            Color(*c_body)
            RoundedRectangle(pos=(bx, by), size=(body_w, body_h), radius=[unit * 0.26])
            Color(*c_border)
            Line(rounded_rectangle=[bx, by, body_w, body_h, unit * 0.26], width=dp(1.5))

            Color(0.12, 0.13, 0.15, 1)
            RoundedRectangle(
                pos=(cx - unit * 0.32, by + body_h * 0.22),
                size=(unit * 0.64, body_h * 0.68),
                radius=[dp(12)],
            )

            for key, sx, lbl_k in [("select", cx - unit * 0.18, "select"), ("start", cx + unit * 0.18, "start")]:
                active = key in self._pressed
                sy = by + body_h * 0.72
                r_btn = unit * 0.055
                Color(*(SEL_CYAN if active else c_idle))
                Ellipse(pos=(sx - r_btn, sy - r_btn), size=(r_btn * 2, r_btn * 2))
                self._pos_label(lbl_k, sx, sy, active)

            ls_cx = bx + body_w * 0.22
            ls_cy = by + body_h * 0.62
            self._draw_stick(ls_cx, ls_cy, unit, self._ls, "l3" in self._pressed)

            dp_cx = bx + body_w * 0.34
            dp_cy = by + body_h * 0.32
            arm = unit * 0.085
            Color(0.11, 0.12, 0.14, 1)
            RoundedRectangle(pos=(dp_cx - arm * 0.55, dp_cy - arm * 1.55), size=(arm * 1.1, arm * 3.1), radius=[dp(4)])
            RoundedRectangle(pos=(dp_cx - arm * 1.55, dp_cy - arm * 0.55), size=(arm * 3.1, arm * 1.1), radius=[dp(4)])

            dpad_dirs = [
                ("up",    dp_cx, dp_cy + arm * 1.05),
                ("down",  dp_cx, dp_cy - arm * 1.05),
                ("left",  dp_cx - arm * 1.05, dp_cy),
                ("right", dp_cx + arm * 1.05, dp_cy),
            ]
            for d_key, dx, dy in dpad_dirs:
                if d_key in self._pressed:
                    Color(*SEL_CYAN)
                    RoundedRectangle(pos=(dx - arm * 0.45, dy - arm * 0.45), size=(arm * 0.9, arm * 0.9), radius=[dp(3)])

            ab_cx = bx + body_w * 0.78
            ab_cy = by + body_h * 0.60
            dist = unit * 0.19
            r_face = unit * 0.092
            fpos = CTRL_FACE_POS["nintendo"] if _JOY["type"] == "nintendo" else CTRL_FACE_POS["default"]
            fcol = CTRL_FACE_COL.get(_JOY["type"], CTRL_FACE_COL["xbox"])
            for f_key in ("a", "b", "x", "y"):
                fx = ab_cx + fpos[f_key][0] * dist
                fy = ab_cy + fpos[f_key][1] * dist
                active = f_key in self._pressed
                Color(*(fcol[f_key] if active else c_idle))
                Ellipse(pos=(fx - r_face, fy - r_face), size=(r_face * 2, r_face * 2))
                Color(*c_border)
                Line(circle=(fx, fy, r_face), width=dp(1.2))
                self._pos_label(f_key, fx, fy, active)

            rs_cx = bx + body_w * 0.66
            rs_cy = by + body_h * 0.32
            self._draw_stick(rs_cx, rs_cy, unit, self._rs, "r3" in self._pressed)

    def _draw_stick(self, scx, scy, unit, vec, pressed):
        r_base = unit * 0.155
        r_cap  = unit * 0.105
        Color(0.10, 0.11, 0.13, 1)
        Ellipse(pos=(scx - r_base, scy - r_base), size=(r_base * 2, r_base * 2))
        Color(0.28, 0.30, 0.36, 1)
        Line(circle=(scx, scy, r_base), width=dp(1.3))

        ox = vec[0] * (r_base - r_cap * 0.55)
        oy = -vec[1] * (r_base - r_cap * 0.55)
        moved = pressed or abs(vec[0]) > 0.12 or abs(vec[1]) > 0.12

        Color(*(SEL_CYAN if moved else (0.24, 0.25, 0.30, 1)))
        Ellipse(pos=(scx + ox - r_cap, scy + oy - r_cap), size=(r_cap * 2, r_cap * 2))
        Color(0.14, 0.15, 0.18, 1)
        Line(circle=(scx + ox, scy + oy, r_cap * 0.72), width=dp(1.2))

    def _pos_label(self, key, x, y, active):
        lbl = self._btn_labels.get(key)
        if not lbl:
            return
        lbl.center_x = x
        lbl.center_y = y
        lbl.color = WHITE if active else (0.78, 0.80, 0.85, 1)

    def _press(self, name, raw=None):
        if not name:
            if raw is not None:
                self._status.text = f"Botón #{raw}: sin asignar (usá 'Asignar botones')"
                self._status.color = TEXT_MAIN
            return
        self._pressed.add(name)
        self._last_pressed = self._label_of(name)
        tag = f"  (#{raw})" if raw is not None else ""
        self._status.text = f"Botón presionado: {self._last_pressed}{tag}"
        self._status.color = SEL_CYAN
        self._redraw_pad()

    def _release(self, name):
        if not name:
            return
        self._pressed.discard(name)
        if not self._pressed:
            self._status.text = f"Último botón: {self._last_pressed}"
            self._status.color = TEXT_MAIN
        self._redraw_pad()

    def _kdown(self, window, key, scancode, codepoint, modifier):
        if self.manager and self.manager.current != "controller_test":
            return False
        if key == 27:
            if self._wiz:
                self._wiz_stop()
            elif "b" not in self._pressed:
                Clock.schedule_once(lambda dt: self._go_back(), 0.05)
            return True
        if self._wiz:
            return True
        self._press(self.KEYMAP.get(key))
        return True

    def _kup(self, window, key, *a):
        if self.manager and self.manager.current != "controller_test":
            return False
        self._release(self.KEYMAP.get(key))
        return False

    def _joy_down(self, window, stickid, buttonid):
        if self.manager and self.manager.current != "controller_test":
            return
        if self._wiz:
            self._wiz_input(buttonid)
            return
        self._press(joy_logical(buttonid), buttonid)

    def _joy_up(self, window, stickid, buttonid):
        if self.manager and self.manager.current != "controller_test":
            return
        self._release(joy_logical(buttonid))

    def _joy_hat(self, window, stickid, hatid, value):
        if self.manager and self.manager.current != "controller_test":
            return
        x, y = value
        if self._wiz:
            if self.WIZ_STEPS[self._wiz_i] in ("up", "down", "left", "right") and (x or y):
                self._wiz_advance()      # la cruceta ya llega como "hat": no hace falta asignarla
            return
        for btn, cond in [("left", x < 0), ("right", x > 0), ("up", y > 0), ("down", y < 0)]:
            if cond:
                self._press(btn)
            else:
                self._release(btn)

    def _joy_axis(self, window, stickid, axisid, value):
        if self.manager and self.manager.current != "controller_test":
            return
        norm = max(-1.0, min(1.0, value / 32768.0 if abs(value) > 1.5 else float(value)))
        if abs(norm) < 0.08:
            norm = 0.0

        if self._wiz:
            if axisid in (4, 5) and norm > 0.45 and self.WIZ_STEPS[self._wiz_i] in ("lt", "rt"):
                self._wiz_advance()      # los gatillos analógicos ya funcionan como eje
            return

        if axisid == 0:
            self._ls[0] = norm
        elif axisid == 1:
            self._ls[1] = norm
        elif axisid == 2:
            self._rs[0] = norm
        elif axisid == 3:
            self._rs[1] = norm
        elif axisid == 4:
            self._press("lt") if norm > 0.45 else self._release("lt")
        elif axisid == 5:
            self._press("rt") if norm > 0.45 else self._release("rt")

        self._stick_info.text = (
            f"Stick Izq: ({self._ls[0]:+.2f}, {-self._ls[1]:+.2f})    |    "
            f"Stick Der: ({self._rs[0]:+.2f}, {-self._rs[1]:+.2f})"
        )
        self._redraw_pad()

    def _go_back(self):
        play_sound("back")
        if self.manager:
            self.manager.current = home_screen_name()


# ─────────────────────────────────────────────────────────────────────────────
# APLICACIÓN PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────

class SwitchLauncherApp(App):
    title = "NXDeck"

    def _config_path(self):
        return os.path.join(self.user_data_dir, "config.json")

    def load_config(self):
        default = {
            "force_mode": "auto",
            "dark_mode": False,
            "brightness": 0.80,
            "imported_apps": [],
            "hidden_apps": [],
            "sound_enabled": True,
            "overlay_autostart": True,
            "auto_update_check": True,
            "psp_folders": [],
            "nsw_folders": [],
            "ghb_folders": [],
            "launcher_theme": "switch",
            "xmb_style": "ps3",
            "xmb_color": "auto",
            "xmb_waves": True,
            "xmb_bg": "",
            "tile_scale": 0.0,
            "controller_profiles": {},
            "controller_types": {},
            "custom_names": {},
            "profiles": [],
            "active_profile": "",
        }
        try:
            with open(self._config_path(), "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                default.update(data)
        except Exception:
            pass
        self.config_data = default

    def save_config(self):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            with open(self._config_path(), "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def refresh_screens(self):
        try:
            for name in ("home", "xmb", "ps5", "settings", "controller_test", "import_apps", "eshop", "app_drawer", "captures", "profiles"):
                if not self.root.has_screen(name):
                    continue
                s = self.root.get_screen(name)
                if hasattr(s, "apply_theme"):
                    s.apply_theme()
        except Exception:
            pass

    def handle_action(self, action, data=None):
        if action in ("settings", "controller_test", "import_apps", "eshop", "app_drawer", "captures", "profiles"):
            try:
                self.root.current = action
                return True
            except Exception:
                return False
        if action == "quit":
            try:
                if not IS_PC:
                    stop_overlay()
                    try:
                        from jnius import autoclass
                        act = autoclass("org.kivy.android.PythonActivity").mActivity
                        try:
                            act.finishAndRemoveTask()
                        except Exception:
                            act.finish()
                        Process = autoclass("android.os.Process")
                        Clock.schedule_once(lambda dt: Process.killProcess(Process.myPid()), 0.6)
                    except Exception as e:
                        print(f"Error cerrando la app: {e}")
                self.stop()
                return True
            except Exception:
                return False
        return False

    def open_system_settings(self, kind):
        kind = (kind or "").lower()
        if not kind:
            return False

        if platform.system() == "Windows":
            uri_map = {
                "wifi": "ms-settings:network-wifi",
                "network": "ms-settings:network",
                "bluetooth": "ms-settings:bluetooth",
                "display": "ms-settings:display",
            }
            uri = uri_map.get(kind)
            if uri:
                try:
                    os.startfile(uri)
                    return True
                except Exception:
                    return False

        if not IS_PC:
            action_map = {
                "wifi": "android.settings.WIFI_SETTINGS",
                "network": "android.settings.WIRELESS_SETTINGS",
                "bluetooth": "android.settings.BLUETOOTH_SETTINGS",
                "display": "android.settings.DISPLAY_SETTINGS",
            }
            act = action_map.get(kind)
            if act:
                try:
                    from jnius import autoclass
                    PythonActivity = autoclass("org.kivy.android.PythonActivity")
                    Intent = autoclass("android.content.Intent")
                    intent = Intent(act)
                    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    PythonActivity.mActivity.startActivity(intent)
                    return True
                except Exception:
                    try:
                        subprocess.Popen(["am", "start", "-a", act],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return True
                    except Exception:
                        return False
        return False

    def set_system_brightness(self, value_0_1):
        try:
            v = max(0.0, min(1.0, float(value_0_1)))
        except Exception:
            return False

        if not IS_PC:
            level = int(round(255 * v))
            try:
                subprocess.Popen(
                    ["settings", "put", "system", "screen_brightness", str(level)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return True
            except Exception:
                return False
        return False

    def build(self):
        self.load_config()
        ensure_default_profile()
        apply_theme_from_config()
        refresh_controller()
        Clock.schedule_interval(lambda dt: poll_controller(), 5)
        sm = ScreenManager(transition=FadeTransition(duration=0.28))
        sm.add_widget(BootScreen(name="boot"))
        sm.add_widget(HomeScreen(name="home"))
        if self.config_data.get("launcher_theme") == "xmb":
            sm.add_widget(XmbScreen(name="xmb"))
        elif self.config_data.get("launcher_theme") == "ps5":
            sm.add_widget(Ps5Screen(name="ps5"))
        sm.add_widget(SettingsScreen(name="settings"))
        sm.add_widget(ControllerTestScreen(name="controller_test"))
        sm.add_widget(ImportAppsScreen(name="import_apps"))
        sm.add_widget(EshopScreen(name="eshop"))
        sm.add_widget(AppDrawerScreen(name="app_drawer"))
        sm.add_widget(CapturesScreen(name="captures"))
        sm.add_widget(ProfilesScreen(name="profiles"))
        sm.current = "boot"
        return sm

    def on_resume(self):
        resume_overlay_if_pending()
        try:
            self.root.get_screen("captures").refresh_if_active()
        except Exception:
            pass
        try:
            self.root.get_screen("home").refresh_playtime()
        except Exception:
            pass
        return True

    def on_start(self):
        try:
            fetch_psp_covers_async()
        except Exception:
            pass
        try:
            Clock.schedule_once(lambda dt: startup_update_check(self), 3.0)
        except Exception:
            pass
        try:
            from android.runnable import run_on_ui_thread
            from jnius import autoclass
            View = autoclass("android.view.View")

            @run_on_ui_thread
            def _fs():
                act = autoclass("org.kivy.android.PythonActivity").mActivity
                d = act.getWindow().getDecorView()
                f = (View.SYSTEM_UI_FLAG_FULLSCREEN
                     | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                     | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY)
                d.setSystemUiVisibility(f)

            _fs()
        except Exception:
            pass

        # Menu flotante automatico al abrir la app (la 1ra vez pide el permiso de superposicion)
        if not IS_PC and self.config_data.get("overlay_autostart", True):
            Clock.schedule_once(lambda dt: request_and_start_overlay(), 1.5)


if __name__ == "__main__":
    SwitchLauncherApp().run()