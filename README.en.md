[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Calendar

The macOS Calendar: day, week, month and year views, Brazilian holidays, alerts and .ics files.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Calendário**).

![Calendar](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/calendario-semana.webp)

## What it does

- Day (⌘1), Week (⌘2), Month (⌘3) and Year (⌘4), Today (⌘T), a mini-month and colored calendars in the sidebar
- Create by double-clicking or dragging on the grid; drag to move and pull the edge to change the duration
- Title, location, all-day, repeat, alert, calendar and notes; repeating events ask "this event" or "all events"
- Brazilian holidays computed on your computer, including Carnival, Easter and Corpus Christi
- Alerts with the app closed (Snooze 5 min) and upcoming events in the Notification Center widget
- One .ics file per calendar; imports and exports .ics, including Google Calendar files. Search with ⌘F

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⌘1 / ⌘2 / ⌘3 / ⌘4 | Day / Week / Month / Year |
| ⌘T | today |
| ⌘← / ⌘→ | previous / next period |
| ⇧⌘T | go to date |
| ⌘N | new event |
| ⌥⌘N | new calendar |
| ⇧⌘I | import .ics |
| ⌘F | search |
| ⌫ | delete the event |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

