## CursorisKey 0.2.9

Control the mouse cursor with your keyboard.

### What’s new
- New design: four equal-size pages with smooth transitions
- Full-window themes: Light, Dark, Green, Purple, Red, Blue, Yellow, with a smooth color fade
- Animated switches
- Cursor speed slider can be dragged
- Sharper rendering on scaled Windows displays

### Fixed
- Shortcuts such as `Ctrl+B` and `Shift+A` work when the modifier is pressed first
- The window shows up with its taskbar icon; a second launch opens the running app
- Removed the “Cursor mode is on” overlay
- Saved settings and shortcuts are kept across updates

### Download

| System | File |
|---|---|
| Windows | `CursorisKey-win-v0.2.9.exe` |
| Linux (X11) | `CursorisKey-linux-v0.2.9` |
| macOS | `CursorisKey-macos-v0.2.9.zip` |

Click a file under **Assets** below, or use the command line.

**Windows (PowerShell)**
```powershell
curl.exe -L -o CursorisKey.exe https://github.com/IGIFI-IT/CursorisKey/releases/download/v0.2.9/CursorisKey-win-v0.2.9.exe
.\CursorisKey.exe
```

**Linux**
```bash
curl -L -o CursorisKey https://github.com/IGIFI-IT/CursorisKey/releases/download/v0.2.9/CursorisKey-linux-v0.2.9
chmod +x CursorisKey
./CursorisKey
```

**macOS**
```bash
curl -L -o CursorisKey.zip https://github.com/IGIFI-IT/CursorisKey/releases/download/v0.2.9/CursorisKey-macos-v0.2.9.zip
unzip CursorisKey.zip
open CursorisKey.app
```
macOS asks for Accessibility and Input Monitoring permissions (System Settings → Privacy & Security).

### Security note
This build is not code signed yet, so Windows SmartScreen or Microsoft Defender may warn about it. Download it only from this page.
