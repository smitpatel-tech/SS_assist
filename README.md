# 📸 Screenshot Organizer

A modern Windows desktop application built with **Python + CustomTkinter** that automatically detects new screenshots, renames them sequentially, and moves them into a dedicated project folder.

---

## ✨ Features

| Feature | Detail |
|---|---|
| 🔍 **Auto-detection** | Watches the Windows Screenshots folder using Watchdog |
| 🔢 **Sequential naming** | Renames files `Step_001.png`, `Step_002.png`, … per session |
| 📁 **Per-session folders** | Each session creates its own sub-folder |
| 🎨 **Dark / Light theme** | Switchable via Settings |
| ⚙️ **Persistent config** | Settings saved to `settings.json` |
| 📝 **Rotating logs** | Saved to `logs/app.log` (5 MB × 3 backups) |
| 🔒 **Privacy-first** | No screenshot content is ever read or transmitted |
| 📄 **Word Image Replacer** | Replace images in Word (`.docx`) line-wise with drag-and-drop picture reordering |
| 📦 **PyInstaller-ready** | Build a standalone `.exe` in one command |

---

## 📁 Project Structure

```
ScreenshotOrganizer/
├── app.py                  # Entry point + controller
├── requirements.txt
├── settings.json           # Auto-created on first run
├── README.md
│
├── core/
│   ├── config.py           # Settings load / save
│   ├── logger.py           # Rotating file logger
│   ├── watcher.py          # Watchdog folder monitor
│   ├── file_handler.py     # Rename + move logic
│   ├── word_replacer.py    # Docx line-wise image replacer engine
│   ├── session_manager.py  # Session lifecycle
│   └── analytics.py        # Analytics interface (GA4-ready)
│
├── gui/
│   ├── home.py             # Main UI frame
│   ├── settings.py         # Settings dialog
│   ├── word_replacer.py    # Word Replacer & picture reordering UI
│   └── about.py            # About dialog
│
├── assets/
│   └── logo.png            # Application icon
│
└── logs/
    └── app.log             # Created automatically on first run
```

---

## 🚀 Installation

### Prerequisites

- Python 3.12 or higher
- Windows 10 / 11

### Steps

```bash
# 1. Clone or download the project
git clone https://github.com/yourusername/screenshot-organizer.git
cd screenshot-organizer

# 2. Create and activate a virtual environment (recommended)
python -m venv .venv
.venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the application
python app.py
```

---

## 🎯 How to Use

1. **Enter a Session Name** — e.g. `DBMS Practical 5`
2. **Select a Destination Folder** — e.g. `Documents\Practicals`
3. **Set a Prefix** (optional) — defaults to `Step_`
4. **Click ▶ Start Session**
5. Take screenshots — they appear in your destination folder as `Step_001.png`, `Step_002.png`, …
6. Click **■ Stop Session** when done

> **Tip:** The watch folder defaults to `%USERPROFILE%\Pictures\Screenshots`.  
> You can change this under **⚙ Settings**.

---

## ⚙️ Settings

| Setting | Default | Description |
|---|---|---|
| Watch Folder | `~/Pictures/Screenshots` | Folder monitored for new screenshots |
| Default Prefix | `Step_` | Filename prefix for renamed files |
| Theme | `dark` | `dark`, `light`, or `system` |
| Analytics | Disabled | Anonymous usage statistics (opt-in) |

Settings are stored in `settings.json` and automatically restored on next launch.

---

## 📦 Build a Standalone Executable

```bash
# Install PyInstaller (already in requirements.txt)
pip install pyinstaller

# Build a single-file Windows executable
pyinstaller \
  --onefile \
  --windowed \
  --icon=assets/logo.ico \
  --name ScreenshotOrganizer \
  --add-data "assets;assets" \
  --add-data "settings.json;." \
  app.py
```

The executable will be at `dist\ScreenshotOrganizer.exe`.

> **Note:** If you don't have a `.ico` file, omit the `--icon` flag or convert
> `assets/logo.png` to `.ico` using an online converter or Pillow:
> ```python
> from PIL import Image
> img = Image.open("assets/logo.png")
> img.save("assets/logo.ico", format="ICO", sizes=[(64, 64)])
> ```

---

## 🔌 Enabling Real Analytics

1. Create a GA4 property + Data Stream in Google Analytics.
2. Generate an API Secret (Admin → Data Streams → Measurement Protocol).
3. Edit `core/analytics.py`:
   ```python
   GA4_MEASUREMENT_ID = "G-YOURID"
   GA4_API_SECRET = "your_api_secret"
   ```
4. Users must opt in via **Settings → Analytics**.

---

## 🗺️ Roadmap

Future features planned for upcoming releases:

- [ ] Automatic Word (`.docx`) report generation
- [ ] PDF export
- [ ] OCR for screenshot text extraction
- [ ] Image compression
- [ ] Cloud sync
- [ ] Auto-updates
- [ ] Drag & Drop support
- [ ] Multiple concurrent sessions
- [ ] Recent sessions list
- [ ] Keyboard shortcuts
- [ ] Multi-language support

---

## 📄 License

Released under the [MIT License](LICENSE).

---

## 🔒 Privacy

Screenshot Organizer does **not** read, store, or transmit the contents of any screenshot.  
If analytics are enabled, only anonymous event names are sent — no filenames, paths, or personal data.
