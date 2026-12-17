# Changelog

All notable changes to **SCCharacters (BioMetrics)** are documented in this file.
It mirrors the published GitHub releases; the app also shows them in the
**Créditos → Historial de Cambios** tab.

Newest first.

## v2.4.0 - 2026-12-17

BioMetrics Enhancements - binary inspection, multi-environment tooling and collections

**New features**
- **CHF Inspector:** Binary `.chf` validation with SHA-256 fingerprinting, duplicate detection and header inspection.
- **Multi-environment sync:** Synchronize character presets between LIVE, PTU, EPTU and EVO; identical files are skipped instead of rewritten.
- **Fleet Collections:** Persistent favorites, archetype tags and notes indexed by SHA-256, with combined filtering.
- **Live radar watcher:** Real-time tracking of in-game character saves with 450 ms debounce and automatic backup.
- **Two-tier thumbnail cache:** 64 MB RAM cache plus a disk cache in LocalAppData for faster card loading.
- **Web protocol:** `biometrics://` URI handler for one-click preset installation, with filename sanitization against path traversal.
- **Enhancements panel:** New BioMetrics panel in the UI.

**Fixes & quality**
- **Credits tab:** Homogenized with the app design - single slate/indigo palette, consistent typography and the app background.
- **Theme:** `ThemeColors` is now the single source of truth; the dark theme no longer applies the light palette to widgets.
- **Config:** Atomic saves (no corruption on crash), explicit UTF-8, defaults merge for older configs, null game path fallback and a real write probe on Windows.
- **Qt WebEngine:** `AA_ShareOpenGLContexts` is set before `QApplication`; the credits intro animation no longer leaves opacity effects that broke scrolling repaints.
- **Changelog:** Remote images are downloaded off the UI thread and cached per URL.
- **Packaging:** QtWebEngine is bundled again, fixing the packaged executable crashing on launch.
- **Code quality:** Removed all bare `except:` clauses and made the test suite hermetic (52 tests).

**Full changelog:** https://github.com/Spieler1ONE1/SCCharacters/compare/v2.3.0...v2.4.0

## v2.3.0 - 2026-03-03

Server-side ordering, pagination, and load-more fix
- **API integration:** Use `orderBy` (latest/oldest/like/download) and `hasNextPage`; `get_character_list` returns `(rows, has_next_page)`.
- **Scraper/workers:** Pagination-only fetch; `ScraperWorker` supports `order_by` and multi-page initial load.
- **Online tab:** Sort order matches the website by trusting API order for server-side sorts and refetching when the user changes to Date/Most Downloaded/Most Liked; Name A-Z remains client-side.
- **Load more:** Button stays visible when the API reports more pages; `last_fetched_api_page` tracks which page to request next so we don't re-request already-fetched pages.
- **Roulette:** Fetches 5 random characters from the API and refetches
- **Docs:** Added `docs/API-INTEGRATION.md` for API usage.

thanks to: @RomainFleury

## v2.2.0 - 2026-02-03

- **Premium UI:** New Footer Bar with integrated Launch Button and systems status.
- **Translations:** 'Launch Game' button now fully translated in all 10 supported languages (including PT, IT, RU, CN, JA, AR).
- **Fixes:** Solved startup crash related to logging panel.
- **UX:** Improved visual feedback and version display.

## v2.0.0 - 2026-02-01

Version 2.0.0 is finally here! This update marks a significant milestone in the application's maturity, focusing on global accessibility and a premium user experience.

### 🌟 Highlights

*   **🌍 Full Internationalization**: We now support 9 languages: Spanish, English, French, German, Portuguese, Italian, Russian, Chinese, Japanese, and Arabic. Everyone is welcome in the 'Verse!
*   **✨ Refined UI**: New smooth transition animations when switching themes (Light/Dark/Industrial), improved character cards, and a cleaner, modern design.
*   **🛡️ Stability**: The core has been rewritten to prevent unexpected crashes and improve error handling during character installation.

### 🛠️ Changes & Improvements

*   **Translations**: Full translation of all menus, dialogs, and notifications, including "Backups", "Restore", and "Collections" texts.
*   **Backups**: The backup system is now clearer and more robust.
*   **Cleanup**: Removed redundant features (old Statistics and Maintenance tools) to streamline the program.
*   **Splash Screen**: New, elegant, and decoupled splash screen for faster loading times.

---

**Download the new version now and take your Star Citizen character customization to the next level.**

*If you find any issues, please report them in the Issues section.*

## v1.0.2 - 2026-01-28

### 🆕 New Features
*   **Integrated Changelog:** The changelog is now seamlessly integrated into the application within the "Credits" (System Info) tab.
*   **Auto-Translation:** Patch notes are now automatically translated into your application's selected language (Spanish, French, German, Portuguese, Italian).
*   **Rich Media Support:** Patch notes now support embedded images and full styling for a better reading experience.

### 🛠️ Improvements
*   **UI Cleanup:** Consolidated "Credits" and "Changelog" into a single, cleaner interface.
*   **Performance:** Improved loading times for external data fetching.
*   **Stability:** Fixed crashes related to theme switching updates.

### 🐛 Bug Fixes
*   Fixed rendering issues with GitHub-flavored markdown (tables, code blocks).
*   Fixed startup crashes caused by UI restructuring in v1.0.1.

---
"Information is power."

## v1.0.1 - 2026-01-27

<p align="center">
  <img src="https://raw.githubusercontent.com/Spieler1ONE1/SCCharacters/main/src/assets/icons/app_icon.png" width="128" alt="SCCharacters Logo">
  <br>
  <i>"Efficiency in the Verse"</i>
</p>

---

## 💎 Patch Highlights

This update focuses on core stability and a more refined user experience. We've optimized the internal architecture and removed experimental tools to ensure a smoother flight.

### 🛠️ Core Fixes
- **[CRITICAL]** Fixed a fatal crash occurring when opening the **Configuration** dialog.
- **[LOGS]** Restored the **Log Viewer** functionality. You can now access session logs via `Help -> Show Logs`.
- **[UI]** Fixed visibility logic for Cloud Service paths in the settings menu.

### 🧹 Interface Refinement
> **"Less is More"**
- Removed **Maintenance Tools** and **Statistics** sections to provide a cleaner, task-focused interface.
- Implemented modern, high-contrast progress bars for a more "Star Citizen" tactical feel.
- Improved overall typography and layout in dialog windows for better readability.

### 🔄 Update Infrastructure
- **Auto-Update Engine:** The application is now fully compatible with the new remote manifest system.
- Version tracking is now synchronized via `version.json` for seamless future updates.

---

## 📦 Technical Changes
| Module | Change | Impact |
| :--- | :--- | :--- |
| `SettingsDialog` | Import optimization | Fixed crashes & improved load speed |
| `MainWindow` | Tab cleanup | Lower memory footprint & cleaner UI |
| `Version.py` | Official Release v1.0.1 | Base for auto-update system |
| `PyInstaller` | Clean build | More stable standalone executable |

---

## ⚡ How to Install
1. Download `SCCharacters.exe` from the assets below.
2. Run it and enjoy a more stable experience.
3. The program will now automatically notify you of future versions!

---
<p align="center">
  <i>Thank you for supporting <b>SCCharacters</b>. See you in the Verse!</i><br>
  🚀 <b>SpielerWAN</b>
</p>

**Full Changelog**: https://github.com/Spieler1ONE1/SCCharacters/compare/v1.0.1...v1.0.1

## v1.0.0 - 2026-01-27

We are thrilled to announce the official release of **SCCharacters (BioMetrics)**, the ultimate tool for managing your Star Citizen character identities. Designed with a deep sci-fi aesthetic, this application brings order to your `.chf` files with style and precision.

## ✨ Key Features
*   **🧬 Seamless Management**: Import, export, and manage your character library with a drag-and-drop interface.
*   **🌍 Global Connectivity**: Download new looks directly from the community repository.
*   **🛡️ Backup & Restore**: Create instant `.zip` backups of your entire collection. Never lose a face again.
*   **🔊 Immersive Experience**: A "Diegetic" UI with custom sound effects and animations.
*   **🌐 Multi-Language**: Fully localized in 10 languages (English, Español, Français, Deutsch, and more).
*   **🚀 Smart Deploy**: One-click deployment to LIVE, PTU, and EPTU environments.

## 📥 Installation
1.  Download **`SCCharacters.exe`** from the Assets section below.
2.  Run the executable (portable, no install needed).
3.  *Note: You may need to bypass Windows SmartScreen initially as this is a new release.*

---
*Developed by [Spieler1ONE1](https://github.com/Spieler1ONE1) | Unofficial Star Citizen Tool*

