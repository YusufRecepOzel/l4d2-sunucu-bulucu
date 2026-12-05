# L4D2 Server Finder (L4D2 Sunucu Bulucu)

**Türkçe:** [README.md](README.md)

Fetches Left 4 Dead 2 servers from Steam's official server list, filters them
the way you choose and measures each server's ping **from your own computer**.
Find populated, unmodded Versus servers close to you in seconds, without
fighting the in-game server browser.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshot-dark.png">
  <img alt="Screenshot of the program" src="docs/screenshot.png">
</picture>

- Python standard library only: **nothing to install**, no pip
- Written for Windows 11; also runs on Linux and macOS
- Your API key is **never written to disk** and only goes to Steam over HTTPS
- **English / Turkish** interface, **light / dark** theme (follows the Windows
  theme automatically)
- Your filter choices, language, theme and window size are remembered
  between runs

## Quick start (Windows)

1. **Install Python** (one time, about 2 minutes). See below.
2. **Download the program:** **Releases** on the right → latest release →
   **Source code (zip)**. Extract the ZIP into a folder.
3. **Get a Steam API key** (free). See below.
4. **Double-click** `L4D2 Sunucu Bulucu.pyw`, paste the key, press **Search**.

## Installing Python

The program is written in Python, so your computer needs **Python 3.8 or
newer**. Python is free and installed from its official site. Skip this
section if you already have it.

### Windows

1. Go to <https://www.python.org/downloads/>.
2. Under the big download button there is a **"standalone installer"** link;
   click it and download the file (named like `python-3.xx.x-amd64.exe`).
3. Run the downloaded file and press **Install Now** on the first screen.
   You do not need to change anything else: the GUI toolkit the program needs
   (Tcl/Tk) and the association that opens `.pyw` files on double-click are
   installed by default.
4. When it says "Setup was successful", press **Close**. Done; no restart
   needed.

<details>
<summary>If you prefer the big download button ("Python install manager")</summary>

python.org now also offers a new installation tool (**Python install
manager**, also on the Microsoft Store). If you use it, you have to do this
**once** after installing, otherwise Python itself is not downloaded yet:

1. Open **Terminal** (or PowerShell) from the Start menu.
2. Type `python` and press Enter. The tool downloads and installs the latest
   Python; if it asks anything, answer `Y`.
3. When you see `>>>`, type `exit()`, press Enter and close the window.

After that, double-clicking the `.pyw` file is enough.
</details>

### Linux / macOS

Python is usually preinstalled. On Linux the GUI toolkit may be a separate
package: Debian/Ubuntu `sudo apt install python3-tk`, Fedora
`sudo dnf install python3-tkinter`. On macOS, installing Python from
python.org is the smoothest option.

## Download

Open the latest release under **Releases** on the right and download
**Source code (zip)** (or use the green **Code** button at the top of the
page → **Download ZIP**). Extract it. These two files must stay **in the
same folder**:

| File | Purpose |
|---|---|
| `L4D2 Sunucu Bulucu.pyw` | Launcher. Double-click it; no console window opens. |
| `l4d2_bul.py` | The program itself. |

## Getting a Steam Web API key

**Why is a key needed?** Steam only hands out the server list with a Web API
key; Valve shut down the old keyless list service (master server). The
program uses the key only to fetch that list. If you like, you can revoke
the key on the same page when you are done.

1. Sign in to Steam and open <https://steamcommunity.com/dev/apikey>.
2. You can enter anything as the "Domain Name" (e.g. `localhost`).
3. Copy the 32-character key.

> [!WARNING]
> **Never share your API key.** Scammers use Steam API keys to tamper with
> trade offers. If anyone asks for your key, do not give it. If you think it
> leaked, revoke it on the same page and create a new one.

You can also put the key in the `STEAM_API_KEY` environment variable; the
key box is then filled in automatically.

## Running

**Windows:** double-click `L4D2 Sunucu Bulucu.pyw`.

To start it from the desktop, do **not** copy the file; create a shortcut:
right-click the file → (on Windows 11, first *Show more options*) →
**Send to** → **Desktop (create shortcut)**. If the launcher is copied
somewhere on its own it cannot find `l4d2_bul.py`, and says so in a message box.

**Linux / macOS:**

```sh
python3 "L4D2 Sunucu Bulucu.pyw"
```

**To see error output** (run with a console):

```sh
py l4d2_bul.py        # Windows
python3 l4d2_bul.py   # Linux / macOS
```

## Usage

1. Paste your API key into the box at the top. The box masks it as `•••`.
2. Choose filters: **green button = on**. Fill in the number and text boxes.
3. Press **Search**. The program fetches the list from Steam, then pings the
   candidates.
4. **Double-click** a row, or press **Copy connect command**, then paste the
   command into the in-game console (`~`). Or press **Connect via Steam**.

Click a column header to sort by that column. **Reset to defaults** resets
the filters, the clipboard options, the sorting and the window size (it does
not touch the API key, the language or the theme).

### Language and theme

In the top-right corner:

- The **Türkçe / English** button switches the interface language instantly.
  On first start the program opens in Turkish if Windows is set to Turkish or
  your location is Türkiye, otherwise in English.
- **Theme: System / Light / Dark.** With *System* selected the program follows
  the Windows app mode (Settings → Personalization → Colors) and updates
  itself within a few seconds when that setting changes. On Linux and macOS
  *System* means light; dark can be chosen by hand.

Warning and confirmation boxes are drawn by the operating system, so they may
stay light even in the dark theme.

## Filters

| Filter | Default | What it does |
|---|---|---|
| Server capacity exactly | On, 8 | Only servers with this capacity (e.g. 8 for 4v4 Versus) |
| Min. real players (no bots) | On, 1 | Bots are not counted; empty servers are dropped |
| Max ping (ms) | On, 150 | Hides servers above this ping |
| Server name contains | Off | Server name contains this text (case-insensitive) |
| Versus mode only | Off | Tags or name contain "versus" |
| Hide full servers | On | Hides servers whose real player count reached capacity |
| Hide official Valve servers | On | Valve's own servers (an estimate, see below) |
| Original maps only (no mods) | On | The game's own maps such as `c1m1_hotel` |
| Hide password-protected servers | On | Servers that require a password |
| Hide unresponsive servers | On | Servers that do not answer the ping |
| VAC-secured servers only | Off | Only VAC-secured servers |

## Security and privacy

- **The API key is never written to disk,** never logged and never shown in
  error messages. You paste it on every start (or it comes from the
  environment variable). It stays in memory while the program is running and
  is gone when the program exits.
- The key is sent **only** to `api.steampowered.com` over **HTTPS**.
  Certificates are verified and redirects are refused, so the key cannot leak
  to another address.
- The program talks to two places only: the Steam Web API (HTTPS) and the game
  servers in the list (UDP, for pinging). Pings go to public IPv4 addresses
  only; nothing is sent to your local network.
- Text coming from servers (names, maps) is treated as untrusted: control
  characters are removed and lengths are capped.
- **Clipboard:** with "Auto-clear clipboard" on, the clipboard is cleared
  shortly after you paste the key, but only if the clipboard still holds the
  key; anything else you copied is left alone.
- **Clipboard history (Win+V):** with "Also clear clipboard history" on,
  **every unpinned item** in the Windows clipboard history is deleted, not
  just the key. Pinned items stay. This option is off by default.
- **Settings file:** your filter choices, table sorting, language, theme and
  window size are saved to `%APPDATA%\L4D2-Sunucu-Bulucu\ayarlar.json`
  (Linux / macOS: `~/.config/l4d2-sunucu-bulucu/ayarlar.json`). The API key is
  **never** written to this file. If the file is damaged the program starts
  with defaults.

## Known limitations

- **Ping is approximate.** The program queries 64 servers at once, so the
  measured value can differ from the in-game ping by a few ms.
- **Official Valve server detection is an estimate.** It checks known Valve
  IP ranges and the official server name pattern
  ("Valve Left4Dead 2 … Server (srcds…)"). If Valve changes both, some
  official servers may slip through.
- Steam returns at most 20,000 servers per request; filters are applied
  afterwards. Only the 1,500 most populated candidates are pinged. The status
  bar tells you when either limit is hit.

## Troubleshooting

| Message / symptom | Fix |
|---|---|
| "l4d2_bul.py was not found next to this file" | Both files must be in the same folder. Create a shortcut instead of copying ([Running](#running)). |
| "Tkinter … was not found" | Run the Python installer again → **Modify** → keep "tcl/tk and IDLE" checked; on Linux install `python3-tk`. |
| "Steam rejected the key (HTTP 401/403)" | Make sure you pasted the whole key; create a new one if needed. |
| "Too many requests" | Wait a little and search again. |
| "Settings could not be read; using defaults." | The settings file is damaged; a new one is written on the next exit. |
| No results | Loosen the filters: raise "Max ping" or turn off "Server capacity exactly". |
| Double-clicking opens the file in Notepad, or Windows asks how to open it | Python is not installed, or `.pyw` files are not linked to it. Follow [Installing Python](#installing-python). If Python is installed: right-click the file → **Open with** → **Choose another app** → **Python** (or *pythonw*) → **Always**. |
| Nothing happens on double-click | In the program's folder, type `cmd` in the address bar and press Enter, then run `py l4d2_bul.py` and read the error. If `py` is not recognized, Python is not installed. |

## License

[MIT](LICENSE) © 2026 Syphanx

This project is not affiliated with or endorsed by Valve Corporation.
Left 4 Dead 2 and Steam are trademarks of Valve Corporation.
