#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
L4D2 Sunucu Bulucu — başlatıcı  (L4D2 Server Finder — launcher)
================================================================
Windows'ta bu dosyaya çift tıkla: program siyah konsol penceresi olmadan
açılır. Linux'ta: python3 "L4D2 Sunucu Bulucu.pyw"

Bu dosya yalnızca l4d2_bul.py'yi çalıştırır, bu yüzden onunla AYNI
klasörde durmalı. Masaüstünden açmak istersen bu dosyayı kopyalama,
kısayolunu oluştur.
"""

import os
import sys

MAIN_FILE = "l4d2_bul.py"
# Gerçek klasör (Linux'ta bağlantı/kısayol üzerinden açılsa bile)
HERE = os.path.dirname(os.path.realpath(__file__))


def is_turkish():
    """l4d2_bul.system_language'ın kısa kopyası (o dosya bulunamayabilir)."""
    if os.name == "nt":
        try:
            import ctypes
            k32 = ctypes.windll.kernel32
            return (k32.GetUserDefaultUILanguage() & 0x3FF == 0x1F       # Türkçe arayüz
                    or k32.GetUserGeoID(16) == 235)                      # konum: Türkiye
        except Exception:
            pass
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if value:
            return value.lower().startswith("tr")
    return False


MESSAGES = {
    "tr": {
        "title": "L4D2 Sunucu Bulucu",
        "old_python": ("Bu program Python 3.8 veya üstünü gerektirir (yüklü olan: %d.%d).\n\n"
                       "python.org'dan güncel Python'u kur."),
        "missing": ("Program başlatılamadı: %(file)s bu dosyanın yanında bulunamadı.\n\n"
                    "Bu başlatıcı ile %(file)s aynı klasörde durmalı. Başlatıcıyı tek "
                    "başına başka bir yere (ör. masaüstüne) kopyaladıysan bu kopyayı "
                    "silebilirsin.\n\n%(hint)s\n\nAranan klasör:\n%(dir)s"),
        "hint_nt": ("Masaüstünden açmak istersen dosyayı kopyalama, kısayol oluştur: "
                    "programın klasöründe bu dosyaya sağ tıkla → (Windows 11'de önce "
                    "'Daha fazla seçenek göster') → 'Gönder' → 'Masaüstü (kısayol oluştur)'."),
        "hint_other": ("Başka bir yerden açmak istersen dosyayı kopyalama, bağlantı oluştur, "
                       "ör.: ln -s \"/programın/klasörü/L4D2 Sunucu Bulucu.pyw\" ~/Masaüstü/"),
        "broken": ("%(file)s açılamadı (%(kind)s).\n\nDosya bozulmuş ya da eksik indirilmiş "
                   "olabilir. Programı yeniden indir."),
    },
    "en": {
        "title": "L4D2 Server Finder",
        "old_python": ("This program needs Python 3.8 or newer (installed: %d.%d).\n\n"
                       "Install a current Python from python.org."),
        "missing": ("The program could not start: %(file)s was not found next to this file.\n\n"
                    "This launcher and %(file)s must be in the same folder. If you copied "
                    "the launcher somewhere on its own (e.g. to the desktop), you can delete "
                    "that copy.\n\n%(hint)s\n\nFolder searched:\n%(dir)s"),
        "hint_nt": ("To start it from the desktop, do not copy the file; create a shortcut: "
                    "in the program's folder right-click this file → (on Windows 11, first "
                    "'Show more options') → 'Send to' → 'Desktop (create shortcut)'."),
        "hint_other": ("To start it from elsewhere, do not copy the file; create a link, "
                       "e.g.: ln -s \"/path/to/program/L4D2 Sunucu Bulucu.pyw\" ~/Desktop/"),
        "broken": ("%(file)s could not be loaded (%(kind)s).\n\nThe file may be damaged or "
                   "incompletely downloaded. Download the program again."),
    },
}
MSG = MESSAGES["tr" if is_turkish() else "en"]


def show_error(text):
    """Konsol olmasa da görünen hata kutusu: Tk -> Windows -> zenity/kdialog.
    (l4d2_bul.show_error_box'ın kısa kopyası: o dosya bulunamayabilir.)"""
    title = MSG["title"]
    if sys.stderr is not None:             # pythonw'da stderr yoktur (None)
        try:
            sys.stderr.write("%s: %s\n" % (title, text))
        except Exception:
            pass
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        try:
            messagebox.showerror(title, text, parent=root)
        finally:
            root.destroy()
        return
    except Exception:                      # Tkinter yok ya da ekran yok
        pass
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, title, 0x10)   # MB_ICONERROR
        except Exception:
            pass
        return
    import subprocess                      # Linux: tam yolla, kabuk olmadan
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
    if sys.version_info < (3, 8):
        show_error(MSG["old_python"] % tuple(sys.version_info[:2]))
        return 1
    if not os.path.isfile(os.path.join(HERE, MAIN_FILE)):
        hint = MSG["hint_nt"] if os.name == "nt" else MSG["hint_other"]
        show_error(MSG["missing"] % {"file": MAIN_FILE, "hint": hint, "dir": HERE})
        return 1
    if sys.path[:1] != [HERE]:
        sys.path.insert(0, HERE)
    try:
        import l4d2_bul
    except Exception as e:
        show_error(MSG["broken"] % {"file": MAIN_FILE, "kind": type(e).__name__})
        return 1
    l4d2_bul.main()                        # kendi hatalarını kendisi gösterir
    return 0


if __name__ == "__main__":
    sys.exit(main())
