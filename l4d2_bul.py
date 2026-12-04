#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
L4D2 Sunucu Bulucu
==================
Steam'in resmi Web API'sinden Left 4 Dead 2 sunucularını çeker, açıp
kapatabildiğin filtrelere göre süzer ve her sunucunun ping'ini KENDİ
bilgisayarından ölçer.

Gereksinim : Python 3.8+ (python.org). Ek kütüphane gerekmez.
Çalıştırma : "L4D2 Sunucu Bulucu.pyw" dosyasına çift tıkla (konsol açılmaz).
             Hataları konsolda görmek için: py l4d2_bul.py
             İki dosya da AYNI klasörde durmalı.

Güvenlik
--------
* API anahtarı diske YAZILMAZ, ekrana veya loglara basılmaz. Her açılışta
  kutuya yapıştırırsın. İstersen STEAM_API_KEY ortam değişkenine koyarsan
  kutu otomatik dolar.
* Anahtar yalnızca HTTPS ile api.steampowered.com'a gider. Sertifika
  doğrulaması açıktır ve yönlendirmeler reddedilir (anahtar başka bir
  adrese sızamaz).
* Filtre seçimlerin, tablo sıralaması, dil, tema ve pencere boyutu
  %APPDATA%\\L4D2-Sunucu-Bulucu\\ayarlar.json dosyasına kaydedilir
  (Windows dışında ~/.config/l4d2-sunucu-bulucu/). API anahtarı bu dosyaya
  ASLA yazılmaz. Dosya okunurken her alan ayrıca doğrulanır.
* Sunuculardan gelen isim/harita gibi metinler güvenilmez kabul edilir:
  kontrol karakterleri temizlenir, uzunluk sınırlanır.
* Ping sorguları yalnızca Steam listesinden gelen, genel (public) IPv4
  adreslerine atılır. Yerel ağdaki/özel adreslere paket gönderilmez.
* Anahtarı yapıştırdıktan sonra pano otomatik temizlenir (sadece panoda
  anahtar varsa; başka bir şey kopyaladıysan ona dokunulmaz). İstersen
  Windows pano geçmişi (Win+V) de temizlenebilir.
"""

from __future__ import annotations

import ipaddress
import json
import os
import queue
import re
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except ImportError:  # Tkinter yoksa sadece yardım mesajı gösterilir
    tk = None

# --------------------------------------------------------------------------
# Sabitler
# --------------------------------------------------------------------------
APP_ID = 550                                   # Left 4 Dead 2
API_HOST = "api.steampowered.com"
API_URL = f"https://{API_HOST}/IGameServersService/GetServerList/v1/"
API_LIMIT = 20000                              # Steam'den istenecek en fazla sunucu
HTTP_TIMEOUT = 25                              # sn
MAX_API_BYTES = 50 * 1024 * 1024               # 50 MB üstü yanıtı reddet

UDP_TIMEOUT = 1.5                              # sn, tek sorgu için
UDP_WORKERS = 64                               # aynı anda kaç sunucuya ping
MAX_UDP_RESPONSE = 4096
MAX_PING_TARGETS = 1500                        # bundan fazla adaya ping atma

KEY_RE = re.compile(r"[0-9A-Fa-f]{32}")
STANDARD_MAP_RE = re.compile(r"c\d{1,2}m\d_[a-z0-9_]+")   # c1m1_hotel gibi
# Valve resmi sunucu adı: "Valve Left4Dead 2 Frankfurt Server (srcds1003-fra-dpkt.429.94)"
# (Valve IP'leri değişse de bu ad kalıbı aynı kalıyor; taklit eden sadece gizlenir.)
VALVE_NAME_RE = re.compile(r"Valve Left4Dead 2 [^()]{1,40} Server \(srcds[0-9]+-")

# Valve'ın kendi sunucu ağları (resmi matchmaking sunucuları)
VALVE_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "155.133.224.0/19", "162.254.192.0/21", "103.10.124.0/23",
    "103.28.54.0/23", "146.66.152.0/21", "185.25.180.0/22",
    "205.196.6.0/24", "208.64.200.0/22", "208.78.164.0/22",
    "45.121.184.0/22", "153.254.86.0/24",
))

A2S_INFO = b"\xFF\xFF\xFF\xFFTSource Engine Query\x00"

# Ayar dosyası (yalnızca filtreler ve pencere; API anahtarı ASLA yazılmaz)
SETTINGS_DIR_WIN = "L4D2-Sunucu-Bulucu"        # %APPDATA% altında
SETTINGS_DIR_OTHER = "l4d2-sunucu-bulucu"      # ~/.config altında
SETTINGS_FILE = "ayarlar.json"
SETTINGS_VERSION = 1
MAX_SETTINGS_BYTES = 64 * 1024                 # 64 KB üstü dosyayı reddet
# GENxYÜK ya da GENxYÜK+X+Y (X/Y eksi olabilir: ikinci monitör)
GEOMETRY_RE = re.compile(r"([0-9]{1,5})x([0-9]{1,5})(?:\+(-?[0-9]{1,6})\+(-?[0-9]{1,6}))?")

# Başlangıç değerleri ("Varsayılanlara dön" de bunları kullanır)
DEFAULT_SORT_COL = "ping"
DEFAULT_SORT_DESC = False
DEFAULT_AUTO_CLEAR = True
DEFAULT_CLEAR_HISTORY = False
THEMES = ("system", "light", "dark")           # sistem = Windows'un uygulama teması
DEFAULT_THEME = "system"


# --------------------------------------------------------------------------
# Metinler (Türkçe / İngilizce)
# --------------------------------------------------------------------------
# Arka plan thread'leri metin değil ANAHTAR gönderir; çeviri ana thread'de,
# o anki dille yapılır (arama sürerken dil değişse de doğru görünür).
TEXTS = {
    "tr": {
        "app_title": "L4D2 Sunucu Bulucu",
        "lang_button": "English",
        "theme_label": "Tema:",
        "theme_system": "Sistem",
        "theme_light": "Açık",
        "theme_dark": "Koyu",
        "frame_key": " Steam API anahtarı (kaydedilmez) ",
        "show": "Göster",
        "clear": "Temizle",
        "auto_clear": "Panoyu otomatik temizle",
        "clear_history": "Pano geçmişini (Win+V) de temizle",
        "key_warning": "Anahtarı kimseyle paylaşma.",
        "frame_filters": " Filtreler (yeşil = açık) ",
        "f_exact_max": "Sunucu kapasitesi tam olarak",
        "f_min_real": "En az gerçek oyuncu (bot hariç)",
        "f_ping": "En yüksek ping (ms)",
        "f_name": "Sunucu adında şu geçsin",
        "f_versus": "Sadece Versus modu",
        "f_hide_full": "Dolu sunucuları gizle",
        "f_hide_official": "Valve'ın resmi sunucularını gizle",
        "f_standard_maps": "Sadece orijinal haritalar (modsuz)",
        "f_hide_password": "Şifreli sunucuları gizle",
        "f_hide_unreachable": "Yanıt vermeyen sunucuları gizle",
        "f_vac_only": "Sadece VAC korumalı sunucular",
        "search": "Ara",
        "stop": "Durdur",
        "reset": "Varsayılanlara dön",
        "copy_connect": "connect komutunu kopyala",
        "steam_connect": "Steam ile bağlan",
        "hint": "İpucu: satıra çift tıkla = kopyala. Sütun başlığına tıkla = sırala.",
        "col_ping": "Ping",
        "col_players": "Oyuncu",
        "col_map": "Harita",
        "col_name": "Sunucu adı",
        "col_addr": "Adres",
        "bots": "(+{n} bot)",
        "bots_one": "(+{n} bot)",              # İngilizcede tekil/çoğul farkı için
        "st_ready": "Anahtarı yapıştır, filtreleri seç ve Ara'ya bas.",
        "st_fetching": "Steam'den sunucu listesi alınıyor…",
        "st_pinging": "{n} aday sunucuya ping atılıyor…",
        "st_progress": "Ping ölçülüyor: {done}/{total}",
        "st_done": "{found} sunucu bulundu (Steam listesi: {listed}, ping atılan: {pinged})",
        "st_capped": " — sadece en kalabalık {cap} aday denendi",
        "st_hit_limit": " — Steam liste sınırına ulaşıldı, filtreleri daralt",
        "st_cancelled": "Arama durduruldu.",
        "st_stopping": "Durduruluyor…",
        "st_error": "Hata.",
        "st_copied": "Kopyalandı: {cmd}  →  oyunda konsola yapıştır",
        "st_key_cleared": "Anahtar panodan silindi.",
        "st_clip_failed": "Pano temizlenemedi!",
        "st_history_cleared": "Pano geçmişi temizlendi.",
        "st_history_failed": "Pano geçmişi temizlenemedi (Win+V ile elle silebilirsin).",
        "st_settings_bad": "Ayarlar okunamadı, varsayılanlar kullanılıyor.",
        "st_settings_reset": "Ayarlar varsayılanlara döndürüldü.",
        "dlg_key_title": "API anahtarı",
        "dlg_key_text": "Geçerli bir Steam API anahtarı yapıştır (32 karakter, 0-9 / A-F).",
        "dlg_invalid_title": "Geçersiz değer",
        "dlg_invalid_number": "'{label}' için {lo}-{hi} arası bir sayı gir.",
        "dlg_error_title": "Hata",
        "dlg_no_sel_title": "Seçim yok",
        "dlg_no_sel_text": "Önce listeden bir sunucu seç.",
        "dlg_reset_text": ("Filtreler, pano seçenekleri, tablo sıralaması ve pencere boyutu "
                           "başlangıç değerlerine dönsün mü?\n\n"
                           "API anahtarına, dil ve tema seçimine dokunulmaz."),
        "err_key_format": "API anahtarı 32 karakterlik bir kod olmalı (0-9, A-F).",
        "err_http_auth": ("Steam anahtarı reddetti (HTTP {code}). Anahtarı doğru "
                          "yapıştırdığından emin ol."),
        "err_http_429": "Çok sık istek gönderildi, biraz bekleyip tekrar dene.",
        "err_http_redirect": ("Steam beklenmedik bir yönlendirme yaptı, güvenlik "
                              "için istek durduruldu."),
        "err_http_other": "Steam API hata verdi (HTTP {code}). Sonra tekrar dene.",
        "err_ssl": ("Steam ile güvenli bağlantı doğrulanamadı. İstek "
                    "güvenlik için durduruldu."),
        "err_no_conn": "Steam'e bağlanılamadı. İnternet bağlantını kontrol et.",
        "err_timeout": "Steam zamanında cevap vermedi, tekrar dene.",
        "err_too_big": "Steam'den gelen yanıt beklenenden çok büyük.",
        "err_bad_resp": "Steam'den beklenmeyen bir yanıt geldi.",
        "err_unexpected": "Beklenmeyen bir hata oluştu ({kind}).",
        "err_callback": ("Beklenmeyen bir hata oluştu ({where}).\n\n"
                         "Program çalışmaya devam ediyor. Sorun sürerse programı "
                         "kapatıp yeniden aç."),
        "err_startup": "Program başlatılamadı ({where}).",
        "tkinter_help": (
            "Tkinter (Python'un pencere kütüphanesi) bulunamadı.\n\n"
            "Windows / macOS: Python'u python.org'dan kurarken 'tcl/tk and IDLE' "
            "seçeneğinin işaretli olduğundan emin ol.\n"
            "Linux: Debian/Ubuntu'da 'sudo apt install python3-tk', Fedora'da "
            "'sudo dnf install python3-tkinter' komutunu çalıştır."),
    },
    "en": {
        "app_title": "L4D2 Server Finder",
        "lang_button": "Türkçe",
        "theme_label": "Theme:",
        "theme_system": "System",
        "theme_light": "Light",
        "theme_dark": "Dark",
        "frame_key": " Steam API key (not saved) ",
        "show": "Show",
        "clear": "Clear",
        "auto_clear": "Auto-clear clipboard",
        "clear_history": "Also clear clipboard history (Win+V)",
        "key_warning": "Never share your key.",
        "frame_filters": " Filters (green = on) ",
        "f_exact_max": "Server capacity exactly",
        "f_min_real": "Min. real players (no bots)",
        "f_ping": "Max ping (ms)",
        "f_name": "Server name contains",
        "f_versus": "Versus mode only",
        "f_hide_full": "Hide full servers",
        "f_hide_official": "Hide official Valve servers",
        "f_standard_maps": "Original maps only (no mods)",
        "f_hide_password": "Hide password-protected servers",
        "f_hide_unreachable": "Hide unresponsive servers",
        "f_vac_only": "VAC-secured servers only",
        "search": "Search",
        "stop": "Stop",
        "reset": "Reset to defaults",
        "copy_connect": "Copy connect command",
        "steam_connect": "Connect via Steam",
        "hint": "Tip: double-click a row = copy. Click a column header = sort.",
        "col_ping": "Ping",
        "col_players": "Players",
        "col_map": "Map",
        "col_name": "Server name",
        "col_addr": "Address",
        "bots": "(+{n} bots)",
        "bots_one": "(+{n} bot)",
        "st_ready": "Paste your key, choose filters and press Search.",
        "st_fetching": "Fetching the server list from Steam…",
        "st_pinging": "Pinging {n} candidate servers…",
        "st_progress": "Measuring ping: {done}/{total}",
        "st_done": "Servers found: {found} (Steam list: {listed}, pinged: {pinged})",
        "st_capped": " — only the {cap} busiest candidates were tried",
        "st_hit_limit": " — Steam's list limit was reached, narrow the filters",
        "st_cancelled": "Search stopped.",
        "st_stopping": "Stopping…",
        "st_error": "Error.",
        "st_copied": "Copied: {cmd}  →  paste it into the in-game console",
        "st_key_cleared": "Key removed from the clipboard.",
        "st_clip_failed": "Could not clear the clipboard!",
        "st_history_cleared": "Clipboard history cleared.",
        "st_history_failed": "Could not clear the clipboard history (you can do it with Win+V).",
        "st_settings_bad": "Settings could not be read; using defaults.",
        "st_settings_reset": "Settings were reset to defaults.",
        "dlg_key_title": "API key",
        "dlg_key_text": "Paste a valid Steam API key (32 characters, 0-9 / A-F).",
        "dlg_invalid_title": "Invalid value",
        "dlg_invalid_number": "Enter a number between {lo} and {hi} for '{label}'.",
        "dlg_error_title": "Error",
        "dlg_no_sel_title": "No selection",
        "dlg_no_sel_text": "Select a server from the list first.",
        "dlg_reset_text": ("Reset filters, clipboard options, table sorting and window "
                           "size to their defaults?\n\n"
                           "Your API key, language and theme choices are not touched."),
        "err_key_format": "The API key must be a 32-character code (0-9, A-F).",
        "err_http_auth": ("Steam rejected the key (HTTP {code}). Make sure you "
                          "pasted it correctly."),
        "err_http_429": "Too many requests; wait a bit and try again.",
        "err_http_redirect": ("Steam sent an unexpected redirect; the request was "
                              "stopped for safety."),
        "err_http_other": "The Steam API returned an error (HTTP {code}). Try again later.",
        "err_ssl": ("Could not verify the secure connection to Steam. The request "
                    "was stopped for safety."),
        "err_no_conn": "Could not connect to Steam. Check your internet connection.",
        "err_timeout": "Steam did not respond in time; try again.",
        "err_too_big": "The response from Steam was unexpectedly large.",
        "err_bad_resp": "Unexpected response from Steam.",
        "err_unexpected": "An unexpected error occurred ({kind}).",
        "err_callback": ("An unexpected error occurred ({where}).\n\n"
                         "The program keeps running. If the problem persists, "
                         "close and reopen it."),
        "err_startup": "The program could not start ({where}).",
        "tkinter_help": (
            "Tkinter (Python's GUI library) was not found.\n\n"
            "Windows / macOS: when installing Python from python.org, make sure "
            "'tcl/tk and IDLE' is checked.\n"
            "Linux: run 'sudo apt install python3-tk' on Debian/Ubuntu or "
            "'sudo dnf install python3-tkinter' on Fedora."),
    },
}
LANGUAGES = tuple(TEXTS)
_lang = "tr"                                   # o anki arayüz dili


def system_language() -> str:
    """İlk açılış dili: sistem Türkçeyse 'tr', değilse 'en'.
    Windows'ta arayüz dili Türkçe YA DA konum Türkiye ise Türkçe sayılır
    (Türkiye'de pek çok kişi İngilizce Windows kullanıyor)."""
    if os.name == "nt":
        try:
            import ctypes
            k32 = ctypes.windll.kernel32
            if k32.GetUserDefaultUILanguage() & 0x3FF == 0x1F:   # 0x1F = Türkçe
                return "tr"
            return "tr" if k32.GetUserGeoID(16) == 235 else "en"   # 16: ülke, 235: Türkiye
        except Exception:
            pass
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if value:
            return "tr" if value.lower().startswith("tr") else "en"
    return "en"


def set_language(lang: str) -> None:
    global _lang
    if lang in TEXTS:
        _lang = lang


def get_language() -> str:
    return _lang


def T(key: str, **params) -> str:
    """Metni o anki dilde döndürür; eksikse Türkçesi, o da yoksa anahtarın kendisi."""
    text = TEXTS[_lang].get(key) or TEXTS["tr"].get(key) or key
    if not params:
        return text
    try:
        return text.format(**params)
    except (KeyError, IndexError, ValueError):
        return text


class UserFacingError(Exception):
    """Kullanıcıya gösterilebilecek (sır içermeyen) hata: metin anahtarı + değerler."""

    def __init__(self, key: str, **params):
        super().__init__(key)
        self.key, self.params = key, params


# --------------------------------------------------------------------------
# Yardımcılar
# --------------------------------------------------------------------------
def clean_text(value, max_len: int = 80) -> str:
    """Sunucudan gelen metni güvenli ve ekranda düzgün görünür hale getirir."""
    if not isinstance(value, str):
        return ""
    out = []
    for ch in value[: max_len * 4]:
        if ord(ch) > 0xFFFF:                       # Tk bazı emojileri çizemez
            out.append("?")
        elif unicodedata.category(ch)[0] == "C":   # kontrol/biçim karakterleri
            out.append(" ")
        else:
            out.append(ch)
    text = " ".join("".join(out).split())
    if len(text) > max_len:
        text = text[: max_len - 1] + "…"
    return text


def to_int(value, lo: int, hi: int, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    return n if lo <= n <= hi else default


def parse_ipv4(text, allow_private: bool = False):
    if not isinstance(text, str):
        return None
    try:
        ip = ipaddress.IPv4Address(text)
    except ValueError:
        return None
    if not allow_private and (not ip.is_global or ip.is_multicast):
        return None
    return ip


def is_valve_official(ip: ipaddress.IPv4Address, name: str = "") -> bool:
    """Valve'ın resmi sunucusu mu? IP listesi eskiyebildiği için ada da bakılır."""
    return any(ip in net for net in VALVE_NETWORKS) or bool(VALVE_NAME_RE.match(name))


def real_players(s: dict) -> int:
    return max(s["players"] - s["bots"], 0)


def parse_api_server(raw, allow_private: bool = False):
    """Steam API'den gelen tek sunucu kaydını doğrulayıp sadeleştirir."""
    if not isinstance(raw, dict):
        return None
    addr = raw.get("addr")
    if not isinstance(addr, str) or addr.count(":") != 1:
        return None
    host, _, qport_txt = addr.partition(":")
    ip = parse_ipv4(host, allow_private)
    qport = to_int(qport_txt, 1, 65535, 0)
    if ip is None or qport == 0:
        return None
    name = clean_text(raw.get("name"), 80)
    return {
        "ip": str(ip),
        "query_port": qport,
        "game_port": to_int(raw.get("gameport", qport), 1, 65535, qport),
        "name": name,
        "map": clean_text(raw.get("map"), 48),
        "players": to_int(raw.get("players"), 0, 255, 0),
        "bots": to_int(raw.get("bots"), 0, 255, 0),
        "max_players": to_int(raw.get("max_players"), 0, 255, 0),
        "tags": clean_text(raw.get("gametype"), 200).lower(),
        "secure": raw.get("secure") is True,
        "official": is_valve_official(ip, name),
        "password": False,
        "ping": None,
    }


# --------------------------------------------------------------------------
# Pano (clipboard) temizliği
# --------------------------------------------------------------------------
def clear_system_clipboard(root=None) -> bool:
    """Sistem panosunu boşaltır. Windows'ta doğrudan Win32 API kullanır."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.OpenClipboard.argtypes = [wintypes.HWND]
            user32.OpenClipboard.restype = wintypes.BOOL
            user32.EmptyClipboard.restype = wintypes.BOOL
            user32.CloseClipboard.restype = wintypes.BOOL
            for _ in range(10):            # pano başka programda kilitliyse bekle
                if user32.OpenClipboard(None):
                    try:
                        return bool(user32.EmptyClipboard())
                    finally:
                        user32.CloseClipboard()
                time.sleep(0.05)
        except Exception:
            pass
    if root is not None:                   # yedek yol (Windows dışı)
        try:
            root.clipboard_clear()
            root.clipboard_append("")
            root.update()
            return True
        except Exception:
            pass
    return False


# Sabit komut: içine kullanıcıdan/dışarıdan gelen hiçbir veri girmez.
_PS_CLEAR_HISTORY = (
    "[Windows.ApplicationModel.DataTransfer.Clipboard,"
    "Windows.ApplicationModel.DataTransfer,ContentType=WindowsRuntime] | Out-Null; "
    "if ([Windows.ApplicationModel.DataTransfer.Clipboard]::ClearHistory()) "
    "{ exit 0 } else { exit 1 }"
)


def clear_clipboard_history() -> bool:
    """Windows pano geçmişini (Win+V) temizler. Sabitlenmiş öğeler kalır."""
    if os.name != "nt":
        return False
    # Tam yol: PATH'e konmuş sahte bir powershell.exe çalıştırılamaz.
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                       "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    if not os.path.isfile(exe):
        return False
    try:
        r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", _PS_CLEAR_HISTORY],
                           capture_output=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


# --------------------------------------------------------------------------
# Filtreler
# --------------------------------------------------------------------------
def build_master_filter(o: dict) -> str:
    parts = [f"\\appid\\{APP_ID}", "\\dedicated\\1"]
    if o["min_real_on"] and o["min_real"] > 0:
        parts.append("\\empty\\1")       # Steam tarafında boşları ele
    if o["vac_only"]:
        parts.append("\\secure\\1")
    return "".join(parts)


def passes_prefilter(s: dict, o: dict) -> bool:
    real = real_players(s)
    if o["exact_max_on"] and s["max_players"] != o["exact_max"]:
        return False
    if o["min_real_on"] and real < o["min_real"]:
        return False
    if o["hide_full"] and s["max_players"] and real >= s["max_players"]:
        return False
    if o["hide_official"] and s["official"]:
        return False
    if o["standard_maps"] and not STANDARD_MAP_RE.fullmatch(s["map"].lower()):
        return False
    if o["vac_only"] and not s["secure"]:
        return False
    if o["versus"] and "versus" not in s["tags"] and "versus" not in s["name"].lower():
        return False
    if o["name_on"] and o["name_text"] and o["name_text"].casefold() not in s["name"].casefold():
        return False
    return True


def passes_postfilter(s: dict, o: dict) -> bool:
    if s["ping"] is None:
        if o["hide_unreachable"]:
            return False
    elif o["ping_on"] and s["ping"] > o["ping_max"]:
        return False
    if o["hide_password"] and s["password"]:
        return False
    return passes_prefilter(s, o)        # canlı verilerle tekrar kontrol


# --------------------------------------------------------------------------
# Steam Web API
# --------------------------------------------------------------------------
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Yönlendirmeleri reddet: anahtar içeren URL başka yere gitmesin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_servers(key: str, master_filter: str) -> list:
    if not KEY_RE.fullmatch(key or ""):
        raise UserFacingError("err_key_format")

    query = urllib.parse.urlencode(
        {"key": key, "filter": master_filter, "limit": API_LIMIT})
    req = urllib.request.Request(
        f"{API_URL}?{query}",
        headers={"User-Agent": "L4D2-Sunucu-Bulucu/1.0", "Accept": "application/json"})
    ctx = ssl.create_default_context()          # sertifika doğrulaması AÇIK
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=ctx))

    try:
        with opener.open(req, timeout=HTTP_TIMEOUT) as resp:
            body = resp.read(MAX_API_BYTES + 1)
    except urllib.error.HTTPError as e:
        code = e.code
        e.close()
        if code in (401, 403):
            raise UserFacingError("err_http_auth", code=code) from None
        if code == 429:
            raise UserFacingError("err_http_429") from None
        if 300 <= code < 400:
            raise UserFacingError("err_http_redirect") from None
        raise UserFacingError("err_http_other", code=code) from None
    except urllib.error.URLError as e:
        if isinstance(e.reason, ssl.SSLError):
            raise UserFacingError("err_ssl") from None
        raise UserFacingError("err_no_conn") from None
    except (TimeoutError, socket.timeout):
        raise UserFacingError("err_timeout") from None

    if len(body) > MAX_API_BYTES:
        raise UserFacingError("err_too_big")
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise UserFacingError("err_bad_resp") from None

    response = data.get("response") if isinstance(data, dict) else None
    if not isinstance(response, dict):
        raise UserFacingError("err_bad_resp")
    servers = response.get("servers", [])
    return servers if isinstance(servers, list) else []


# --------------------------------------------------------------------------
# Ping (A2S_INFO sorgusu)
# --------------------------------------------------------------------------
class _Reader:
    """Sınır kontrollü küçük ikili okuyucu: bozuk paket programı çökertmez."""

    def __init__(self, data: bytes):
        self.d, self.i = data, 0

    def _need(self, n: int):
        if self.i + n > len(self.d):
            raise ValueError("kısa paket")

    def byte(self) -> int:
        self._need(1)
        v = self.d[self.i]
        self.i += 1
        return v

    def ushort(self) -> int:
        self._need(2)
        v = struct.unpack_from("<H", self.d, self.i)[0]
        self.i += 2
        return v

    def skip(self, n: int):
        self._need(n)
        self.i += n

    def cstr(self, max_len: int = 128) -> str:
        end = self.d.find(b"\x00", self.i)
        if end == -1:
            raise ValueError("bitmeyen metin")
        raw = self.d[self.i:end]
        self.i = end + 1
        return clean_text(raw.decode("utf-8", "replace"), max_len)


def parse_a2s_info(payload: bytes):
    """A2S_INFO yanıtını ('I' başlığından sonrası) çözer. Bozuksa None."""
    r = _Reader(payload)
    try:
        r.byte()                       # protokol
        name = r.cstr(80)
        map_ = r.cstr(48)
        r.cstr()                       # klasör
        r.cstr()                       # oyun adı
        r.ushort()                     # app id
        players = r.byte()
        max_players = r.byte()
        bots = r.byte()
        r.byte()                       # sunucu tipi
        r.byte()                       # işletim sistemi
        visibility = r.byte()          # 1 = şifreli
        vac = r.byte()
        r.cstr()                       # sürüm
    except ValueError:
        return None

    keywords = ""
    try:                               # isteğe bağlı ek alanlar
        edf = r.byte()
        if edf & 0x80:
            r.skip(2)                  # oyun portu
        if edf & 0x10:
            r.skip(8)                  # steam id
        if edf & 0x40:
            r.skip(2)                  # SourceTV portu
            r.cstr()                   # SourceTV adı
        if edf & 0x20:
            keywords = r.cstr(200)
    except ValueError:
        pass

    return {"name": name, "map": map_, "players": players, "max_players": max_players,
            "bots": bots, "password": visibility == 1, "vac": vac == 1,
            "keywords": keywords.lower()}


def a2s_query(ip: str, port: int, timeout: float = UDP_TIMEOUT):
    """(ping_ms, bilgi | None) döndürür; cevap yoksa None."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(timeout)
            s.connect((ip, port))      # sadece bu adresten gelen paketleri kabul et
            payload = A2S_INFO
            for _ in range(3):         # en fazla 2 "challenge" turu
                t0 = time.perf_counter()
                s.send(payload)
                data = s.recv(MAX_UDP_RESPONSE)
                rtt = (time.perf_counter() - t0) * 1000.0
                if len(data) < 5:
                    return None
                if data[:4] == b"\xFF\xFF\xFF\xFF":
                    kind = data[4]
                    if kind == 0x41 and len(data) >= 9:          # 'A' challenge
                        payload = A2S_INFO + data[5:9]
                        continue
                    if kind == 0x49:                             # 'I' bilgi
                        return rtt, parse_a2s_info(data[5:])
                    return None
                if data[:4] == b"\xFE\xFF\xFF\xFF":              # bölünmüş paket
                    return rtt, None
                return None
    except OSError:                    # zaman aşımı, ulaşılamayan port vb.
        return None
    return None


def apply_live_info(s: dict, info) -> None:
    if not info:
        return
    s["players"] = info["players"]
    s["bots"] = info["bots"]
    s["max_players"] = info["max_players"]
    if info["map"]:
        s["map"] = info["map"]
    s["password"] = info["password"]
    s["secure"] = s["secure"] or info["vac"]
    if info["keywords"]:
        s["tags"] = ",".join(t for t in (s["tags"], info["keywords"]) if t)


# --------------------------------------------------------------------------
# Arama işi (arka planda çalışır, arayüzü dondurmaz)
# --------------------------------------------------------------------------
def run_search(key: str, opts: dict, stop: threading.Event, post) -> None:
    """Mesajlar metin değil metin ANAHTARI taşır: ("status", anahtar, {değerler})."""
    try:
        post("status", "st_fetching", {})
        raw_list = fetch_servers(key, build_master_filter(opts))
        key = None                     # artık gerek yok

        servers, seen = [], set()
        for raw in raw_list:
            s = parse_api_server(raw)
            if s is None:
                continue
            ident = (s["ip"], s["query_port"])
            if ident in seen:
                continue
            seen.add(ident)
            servers.append(s)

        candidates = [s for s in servers if passes_prefilter(s, opts)]
        candidates.sort(key=real_players, reverse=True)
        capped = len(candidates) > MAX_PING_TARGETS
        candidates = candidates[:MAX_PING_TARGETS]

        if stop.is_set():
            post("cancelled")
            return

        n = len(candidates)
        post("status", "st_pinging", {"n": n})
        post("progress", 0, n)
        done = 0
        if n:
            with ThreadPoolExecutor(max_workers=UDP_WORKERS) as pool:
                futures = {pool.submit(a2s_query, s["ip"], s["query_port"]): s
                           for s in candidates}
                for fut in as_completed(futures):
                    srv = futures[fut]
                    try:
                        res = fut.result()
                    except Exception:
                        res = None
                    if res:
                        srv["ping"] = int(round(res[0]))
                        apply_live_info(srv, res[1])
                    done += 1
                    if done % 10 == 0 or done == n:
                        post("progress", done, n)
                    if stop.is_set():
                        for f in futures:
                            f.cancel()
                        break

        if stop.is_set():
            post("cancelled")
            return

        results = [s for s in candidates if passes_postfilter(s, opts)]
        results.sort(key=lambda s: (s["ping"] is None, s["ping"] or 0))
        post("done", results, {"listed": len(servers), "pinged": n, "capped": capped,
                               "hit_limit": len(raw_list) >= API_LIMIT})
    except UserFacingError as e:
        post("error", e.key, e.params)
    except Exception as e:             # ayrıntı (ve olası sır) sızdırma
        post("error", "err_unexpected", {"kind": type(e).__name__})


# --------------------------------------------------------------------------
# Arayüz
# --------------------------------------------------------------------------
MIN_WINDOW_HEIGHT = 620                        # en küçük genişlik içeriğe göre hesaplanır

# (anahtar, etiket metni anahtarı, varsayılan, değer alanı | None)
# değer alanı: (anahtar, varsayılan, en az, en çok)  ya da  (anahtar, "", "text")
VALUE_TOGGLES = [
    ("exact_max_on", "f_exact_max", True, ("exact_max", 8, 1, 32)),
    ("min_real_on", "f_min_real", True, ("min_real", 1, 1, 32)),
    ("ping_on", "f_ping", True, ("ping_max", 150, 10, 999)),
    ("name_on", "f_name", False, ("name_text", "", "text")),
]
SIMPLE_TOGGLES = [
    ("versus", "f_versus", False),        # "versus" etiketi olmayan çok sunucu var
    ("hide_full", "f_hide_full", True),
    ("hide_official", "f_hide_official", True),
    ("standard_maps", "f_standard_maps", True),
    ("hide_password", "f_hide_password", True),
    ("hide_unreachable", "f_hide_unreachable", True),
    ("vac_only", "f_vac_only", False),
]

# (sütun, başlık metni anahtarı, genişlik)
COLUMNS = [
    ("ping", "col_ping", 70),
    ("players", "col_players", 110),
    ("map", "col_map", 170),
    ("name", "col_name", 380),
    ("addr", "col_addr", 170),
]


# --------------------------------------------------------------------------
# Tema (açık / koyu)
# --------------------------------------------------------------------------
# Açık temada ttk widget'ları sistemin kendi görünümünü kullanır; burada
# yalnızca bizim boyadığımız parçalar var. Koyu temada her şey buradan.
COLORS = {
    "light": {
        "toggle_on": "#8fe39a", "toggle_off": "#e4e4e4", "toggle_active": "#d2d2d2",
        "toggle_fg": "#000000", "warning": "#a33", "hint": "#555",
    },
    "dark": {
        "bg": "#1f1f1f", "field": "#2b2b2b", "fg": "#e6e6e6", "border": "#3c3c3c",
        "button": "#333333", "button_active": "#3d3d3d", "select": "#2f5f8a",
        "disabled": "#6b6b6b",
        "toggle_on": "#2e7d46", "toggle_off": "#3a3a3a", "toggle_active": "#454545",
        "toggle_fg": "#e6e6e6", "warning": "#ff8a80", "hint": "#9e9e9e",
    },
}
THEME_CHECK_MS = 3000                          # "Sistem" seçiliyken Windows teması kontrolü


def system_prefers_dark() -> bool:
    """Windows'ta uygulamalar için koyu mod seçiliyse True. Diğer sistemlerde
    (ya da okunamazsa) False: açık tema."""
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            value, kind = winreg.QueryValueEx(k, "AppsUseLightTheme")
        return kind == winreg.REG_DWORD and value == 0
    except (ImportError, OSError):
        return False


def set_dark_titlebar(root, dark: bool) -> None:
    """Windows 10/11'de pencerenin başlık çubuğunu koyu/açık yapar.
    Başka sistemlerde ya da eski Windows'ta sessizce hiçbir şey yapmaz."""
    if os.name != "nt":
        return
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        if not hwnd:
            return
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):                  # DWMWA_USE_IMMERSIVE_DARK_MODE (yeni / eski)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                break
        # Çerçeve yeniden çizilsin (NOSIZE|NOMOVE|NOZORDER|NOACTIVATE|FRAMECHANGED)
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x37)
    except Exception:
        pass


# --------------------------------------------------------------------------
# Ayarlar (kaydet / yükle) — Tk'dan bağımsız, ayrıca denenebilir
# --------------------------------------------------------------------------
_TOGGLE_KEYS = frozenset([t[0] for t in VALUE_TOGGLES] + [t[0] for t in SIMPLE_TOGGLES])
_VALUE_SPECS = {t[3][0]: t[3] for t in VALUE_TOGGLES}
_COLUMN_IDS = tuple(c[0] for c in COLUMNS)
_BOOL_FIELDS = ("auto_clear", "clear_history", "sort_desc", "zoomed")


def settings_path() -> str:
    """Ayar dosyasının yolu. Scriptin yanına DEĞİL, kullanıcı klasörüne."""
    home = os.path.expanduser("~")
    if os.name == "nt":
        base = os.environ.get("APPDATA", "")
        if not os.path.isabs(base):
            base = os.path.join(home, "AppData", "Roaming")
        return os.path.join(base, SETTINGS_DIR_WIN, SETTINGS_FILE)
    base = os.environ.get("XDG_CONFIG_HOME", "")
    if not os.path.isabs(base):                # göreli yol XDG'ye göre yok sayılır
        base = os.path.join(home, ".config")
    return os.path.join(base, SETTINGS_DIR_OTHER, SETTINGS_FILE)


def default_settings() -> dict:
    """Koddaki başlangıç değerleri (pencere boyutu hariç)."""
    toggles = {k: d for k, _label, d, _spec in VALUE_TOGGLES}
    toggles.update({k: d for k, _label, d in SIMPLE_TOGGLES})
    return {
        "surum": SETTINGS_VERSION,
        "toggles": toggles,
        "values": {spec[0]: spec[1] for _k, _label, _d, spec in VALUE_TOGGLES},
        "auto_clear": DEFAULT_AUTO_CLEAR,
        "clear_history": DEFAULT_CLEAR_HISTORY,
        "sort_col": DEFAULT_SORT_COL,
        "sort_desc": DEFAULT_SORT_DESC,
    }


def parse_geometry(text):
    """'GENxYÜK+X+Y' -> (gen, yük, x, y); konum yoksa x ve y None. Bozuksa None."""
    m = GEOMETRY_RE.fullmatch(text) if isinstance(text, str) else None
    if not m:
        return None
    w, h = int(m.group(1)), int(m.group(2))
    if w < 1 or h < 1:
        return None
    if m.group(3) is None:
        return w, h, None, None
    return w, h, int(m.group(3)), int(m.group(4))


def scrub_secrets(data: dict) -> dict:
    """Metin alanına yanlışlıkla API anahtarı yapıştırıldıysa o alanı boşaltır."""
    values = data.get("values")
    if isinstance(values, dict):
        text = values.get("name_text")
        if isinstance(text, str) and KEY_RE.search(text):
            data = dict(data, values=dict(values, name_text=""))
    return data


def sanitize_settings(raw) -> dict:
    """Dosyadan okunan veriyi doğrular. Geçersiz alan tek başına atlanır."""
    if not isinstance(raw, dict):
        return {}
    ver = raw.get("surum")
    if isinstance(ver, bool) or ver != SETTINGS_VERSION:   # True == 1 olmasın
        return {}
    out = {"surum": SETTINGS_VERSION}

    toggles = raw.get("toggles")
    if isinstance(toggles, dict):
        clean = {k: v for k, v in toggles.items()
                 if k in _TOGGLE_KEYS and isinstance(v, bool)}
        if clean:
            out["toggles"] = clean

    values = raw.get("values")
    if isinstance(values, dict):
        clean = {}
        for vkey, spec in _VALUE_SPECS.items():
            v = values.get(vkey)
            if spec[2] == "text":
                if isinstance(v, str):
                    clean[vkey] = clean_text(v, 40)
            elif (isinstance(v, int) and not isinstance(v, bool)
                  and spec[2] <= v <= spec[3]):
                clean[vkey] = v                # "8", 8.5, 1e999 kabul edilmez
        if clean:
            out["values"] = clean

    for k in _BOOL_FIELDS:
        if isinstance(raw.get(k), bool):
            out[k] = raw[k]
    sort_col = raw.get("sort_col")
    if isinstance(sort_col, str) and sort_col in _COLUMN_IDS:
        out["sort_col"] = sort_col
    lang = raw.get("lang")
    if isinstance(lang, str) and lang in LANGUAGES:
        out["lang"] = lang
    theme = raw.get("theme")
    if isinstance(theme, str) and theme in THEMES:
        out["theme"] = theme
    if parse_geometry(raw.get("geometry")) is not None:
        out["geometry"] = raw["geometry"]
    return scrub_secrets(out)


def load_settings(path: str):
    """Ayarları okur. Dosya yoksa {} , okunamaz/bozuksa None döner. Asla patlamaz."""
    try:
        if not os.path.exists(path):
            return {}
        if not os.path.isfile(path):           # klasör, boru vb. okunmaz
            return None
        with open(path, "rb") as f:
            body = f.read(MAX_SETTINGS_BYTES + 1)
    except OSError:
        return None
    if len(body) > MAX_SETTINGS_BYTES:
        return None
    try:
        raw = json.loads(body.decode("utf-8-sig"))   # Not Defteri BOM'u da olur
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    if not isinstance(raw, dict):
        return None
    return sanitize_settings(raw)


def save_settings(path: str, data: dict) -> bool:
    """Ayarları atomik olarak yazar (geçici dosya -> fsync -> replace)."""
    tmp = None
    try:
        text = json.dumps(scrub_secrets(data), ensure_ascii=False, indent=2)
        if KEY_RE.search(text):                # son savunma: anahtar deseni varsa yazma
            return False
        folder = os.path.dirname(path)
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".ayarlar-", suffix=".tmp", dir=folder)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        tmp = None
        return True
    except (OSError, TypeError, ValueError):
        return False
    finally:
        if tmp is not None:                    # yarım kalan geçici dosyayı sil
            try:
                os.remove(tmp)
            except OSError:
                pass


class App:
    def __init__(self, root):
        self.root = root
        # Kurulum bitene kadar gizli: ölçüm ve kayıtlı konum uygulanırken pencere
        # yanlış yerde görünmesin (sonda bir kez, doğru yerde açılır).
        root.withdraw()
        self._zoom_on_show = False
        set_language(system_language())        # kayıtlı seçim varsa aşağıda gelir
        root.title(T("app_title"))
        root.minsize(980, MIN_WINDOW_HEIGHT)   # widget'lar kurulunca içeriğe göre büyür
        self._error_box_open = False
        root.report_callback_exception = self._report_callback_error
        self.q: queue.Queue = queue.Queue()
        self.stop = threading.Event()
        self.worker = None
        self.results: list = []
        self.by_iid: dict = {}
        self.sort_col, self.sort_desc = DEFAULT_SORT_COL, DEFAULT_SORT_DESC

        self.toggle_vars: dict = {}
        self.value_vars: dict = {}
        self._texts: list = []                 # (widget, metin anahtarı): dil değişince
        self._status = [("st_ready", {})]      # durum yazısı da anahtar olarak tutulur
        self.style = ttk.Style(root)
        self._light_theme = self.style.theme_use()   # sistemin kendi ttk görünümü
        self._light_root_bg = root.cget("background")
        self.theme_var = tk.StringVar(value=DEFAULT_THEME)
        self._dark = None                      # o an uygulanan tema (None: henüz yok)
        self._toggles: list = []               # kendimiz boyadığımız açık/kapalı düğmeler

        self._build_top_bar()
        self._build_key_frame()
        self._build_filter_frame()
        self._build_action_frame()
        self._build_bottom()                   # tablodan ÖNCE: pencere kısalınca tablo küçülsün
        self._build_table()
        self._apply_theme()                    # varsayılan tema; kayıtlısı aşağıda gelir

        # Kayıtlı ayarlar (API anahtarı hariç), widget'lar kurulduktan sonra
        self.settings_file = settings_path()
        self._last_settings: dict = {}
        self._normal_geometry = None           # tam ekran değilkenki boyut/konum
        self._zoomed = False
        self._load_settings()
        root.bind("<Configure>", self._on_configure, add="+")

        env_key = os.environ.get("STEAM_API_KEY", "").strip()
        if KEY_RE.fullmatch(env_key):
            self.key_var.set(env_key)
        env_key = None

        root.protocol("WM_DELETE_WINDOW", self._on_close)
        root.after(100, self._poll)
        root.after(THEME_CHECK_MS, self._watch_system_theme)

        root.deiconify()
        set_dark_titlebar(root, self._dark)    # pencere çerçevesi ancak şimdi var
        if self._zoom_on_show:                 # tam ekran, pencere göründükten sonra
            self._set_zoomed(True)

    # ---- yapı -------------------------------------------------------------
    def _tx(self, widget, key: str):
        """Widget'ın metnini o anki dilde ayarlar ve dil değişimi için kaydeder."""
        widget.config(text=T(key))
        self._texts.append((widget, key))
        return widget

    def _build_top_bar(self):
        f = ttk.Frame(self.root)
        f.pack(fill="x", padx=10, pady=(8, 0))
        self._tx(ttk.Button(f, command=self._toggle_language),
                 "lang_button").pack(side="right")
        # Tema seçici (sağdan sola dizilir: Koyu, Açık, Sistem, "Tema:")
        for value in reversed(THEMES):
            self._tx(ttk.Radiobutton(f, variable=self.theme_var, value=value,
                                     style="Toolbutton", command=self._apply_theme),
                     "theme_" + value).pack(side="right", padx=(0, 2))
        self._tx(ttk.Label(f), "theme_label").pack(side="right", padx=(0, 6))

    def _build_key_frame(self):
        f = self._tx(ttk.LabelFrame(self.root), "frame_key")
        f.pack(fill="x", padx=10, pady=(4, 5))
        self.key_var = tk.StringVar()
        self.key_entry = ttk.Entry(f, textvariable=self.key_var, show="•", width=44)
        self.key_entry.pack(side="left", padx=8, pady=8)
        self.show_key = tk.BooleanVar(value=False)
        self._tx(ttk.Checkbutton(f, variable=self.show_key,
                                 command=self._toggle_key_visibility),
                 "show").pack(side="left", padx=4)
        self._tx(ttk.Button(f, command=lambda: self.key_var.set("")),
                 "clear").pack(side="left", padx=4)

        self.auto_clear_var = tk.BooleanVar(value=DEFAULT_AUTO_CLEAR)
        self.clear_history_var = tk.BooleanVar(value=DEFAULT_CLEAR_HISTORY)
        self._history_cleared = False
        for var, key, padx in ((self.auto_clear_var, "auto_clear", (14, 4)),
                               (self.clear_history_var, "clear_history", 4)):
            btn = tk.Checkbutton(f, variable=var, indicatoron=False,
                                 padx=10, pady=4, cursor="hand2")
            self._toggles.append(btn)          # renkleri temaya göre _apply_theme verir
            self._tx(btn, key).pack(side="left", padx=padx)
        self._warn_label = self._tx(ttk.Label(f), "key_warning")
        self._warn_label.pack(side="left", padx=12)

        # Geçerli bir anahtar yapıştırılınca kısa süre sonra panoyu temizle
        self._scrub_job = None
        self.key_var.trace_add("write", self._on_key_changed)

    def _toggle_button(self, parent, label, var, row, col, width=34):
        btn = tk.Checkbutton(parent, variable=var, indicatoron=False, relief="raised",
                             padx=10, pady=5, anchor="w", width=width,
                             cursor="hand2")
        self._toggles.append(btn)
        self._tx(btn, label)
        btn.grid(row=row, column=col, sticky="we", padx=4, pady=3)
        return btn

    def _build_filter_frame(self):
        f = self._tx(ttk.LabelFrame(self.root), "frame_filters")
        f.pack(fill="x", padx=10, pady=5)

        for row, (k, label, default, spec) in enumerate(VALUE_TOGGLES):
            var = tk.BooleanVar(value=default)
            self.toggle_vars[k] = var
            self._toggle_button(f, label, var, row, 0, width=30)
            vkey = spec[0]
            if spec[2] == "text":
                sv = tk.StringVar(value=spec[1])
                ttk.Entry(f, textvariable=sv, width=16).grid(row=row, column=1, sticky="w", padx=4)
            else:
                sv = tk.StringVar(value=str(spec[1]))
                ttk.Spinbox(f, from_=spec[2], to=spec[3], textvariable=sv,
                            width=6).grid(row=row, column=1, sticky="w", padx=4)
            self.value_vars[vkey] = (sv, spec, label)

        ttk.Separator(f, orient="vertical").grid(row=0, column=2, rowspan=4, sticky="ns", padx=10)

        for i, (k, label, default) in enumerate(SIMPLE_TOGGLES):
            var = tk.BooleanVar(value=default)
            self.toggle_vars[k] = var
            self._toggle_button(f, label, var, i % 4, 3 + i // 4, width=32)

    def _build_action_frame(self):
        f = ttk.Frame(self.root)
        f.pack(fill="x", padx=10, pady=5)
        self.search_btn = self._tx(ttk.Button(f, command=self.start_search, width=14), "search")
        self.search_btn.pack(side="left")
        self.stop_btn = self._tx(ttk.Button(f, command=self.stop_search,
                                            width=10, state="disabled"), "stop")
        self.stop_btn.pack(side="left", padx=6)
        self._tx(ttk.Button(f, command=self.reset_defaults), "reset").pack(side="left")
        self.progress = ttk.Progressbar(f, length=220, mode="determinate")
        self.progress.pack(side="left", padx=10)
        self.status_var = tk.StringVar(value=T("st_ready"))
        # width=1: uzun durum yazısı pencereyi genişletmesin, kalan yere sığsın
        ttk.Label(f, textvariable=self.status_var, width=1).pack(
            side="left", fill="x", expand=True, padx=6)

    def _build_table(self):
        f = ttk.Frame(self.root)
        f.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree = ttk.Treeview(f, columns=[c[0] for c in COLUMNS],
                                 show="headings", selectmode="browse")
        for cid, title, width in COLUMNS:
            self.tree.heading(cid, text=T(title), command=lambda c=cid: self._sort_by(c))
            self.tree.column(cid, width=width, anchor="w", stretch=(cid == "name"))
        sb = ttk.Scrollbar(f, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _e: self.copy_connect())

    def _build_bottom(self):
        f = ttk.Frame(self.root)
        f.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        self._tx(ttk.Button(f, command=self.copy_connect), "copy_connect").pack(side="left")
        self._tx(ttk.Button(f, command=self.open_in_steam),
                 "steam_connect").pack(side="left", padx=6)
        self._hint_label = self._tx(ttk.Label(f), "hint")
        self._hint_label.pack(side="left", padx=12)

    # ---- dil --------------------------------------------------------------
    def _set_language(self, lang: str):
        """Tüm arayüz metinlerini yeni dile çevirir (yeniden başlatmadan)."""
        set_language(lang)
        self.root.title(T("app_title"))
        for widget, key in self._texts:
            widget.config(text=T(key))
        for cid, key, _width in COLUMNS:
            self.tree.heading(cid, text=T(key))
        self._refresh_status()
        self._render()
        self._update_minsize()

    def _update_minsize(self):
        """En küçük pencere boyutu: düğmeler kesilmesin. Genişlik dile göre değişir.
        (Açılışta pencere gizliyken çağrılır; update_idletasks onu göstermez.)"""
        self.root.update_idletasks()
        _bx, _by, bw, bh = self._screen_bounds()
        self.root.minsize(min(self.root.winfo_reqwidth(), bw), min(MIN_WINDOW_HEIGHT, bh))

    def _toggle_language(self):
        self._set_language("en" if get_language() == "tr" else "tr")

    def _set_status(self, *parts):
        """Durum yazısı: (anahtar, {değerler}) parçaları; dil değişince yeniden çevrilir."""
        self._status = list(parts)
        self._refresh_status()

    def _refresh_status(self):
        self.status_var.set("".join(T(key, **params) for key, params in self._status))

    # ---- tema -------------------------------------------------------------
    def _wants_dark(self) -> bool:
        mode = self.theme_var.get()
        return mode == "dark" or (mode == "system" and system_prefers_dark())

    def _apply_theme(self):
        """Seçili temayı uygular; değişmediyse hiçbir şey yapmaz."""
        dark = self._wants_dark()
        if dark == self._dark:
            return
        self._dark = dark
        c = COLORS["dark" if dark else "light"]
        if dark:
            self._style_dark(c)
            self.root.configure(background=c["bg"])
        else:
            self.style.theme_use(self._light_theme)
            self.root.configure(background=self._light_root_bg)
        for btn in self._toggles:
            btn.config(selectcolor=c["toggle_on"], background=c["toggle_off"],
                       activebackground=c["toggle_active"], foreground=c["toggle_fg"],
                       activeforeground=c["toggle_fg"],
                       highlightbackground=c.get("bg", self._light_root_bg))
        self._warn_label.config(foreground=c["warning"])
        self._hint_label.config(foreground=c["hint"])
        set_dark_titlebar(self.root, dark)
        self._update_minsize()               # temalar arasında widget boyutu değişir

    def _style_dark(self, c: dict):
        """ttk widget'larını koyu renklere boyar. 'clam' teması renk
        ayarlarının çoğuna izin verir; sistemin kendi teması vermez."""
        s = self.style
        s.theme_use("clam" if self._light_theme != "clam" else "alt")
        s.configure(".", background=c["bg"], foreground=c["fg"],
                    fieldbackground=c["field"], bordercolor=c["border"],
                    lightcolor=c["border"], darkcolor=c["border"],
                    troughcolor=c["field"], focuscolor=c["fg"],
                    selectbackground=c["select"], selectforeground=c["fg"],
                    insertcolor=c["fg"], arrowcolor=c["fg"])
        s.map(".", foreground=[("disabled", c["disabled"])],
              background=[("disabled", c["bg"])])
        for name in ("TButton", "Toolbutton", "Treeview.Heading"):
            s.configure(name, background=c["button"])
            s.map(name, background=[("disabled", c["bg"]),
                                    ("pressed", c["select"]), ("selected", c["select"]),
                                    ("active", c["button_active"])],
                  foreground=[("disabled", c["disabled"])])
        for name in ("TEntry", "TSpinbox"):
            s.configure(name, fieldbackground=c["field"], foreground=c["fg"],
                        background=c["button"])
            s.map(name, fieldbackground=[("disabled", c["bg"])])
        s.configure("TCheckbutton", indicatorbackground=c["field"],
                    indicatorforeground=c["fg"])
        s.map("TCheckbutton", background=[("active", c["bg"])],
              indicatorbackground=[("pressed", c["button_active"])])
        s.configure("TLabelframe", background=c["bg"])
        s.configure("TLabelframe.Label", background=c["bg"], foreground=c["fg"])
        s.configure("Treeview", background=c["field"], fieldbackground=c["field"],
                    foreground=c["fg"])
        s.map("Treeview", background=[("selected", c["select"])],
              foreground=[("selected", "#ffffff")])
        s.configure("TProgressbar", background=c["toggle_on"], troughcolor=c["field"])
        s.configure("TScrollbar", background=c["button"], troughcolor=c["bg"])
        s.map("TScrollbar", background=[("active", c["button_active"])])

    def _watch_system_theme(self):
        """'Sistem' seçiliyken Windows'ta koyu/açık mod değişirse takip et."""
        try:
            if self.theme_var.get() == "system":
                self._apply_theme()
        finally:
            self.root.after(THEME_CHECK_MS, self._watch_system_theme)

    # ---- olaylar ----------------------------------------------------------
    def _toggle_key_visibility(self):
        self.key_entry.config(show="" if self.show_key.get() else "•")

    def _on_key_changed(self, *_):
        if self._scrub_job is not None:
            self.root.after_cancel(self._scrub_job)
            self._scrub_job = None
        if KEY_RE.fullmatch(self.key_var.get().strip()):
            self._history_cleared = False
            self._scrub_job = self.root.after(1500, self._scrub_clipboard)

    def _scrub_clipboard(self):
        """Panoda anahtar varsa siler; istenirse pano geçmişini de temizler."""
        self._scrub_job = None
        key = self.key_var.get().strip()
        if not KEY_RE.fullmatch(key):
            return
        if self.auto_clear_var.get():
            try:
                clip = self.root.clipboard_get()
            except tk.TclError:            # pano boş ya da metin değil
                clip = ""
            if isinstance(clip, str) and key.lower() in clip.lower():
                ok = clear_system_clipboard(self.root)
                self._set_status(("st_key_cleared" if ok else "st_clip_failed", {}))
        if self.clear_history_var.get() and not self._history_cleared:
            self._history_cleared = True
            threading.Thread(target=lambda: self._post(
                "status", "st_history_cleared" if clear_clipboard_history()
                else "st_history_failed", {}),
                daemon=True).start()

    def _collect_opts(self) -> dict:
        opts = {k: bool(v.get()) for k, v in self.toggle_vars.items()}
        for vkey, (sv, spec, label) in self.value_vars.items():
            if spec[2] == "text":
                opts[vkey] = clean_text(sv.get(), 40)
                continue
            try:
                n = int(sv.get().strip())
            except ValueError:
                n = None
            if n is None or not spec[2] <= n <= spec[3]:
                raise ValueError(T("dlg_invalid_number", label=T(label),
                                   lo=spec[2], hi=spec[3]))
            opts[vkey] = n
        return opts

    def start_search(self):
        if self.worker and self.worker.is_alive():
            return
        key = self.key_var.get().strip()
        if not KEY_RE.fullmatch(key):
            messagebox.showerror(T("dlg_key_title"), T("dlg_key_text"))
            return
        try:
            opts = self._collect_opts()
        except ValueError as e:
            messagebox.showerror(T("dlg_invalid_title"), str(e))
            return
        self._save_settings()                # program çökse bile son ayarlar kalsın

        if self._scrub_job is not None:      # beklemeden şimdi temizle
            self.root.after_cancel(self._scrub_job)
        self._scrub_clipboard()

        self.stop = threading.Event()
        self.search_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.progress.config(value=0, maximum=1)
        self.worker = threading.Thread(target=run_search,
                                       args=(key, opts, self.stop, self._post), daemon=True)
        key = None
        self.worker.start()

    def stop_search(self):
        self.stop.set()
        self._set_status(("st_stopping", {}))

    def _post(self, *msg):
        self.q.put(msg)

    def _report_callback_error(self, exc_type, exc, tb):
        """Düğme/zamanlayıcı içindeki hata: konsolsuzken de görünsün.
        Kutuya yalnızca hatanın türü ve yeri yazılır, metni yazılmaz."""
        if sys.stderr is not None:           # konsollu çalışmada tam döküm (eskisi gibi)
            traceback.print_exception(exc_type, exc, tb)
        if self._error_box_open:             # aynı anda tek kutu: üst üste yığılmasın
            return
        self._error_box_open = True
        try:
            show_error_box(T("app_title"),
                           T("err_callback", where=describe_error(exc_type, tb)),
                           parent=self.root)
        finally:
            self._error_box_open = False

    def _poll(self):
        try:
            while True:
                self._handle(self.q.get_nowait())
        except queue.Empty:
            pass
        finally:                             # bir mesajda hata olsa da dinleme sürsün
            self.root.after(100, self._poll)

    def _finish(self):
        self.search_btn.config(state="normal")
        self.stop_btn.config(state="disabled")

    def _handle(self, msg):
        kind = msg[0]
        if kind == "status":                 # ("status", anahtar, {değerler})
            self._set_status((msg[1], msg[2]))
        elif kind == "progress":
            done, total = msg[1], msg[2]
            self.progress.config(maximum=max(total, 1), value=done)
            self._set_status(("st_progress", {"done": done, "total": total}))
        elif kind == "done":
            self._finish()
            self.results = msg[1]
            info = msg[2]
            self._render()
            parts = [("st_done", {"found": len(self.results), "listed": info["listed"],
                                  "pinged": info["pinged"]})]
            if info["capped"]:
                parts.append(("st_capped", {"cap": MAX_PING_TARGETS}))
            if info["hit_limit"]:
                parts.append(("st_hit_limit", {}))
            self._set_status(*parts)
        elif kind == "cancelled":
            self._finish()
            self._set_status(("st_cancelled", {}))
        elif kind == "error":                # ("error", anahtar, {değerler})
            self._finish()
            self._set_status(("st_error", {}))
            messagebox.showerror(T("dlg_error_title"), T(msg[1], **msg[2]))

    # ---- ayarlar ----------------------------------------------------------
    def _load_settings(self):
        """Ayar dosyasını okuyup uygular. Hata olursa varsayılanlarla devam."""
        try:
            data = load_settings(self.settings_file)
            if data is not None:
                self._apply_settings(data)
                self._last_settings = data
                return
        except Exception:                    # açılış asla çökmesin
            pass
        self._set_status(("st_settings_bad", {}))

    def _apply_settings(self, data: dict):
        """Doğrulanmış ayar sözlüğünü Tk değişkenlerine uygular."""
        if "lang" in data:
            self._set_language(data["lang"])
        if "theme" in data:                  # boyutu etkiler: pencere boyutundan önce
            self.theme_var.set(data["theme"])
            self._apply_theme()
        for k, v in data.get("toggles", {}).items():
            self.toggle_vars[k].set(v)
        for vkey, v in data.get("values", {}).items():
            self.value_vars[vkey][0].set(str(v))
        if "auto_clear" in data:
            self.auto_clear_var.set(data["auto_clear"])
        if "clear_history" in data:
            self.clear_history_var.set(data["clear_history"])
        self.sort_col = data.get("sort_col", self.sort_col)
        self.sort_desc = data.get("sort_desc", self.sort_desc)
        self._apply_geometry(data.get("geometry"), data.get("zoomed", False))
        self._render()

    def _gather_settings(self) -> dict:
        """Kaydedilecek ayarları alan alan toplar. API anahtarı burada YOK."""
        last_values = self._last_settings.get("values", {})
        values = {}
        for vkey, (sv, spec, _label) in self.value_vars.items():
            if spec[2] == "text":
                values[vkey] = clean_text(sv.get(), 40)
                continue
            try:
                n = int(sv.get().strip())
            except ValueError:
                n = None
            if n is not None and spec[2] <= n <= spec[3]:
                values[vkey] = n
            elif vkey in last_values:        # geçersizse son geçerli değer kalsın
                values[vkey] = last_values[vkey]
        data = {
            "surum": SETTINGS_VERSION,
            "toggles": {k: bool(v.get()) for k, v in self.toggle_vars.items()},
            "values": values,
            "auto_clear": bool(self.auto_clear_var.get()),
            "clear_history": bool(self.clear_history_var.get()),
            "sort_col": self.sort_col,
            "sort_desc": bool(self.sort_desc),
            "lang": get_language(),
            "theme": self.theme_var.get(),
        }
        self._track_window()
        if self._normal_geometry:
            data["geometry"] = self._normal_geometry
        data["zoomed"] = self._zoomed
        return data

    def _save_settings(self):
        """Ayarları diske yazar; hata olursa sessizce geçer."""
        try:
            self._last_settings = self._gather_settings()
            save_settings(self.settings_file, self._last_settings)
        except Exception:
            pass

    def reset_defaults(self):
        if not messagebox.askyesno(T("reset"), T("dlg_reset_text")):
            return
        defaults = default_settings()
        self._apply_settings(defaults)
        self._last_settings = defaults
        self._set_zoomed(False)
        self._zoomed = False
        self.root.geometry("")               # içeriğin istediği boyuta dön
        self._normal_geometry = None
        self._set_status(("st_settings_reset", {}))

    # ---- pencere boyutu ---------------------------------------------------
    def _screen_bounds(self):
        """Tüm monitörleri kapsayan alan: (x, y, genişlik, yükseklik)."""
        if os.name == "nt":
            try:
                import ctypes
                metric = ctypes.windll.user32.GetSystemMetrics
                w, h = metric(78), metric(79)    # SM_CXVIRTUALSCREEN / CY
                if w > 0 and h > 0:
                    return metric(76), metric(77), w, h   # SM_X/YVIRTUALSCREEN
            except Exception:
                pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def _apply_geometry(self, geom, zoomed: bool):
        g = parse_geometry(geom)
        if g is not None:
            w, h, x, y = g
            bx, by, bw, bh = self._screen_bounds()
            min_w, min_h = self.root.minsize()
            w, h = max(min(w, bw), min_w), max(min(h, bh), min_h)
            text = f"{w}x{h}"
            # Konum ekran dışına düşüyorsa (monitör değişmiş olabilir) yalnızca
            # boyut. 20 px pay: Windows kenara yaslı pencereyi -7 gibi verir.
            if (x is not None and bx - 20 <= x <= bx + bw - 100
                    and by - 20 <= y <= by + bh - 50):
                text += f"+{x}+{y}"
            self.root.geometry(text)
            self._normal_geometry = text
        if zoomed:
            if self.root.state() == "withdrawn":   # açılışta: gösterildikten sonra
                self._zoom_on_show = True
            else:
                self._set_zoomed(True)
        self._zoomed = zoomed

    def _is_zoomed(self) -> bool:
        try:
            if self.root.state() == "zoomed":    # Windows / macOS
                return True
        except tk.TclError:
            pass
        try:
            return bool(int(self.root.attributes("-zoomed")))   # Linux (X11)
        except (tk.TclError, ValueError):
            return False

    def _set_zoomed(self, on: bool):
        try:
            self.root.state("zoomed" if on else "normal")
            if on:
                return
        except tk.TclError:
            pass
        try:
            self.root.attributes("-zoomed", on)                 # Linux (X11)
        except tk.TclError:
            pass

    def _track_window(self):
        """Tam ekran durumunu ve tam ekran değilkenki boyut/konumu günceller."""
        state = self.root.state()
        if state == "iconic":                # simge durumunda konum -32000 olur
            return
        self._zoomed = self._is_zoomed()
        if state == "normal" and not self._zoomed:
            self._normal_geometry = self.root.geometry()

    def _on_configure(self, event):
        if event.widget is self.root:
            self._track_window()

    # ---- tablo ------------------------------------------------------------
    def _sort_key(self, col):
        if col == "ping":
            return lambda s: (s["ping"] is None, s["ping"] or 0)
        if col == "players":
            return real_players
        if col == "addr":
            return lambda s: (tuple(int(p) for p in s["ip"].split(".")), s["game_port"])
        return lambda s: s[col].casefold()

    def _sort_by(self, col):
        if col == self.sort_col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col, self.sort_desc = col, col == "players"
        self._render()

    def _render(self):
        self.tree.delete(*self.tree.get_children())
        self.by_iid.clear()
        rows = sorted(self.results, key=self._sort_key(self.sort_col), reverse=self.sort_desc)
        for i, s in enumerate(rows):
            ping = f"{s['ping']} ms" if s["ping"] is not None else "—"
            players = f"{real_players(s)}/{s['max_players']}"
            if s["bots"]:
                players += " " + T("bots_one" if s["bots"] == 1 else "bots", n=s["bots"])
            iid = str(i)
            self.tree.insert("", "end", iid=iid, values=(
                ping, players, s["map"], s["name"], f"{s['ip']}:{s['game_port']}"))
            self.by_iid[iid] = s

    def _selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo(T("dlg_no_sel_title"), T("dlg_no_sel_text"))
            return None
        return self.by_iid.get(sel[0])

    def copy_connect(self):
        s = self._selected()
        if not s:
            return
        cmd = f"connect {s['ip']}:{s['game_port']}"
        self.root.clipboard_clear()
        self.root.clipboard_append(cmd)
        self.root.update()
        self._set_status(("st_copied", {"cmd": cmd}))

    def open_in_steam(self):
        s = self._selected()
        if not s:
            return
        # ip ve port daha önce doğrulandı; sadece rakam ve nokta içerir
        webbrowser.open(f"steam://connect/{s['ip']}:{s['game_port']}")

    def _on_close(self):
        self._save_settings()                # hata olsa da kapanış sürer
        self.stop.set()
        if self.auto_clear_var.get():        # kapanırken panoda anahtar kaldıysa sil
            key = self.key_var.get().strip()
            try:
                clip = self.root.clipboard_get()
            except tk.TclError:
                clip = ""
            if KEY_RE.fullmatch(key) and isinstance(clip, str) and key.lower() in clip.lower():
                clear_system_clipboard(self.root)
        self.key_var.set("")
        self.root.destroy()


# --------------------------------------------------------------------------
# Hata kutusu (konsolsuz .pyw ile çalışırken de hata görünsün)
# --------------------------------------------------------------------------
def error_location(tb) -> str:
    """Hatanın yeri: 'dosya.py:satır (fonksiyon)'. Hata METNİ değil: içinde
    kutulara girilen değerler (anahtar dahil) olabilir."""
    frames = traceback.extract_tb(tb) if tb is not None else []
    if not frames:
        return ""
    f = frames[-1]
    return f"{os.path.basename(f.filename)}:{f.lineno} ({f.name})"


def describe_error(exc_type, tb) -> str:
    where = error_location(tb)
    return f"{exc_type.__name__}, {where}" if where else exc_type.__name__


def show_error_box(title: str, text: str, parent=None) -> None:
    """Hata kutusu: Tk -> Windows MessageBoxW -> Linux zenity/kdialog.
    Konsol varsa oraya da yazar. Kendisi asla istisna fırlatmaz.
    (Başlatıcıda bunun kısa bir kopyası var: l4d2_bul.py bulunamazsa diye.)"""
    if sys.stderr is not None:             # pythonw'da stderr yoktur (None)
        try:
            print(f"{title}: {text}", file=sys.stderr)
        except Exception:
            pass
    if tk is not None:
        try:
            if parent is not None:
                messagebox.showerror(title, text, parent=parent)
                return
            r = tk.Tk()
            r.withdraw()
            try:
                messagebox.showerror(title, text, parent=r)
            finally:
                r.destroy()
            return
        except Exception:                  # ekran yok vb.: sıradaki yolu dene
            pass
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, title, 0x10)   # MB_ICONERROR
        except Exception:
            pass
        return
    # Linux masaüstü: tam yolla, kabuk olmadan; metin argüman olarak gider
    for cmd in (["/usr/bin/zenity", "--error", "--no-markup", "--title", title, "--text", text],
                ["/usr/bin/kdialog", "--title", title, "--error", text]):
        if os.path.isfile(cmd[0]):
            try:
                subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
                return
            except (OSError, subprocess.SubprocessError):
                pass


def main():
    set_language(system_language())        # açılış hataları da doğru dilde çıksın
    if tk is None:
        show_error_box(T("app_title"), T("tkinter_help"))
        return
    try:                                   # Windows'ta bulanık yazıyı önle
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = None
    try:
        root = tk.Tk()
        App(root)
        root.mainloop()
    except Exception as e:                 # açılışta hata: konsol yoksa da görünsün
        if sys.stderr is not None:
            traceback.print_exc()
        if root is not None:
            try:
                root.destroy()
            except Exception:
                pass
        show_error_box(T("app_title"),
                       T("err_startup", where=describe_error(type(e), e.__traceback__)))


if __name__ == "__main__":
    main()
