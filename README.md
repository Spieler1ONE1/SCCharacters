<div align="center">
  <img src="assets/logo.png" alt="Star Citizen Character Manager Logo" width="200">
  <h1>🧬 BioMetrics - Star Citizen Character Manager</h1>
  <h3><i>The Ultimate Character Customization & DNA Preset Tool for Star Citizen</i></h3>
  <br>
  
  ![Version](https://img.shields.io/badge/version-2.4.0-blue.svg) ![Platform](https://img.shields.io/badge/platform-Windows-blue) ![Star Citizen](https://img.shields.io/badge/Star%20Citizen-Ready-orange) [![Discord](https://img.shields.io/badge/Discord-Join%20Us-5865F2?logo=discord&logoColor=white)](https://discord.gg/TGjCmzHR)
</div>

**SCCharacters (BioMetrics)** is a powerful, immersive desktop application designed to streamline the management, installation, and customization of your **Star Citizen character appearances** (`.chf` files). Whether you're looking to **import character presets**, backup your **Star Citizen DNA**, or share your avatar with the community, this tool serves as your personal extensive biometric database. It simplifies the process of changing your in-game appearance without manually editing files.

---

## 🖼️ Interface Gallery

<div align="center">
  <img src="assets/screenshots/dashboard.png" alt="Star Citizen Character Manager Dashboard UI" width="800">
  <br><br>
  <img src="assets/screenshots/splash_screen.png" alt="BioMetrics Tool Splash Screen" width="400">
</div>

---

## 🚀 Features at a Glance

| 🦾 **Core Systems** | 🌐 **Connectivity** | 🎨 **Experience** |
| :--- | :--- | :--- |
| **Seamless Installs**<br>One-click import from web or local files. | **Online Repo**<br>Access hundreds of community characters. | **Sci-Fi UI**<br>Immersive "diegetic" design aesthetics. |
| **Backup & Restore**<br>Never lose your favorite faces again. | **Multi-Language**<br>Localized in 10 major languages. | **Audio Feedback**<br>Premium sound effects integration. |
| **BioMetrics Editor**<br>Edit metadata and organize your fleet. | **Multi-Environment**<br>Deploy to LIVE, PTU, and EPTU. | **Smart Detect**<br>Auto-configuration of game paths. |
| **Binary CHF Inspector**<br>SHA-256 fingerprinting & duplicate detection. | **Web URI Protocol**<br>One-click install via `biometrics://` links. | **Live Radar Watcher**<br>Real-time tracking of in-game character saves. |

---

## 📥 Installation

### Prerequisites
- Windows 10/11
- Star Citizen installed (LIVE/PTU/EPTU/EVO)

## 🎮 Game Compatibility & Support

**BioMetrics** is updated regularly to support the latest Star Citizen patches.

✅ **Fully Compatible with the Latest Star Citizen Version**

*Compatible with LIVE, PTU, EPTU and EVO environments.*

### Download Binary

<div align="center">
  <a href="https://github.com/Spieler1ONE1/SCCharacters/releases/download/v2.4.0/SCCharacters.exe">
    <img src="https://img.shields.io/badge/Download-SCCharacters_v2.4.0-2ea44f?style=for-the-badge&logo=windows&logoColor=white" alt="Download Now"/>
  </a>
</div>

1. **Download**: Click the button above to download `SCCharacters.exe` directly.
2. **Run**: Double-click the executable to launch the tool.
   - *Note: You may need to bypass Windows SmartScreen as this is a new unsigned application.*
   - *No installation required - it's a portable app.*

### Changelog

Patch notes for every version live in [CHANGELOG.md](CHANGELOG.md) and in the [GitHub Releases](https://github.com/Spieler1ONE1/SCCharacters/releases).

---

## 🛠️ Build from Source (Developers)

If you wish to contribute or compile **BioMetrics** manually on Windows:

### 1. Clone the Repository
```bash
git clone https://github.com/Spieler1ONE1/SCCharacters.git
cd SCCharacters
```

### 2. Create and Activate Virtual Environment
```bash
python -m venv venv
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# On Windows CMD:
.\venv\Scripts\activate.bat
```

### 3. Install Dependencies
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install pyinstaller
```

### 4. Run Automated Test Suite
```bash
pytest -v
```

### 5. Build Standalone Executable
Compile `dist/SCCharacters.exe` using the optimized PyInstaller specification:
```bash
pyinstaller --noconfirm SCCharacters.spec
```
The compiled binary will be placed inside the `dist/` directory.


---

## 🖥️ Usage

1. **Launch BioMetrics**: Open the application. On first run, it will attempt to auto-detect your Star Citizen `CustomCharacters` folder.
2. **Import Characters**:
   - Go to the **Online Tab** to browse and download.
   - Or drop your `.chf` files into the **Installed Tab**.
3. **Apply to Game**: Once installed, the characters appear in your Star Citizen character customization menu under "Import Character".

---

## ❓ Frequently Asked Questions (FAQ)

### How do I install Star Citizen character presets?
Simply download the **BioMetrics Manager**, browse the online repository tab, and click "Install" on any character you like. The tool handles the file placement automatically.

### Where are Star Citizen character files located?
Star Citizen stores character files in `StarCitizen\LIVE\user\client\0\CustomCharacters`. BioMetrics detects this path automatically so you don't have to find it yourself.

### Can I share my Star Citizen character DNA?
Yes! Use the **Backup** feature to export your character to a file, which you can then share with friends or the community.

### Is this tool safe to use with Star Citizen?
Yes, this tool only manages local `.chf` files (character presets) and does not modify game memory or executable files. It is compliant with the Star Citizen Fandom FAQ.

---

## 💬 Community

Join our growing community on Discord to share your characters, ask for help, or discuss features:

<a href="https://discord.gg/TGjCmzHR">
  <img src="https://img.shields.io/badge/Discord-Join%20Server-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="Join Discord"/>
</a>

---

## 🤝 Contributing

Contributions are welcome! If you have ideas for new features or language improvements:
1. Fork the repository.
2. Create your feature branch (`git checkout -b feature/AmazingFeature`).
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`).
4. Push to the branch (`git push origin feature/AmazingFeature`).
5. Open a Pull Request.

---

## 🌟 Acknowledgements

Special thanks to these incredible resources that made this project possible:
- **[Star Citizen Characters](https://www.star-citizen-characters.com/)**: The primary source for collecting diverse character profiles.
- **[StarChar.app](https://starchar.app/)**: An essential tool used for detailed character customization and creation.

---

## 📜 Credits

**Creator**: [SpielerWAN]([https://www.youtube.com/@SpielerWAN](https://www.twitch.tv/spielerwan))
*Star Citizen Content Creator*

---

---

## ⚖️ Legal Disclaimer | [Roberts Space Industries](https://robertsspaceindustries.com/)

<div align="center">
  <img src="assets/made_by_community.png" alt="Made by the Community" width="150">
  <br><br>
</div>

This project is an **unofficial fan-made tool** and is not affiliated with, endorsed by, or sponsored by Cloud Imperium Games (CIG) or Roberts Space Industries (RSI).

All content related to Star Citizen is property of Cloud Imperium Rights LLC.
**Star Citizen®**, **Roberts Space Industries®**, and **Cloud Imperium®** are registered trademarks of Cloud Imperium Rights LLC.

This project adheres to the [Star Citizen Fandom FAQ](https://support.robertsspaceindustries.com/hc/en-us/articles/360006895793-Star-Citizen-Fankit-and-Fandom-FAQ).

> *This is an unofficial Star Citizen fan project, not affiliated with the Cloud Imperium group of companies. All content on this site not authored by its host or users are property of their respective owners.*
