## CursorisKey 0.2.9.1

Control the mouse cursor with your keyboard.

### Fixed
- **The window no longer closes to a tray icon that is not there.** On a desktop with no notification area, the tray library reported the icon as on screen even when it had failed to dock, so closing the window could leave no way back to the app. The app now asks the desktop whether the icon really landed and keeps the window when it did not.

### Changed
- **The release ships the folder build again.** `CursorisKey-win-0.2.9.1-folder.zip` is the same program as a folder: unzip it and run `CursorisKey.exe` inside. Antivirus engines score the one-file and the folder shapes differently, and the folder one is the shape they do not flag.
- **`SHA256SUMS.txt` is attached again**, covering every file on this page.
- **Every build now prints a fingerprint of the modules it packaged** into the build run summary, so a release can say what went into it without anyone needing a matching Python version.

Everything in 0.2.9 is unchanged: the Figma window with its four screens, the seven full-window themes, the draggable speed slider, one copy only, and shortcuts that fire in the order you press them.

### Download

| System | File |
|---|---|
| Windows (one file) | `CursorisKey-win-v0.2.9.1.exe` |
| Windows (folder) | `CursorisKey-win-0.2.9.1-folder.zip` |
| Linux (X11) | `CursorisKey-linux-v0.2.9.1` |
| macOS | `CursorisKey-macos-v0.2.9.1.zip` |

Click a file under **Assets** below, or use the command line.

**Windows (PowerShell)**
```powershell
curl.exe -L -o CursorisKey.exe https://github.com/IGIFI-IT/CursorisKey/releases/download/v0.2.9.1/CursorisKey-win-v0.2.9.1.exe
.\CursorisKey.exe
```

**Linux**
```bash
curl -L -o CursorisKey https://github.com/IGIFI-IT/CursorisKey/releases/download/v0.2.9.1/CursorisKey-linux-v0.2.9.1
chmod +x CursorisKey
./CursorisKey
```

**macOS**
```bash
curl -L -o CursorisKey.zip https://github.com/IGIFI-IT/CursorisKey/releases/download/v0.2.9.1/CursorisKey-macos-v0.2.9.1.zip
unzip CursorisKey.zip
open CursorisKey.app
```
macOS asks for Accessibility and Input Monitoring permissions (System Settings → Privacy & Security).

### Security note
This build is not code signed yet, so Windows SmartScreen or Microsoft Defender may warn about it. Download it only from this page, and check it against `SHA256SUMS.txt`.
