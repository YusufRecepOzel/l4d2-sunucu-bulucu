#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
L4D2 Sunucu Bulucu — başlatıcı
==============================
Windows'ta bu dosyaya çift tıkla: program siyah konsol penceresi olmadan
açılır. Linux'ta: python3 "L4D2 Sunucu Bulucu.pyw"

Bu dosya yalnızca l4d2_bul.py'yi çalıştırır, bu yüzden onunla AYNI
klasörde durmalı. Masaüstünden açmak istersen bu dosyayı kopyalama,
kısayolunu oluştur.
"""

import os
import sys

TITLE = "L4D2 Sunucu Bulucu"
MAIN_FILE = "l4d2_bul.py"
# Gerçek klasör (Linux'ta bağlantı/kısayol üzerinden açılsa bile)
HERE = os.path.dirname(os.path.realpath(__file__))

if os.name == "nt":
    SHORTCUT_HINT = (
        "Masaüstünden açmak istersen dosyayı kopyalama, kısayol oluştur: "
        "programın klasöründe bu dosyaya sağ tıkla → (Windows 11'de önce "
        "'Daha fazla seçenek göster') → 'Gönder' → 'Masaüstü (kısayol oluştur)'.")
else:
    SHORTCUT_HINT = (
        "Başka bir yerden açmak istersen dosyayı kopyalama, bağlantı oluştur, "
        "ör.: ln -s \"/programın/klasörü/L4D2 Sunucu Bulucu.pyw\" ~/Masaüstü/")


def show_error(text):
    """Konsol olmasa da görünen hata kutusu: Tk -> Windows -> zenity/kdialog.
    (l4d2_bul.show_error_box'ın kısa kopyası: o dosya bulunamayabilir.)"""
    if sys.stderr is not None:             # pythonw'da stderr yoktur (None)
        try:
            sys.stderr.write("%s: %s\n" % (TITLE, text))
        except Exception:
            pass
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        try:
            messagebox.showerror(TITLE, text, parent=root)
        finally:
            root.destroy()
        return
    except Exception:                      # Tkinter yok ya da ekran yok
        pass
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10)   # MB_ICONERROR
        except Exception:
            pass
        return
    import subprocess                      # Linux: tam yolla, kabuk olmadan
    for cmd in (["/usr/bin/zenity", "--error", "--no-markup", "--title", TITLE, "--text", text],
                ["/usr/bin/kdialog", "--title", TITLE, "--error", text]):
        if os.path.isfile(cmd[0]):
            try:
                subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
                return
            except (OSError, subprocess.SubprocessError):
                pass


def main():
    if sys.version_info < (3, 8):
        show_error("Bu program Python 3.8 veya üstünü gerektirir (yüklü olan: %d.%d).\n\n"
                   "python.org'dan güncel Python'u kur." % sys.version_info[:2])
        return 1
    if not os.path.isfile(os.path.join(HERE, MAIN_FILE)):
        show_error("Program başlatılamadı: %s bu dosyanın yanında bulunamadı.\n\n"
                   "Bu başlatıcı ile %s aynı klasörde durmalı. Başlatıcıyı tek "
                   "başına başka bir yere (ör. masaüstüne) kopyaladıysan bu kopyayı "
                   "silebilirsin.\n\n%s\n\nAranan klasör:\n%s"
                   % (MAIN_FILE, MAIN_FILE, SHORTCUT_HINT, HERE))
        return 1
    if sys.path[:1] != [HERE]:
        sys.path.insert(0, HERE)
    try:
        import l4d2_bul
    except Exception as e:
        show_error("%s açılamadı (%s).\n\nDosya bozulmuş ya da eksik indirilmiş "
                   "olabilir. Programı yeniden indir." % (MAIN_FILE, type(e).__name__))
        return 1
    l4d2_bul.main()                        # kendi hatalarını kendisi gösterir
    return 0


if __name__ == "__main__":
    sys.exit(main())
