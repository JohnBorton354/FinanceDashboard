# Building Finance Dashboard for macOS

This guide explains how to build the Finance Dashboard application for macOS.

## Prerequisites

1. **Python 3.9 or higher** - Install from [python.org](https://www.python.org/downloads/macos/) or via Homebrew:
   ```bash
   brew install python@3.11
   ```

2. **Xcode Command Line Tools** (for iconutil):
   ```bash
   xcode-select --install
   ```

3. **Tkinter** - Usually included with Python from python.org. If using Homebrew Python:
   ```bash
   brew install python-tk@3.11
   ```

## Quick Build

The easiest way to build is using the cross-platform build script:

```bash
# Clone or download the repository
cd FinanceDashboard

# Run the build script
python3 build.py
```

This will:
- Create a virtual environment (`build_venv`)
- Install all dependencies
- Convert the icon to macOS format (.icns)
- Build the .app bundle

The output will be in `dist/FinanceDashboard.app`.

## Manual Build

If you prefer to build manually:

### 1. Create and activate a virtual environment

```bash
python3 -m venv build_venv
source build_venv/bin/activate
```

### 2. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
pip install pyinstaller
```

### 3. Convert icon (optional but recommended)

If you want the app to have the custom icon, convert the .ico to .icns:

```bash
# Install Pillow for icon conversion
pip install Pillow

# The build script handles this automatically, or you can do it manually:
# Create iconset directory and convert using iconutil
mkdir dashImage.iconset
sips -z 16 16 dashImage.ico --out dashImage.iconset/icon_16x16.png
sips -z 32 32 dashImage.ico --out dashImage.iconset/icon_16x16@2x.png
sips -z 32 32 dashImage.ico --out dashImage.iconset/icon_32x32.png
sips -z 64 64 dashImage.ico --out dashImage.iconset/icon_32x32@2x.png
sips -z 128 128 dashImage.ico --out dashImage.iconset/icon_128x128.png
sips -z 256 256 dashImage.ico --out dashImage.iconset/icon_128x128@2x.png
sips -z 256 256 dashImage.ico --out dashImage.iconset/icon_256x256.png
sips -z 512 512 dashImage.ico --out dashImage.iconset/icon_256x256@2x.png
sips -z 512 512 dashImage.ico --out dashImage.iconset/icon_512x512.png
sips -z 1024 1024 dashImage.ico --out dashImage.iconset/icon_512x512@2x.png
iconutil -c icns dashImage.iconset
rm -rf dashImage.iconset
```

### 4. Build the application

```bash
pyinstaller FinanceDashboard_macos.spec --noconfirm
```

The built application will be at `dist/FinanceDashboard.app`.

## Installation

After building:

1. Open Finder and navigate to the `dist` folder
2. Drag `FinanceDashboard.app` to your Applications folder
3. Double-click to run

### First Launch - Gatekeeper Warning

Since the app is not signed with an Apple Developer certificate, macOS may show a security warning:

1. **Option A**: Right-click (or Control-click) the app and select "Open", then click "Open" in the dialog
2. **Option B**: Go to System Preferences > Security & Privacy > General, and click "Open Anyway"

## Code Signing (Optional)

For distribution, you may want to sign the app:

```bash
# Sign the app (requires Apple Developer certificate)
codesign --force --deep --sign "Developer ID Application: Your Name" dist/FinanceDashboard.app

# Notarize for distribution (requires Apple Developer account)
xcrun notarytool submit dist/FinanceDashboard.zip --apple-id your@email.com --team-id TEAMID --password app-specific-password
```

## Troubleshooting

### "Python not configured for Tk" error

If you see this error, Tkinter is not properly installed:

```bash
# If using Homebrew
brew install python-tk@3.11

# Or reinstall Python from python.org which includes Tkinter
```

### Application crashes on launch

1. Try building with console enabled for debugging. Edit `FinanceDashboard_macos.spec` and change `console=False` to `console=True`
2. Run from Terminal to see error messages:
   ```bash
   dist/FinanceDashboard.app/Contents/MacOS/FinanceDashboard
   ```

### Icon not showing

Make sure the `dashImage.icns` file was created successfully. You can also manually create it using any image editor that supports .icns format.

### Build fails with module not found

Ensure all dependencies are installed in the virtual environment:

```bash
source build_venv/bin/activate
pip install -r requirements.txt
```

## Building for Both Intel and Apple Silicon

The default build creates a native binary for your current architecture. To create a universal binary:

1. Install Python as a universal binary
2. Edit `FinanceDashboard_macos.spec` and change:
   ```python
   target_arch=None,  # Change to: target_arch='universal2',
   ```
3. Rebuild the application

Note: Universal builds require all dependencies to support both architectures.

## File Locations

After installation, the application stores data in:
- Database: `~/Documents/FinanceDashboard/finance_data.db`
- Logs: `~/Documents/FinanceDashboard/logs/`

## Support

For issues or questions, please open an issue on the project repository.
