#!/usr/bin/env python3
"""
Cross-platform build script for Finance Dashboard
Supports Windows, macOS, and Linux builds using PyInstaller
"""

import subprocess
import sys
import os
import shutil
import platform

def get_platform():
    """Get the current platform name."""
    system = platform.system().lower()
    if system == 'darwin':
        return 'macos'
    elif system == 'windows':
        return 'windows'
    else:
        return 'linux'

def get_spec_file():
    """Get the appropriate spec file for the current platform."""
    plat = get_platform()
    if plat == 'macos':
        return 'FinanceDashboard_macos.spec'
    else:
        return 'FinanceDashboard.spec'

def create_virtual_env():
    """Create a virtual environment for building."""
    venv_name = 'build_venv'

    if os.path.exists(venv_name):
        print(f"Virtual environment '{venv_name}' already exists.")
        return venv_name

    print(f"Creating virtual environment '{venv_name}'...")
    subprocess.run([sys.executable, '-m', 'venv', venv_name], check=True)
    return venv_name

def get_venv_python(venv_name):
    """Get the path to the Python executable in the virtual environment."""
    if get_platform() == 'windows':
        return os.path.join(venv_name, 'Scripts', 'python.exe')
    else:
        return os.path.join(venv_name, 'bin', 'python')

def get_venv_pip(venv_name):
    """Get the path to pip in the virtual environment."""
    if get_platform() == 'windows':
        return os.path.join(venv_name, 'Scripts', 'pip.exe')
    else:
        return os.path.join(venv_name, 'bin', 'pip')

def install_dependencies(venv_name):
    """Install required dependencies in the virtual environment."""
    pip = get_venv_pip(venv_name)

    print("Upgrading pip...")
    subprocess.run([pip, 'install', '--upgrade', 'pip'], check=True)

    print("Installing dependencies from requirements.txt...")
    subprocess.run([pip, 'install', '-r', 'requirements.txt'], check=True)

    # Ensure PyInstaller is installed
    print("Ensuring PyInstaller is installed...")
    subprocess.run([pip, 'install', 'pyinstaller>=6.0.0'], check=True)

    # macOS-specific: Install Pillow for icon conversion if needed
    if get_platform() == 'macos':
        print("Installing Pillow for icon conversion...")
        subprocess.run([pip, 'install', 'Pillow'], check=True)

def convert_ico_to_icns():
    """Convert .ico to .icns for macOS (requires Pillow or system tools)."""
    if get_platform() != 'macos':
        return

    ico_path = 'dashImage.ico'
    icns_path = 'dashImage.icns'

    if os.path.exists(icns_path):
        print(f"macOS icon '{icns_path}' already exists.")
        return

    if not os.path.exists(ico_path):
        print(f"Warning: '{ico_path}' not found. App will use default icon.")
        return

    print("Converting .ico to .icns for macOS...")

    try:
        # Method 1: Try using iconutil (macOS native tool)
        # First convert ico to png using sips or PIL
        from PIL import Image

        # Create iconset directory
        iconset_dir = 'dashImage.iconset'
        os.makedirs(iconset_dir, exist_ok=True)

        # Open the ico file and extract/resize to required sizes
        img = Image.open(ico_path)

        # Required sizes for macOS iconset
        sizes = [16, 32, 64, 128, 256, 512, 1024]

        for size in sizes:
            # Standard resolution
            resized = img.resize((size, size), Image.LANCZOS)
            resized.save(os.path.join(iconset_dir, f'icon_{size}x{size}.png'))

            # Retina resolution (2x) - only for sizes up to 512
            if size <= 512:
                retina_size = size * 2
                resized_2x = img.resize((retina_size, retina_size), Image.LANCZOS)
                resized_2x.save(os.path.join(iconset_dir, f'icon_{size}x{size}@2x.png'))

        # Use iconutil to create .icns
        result = subprocess.run(
            ['iconutil', '-c', 'icns', iconset_dir, '-o', icns_path],
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            print(f"Successfully created '{icns_path}'")
        else:
            print(f"iconutil failed: {result.stderr}")
            print("The app will build with .ico file instead.")

        # Clean up iconset directory
        shutil.rmtree(iconset_dir, ignore_errors=True)

    except ImportError:
        print("Pillow not available. Install it with: pip install Pillow")
        print("The app will build with .ico file (may show default icon on macOS).")
    except Exception as e:
        print(f"Could not convert icon: {e}")
        print("The app will build with .ico file (may show default icon on macOS).")

def clean_build():
    """Clean previous build artifacts."""
    print("Cleaning previous build artifacts...")

    dirs_to_clean = ['build', 'dist']
    for dir_name in dirs_to_clean:
        if os.path.exists(dir_name):
            print(f"  Removing {dir_name}/")
            shutil.rmtree(dir_name)

def build_app(venv_name, clean=True):
    """Build the application using PyInstaller."""
    if clean:
        clean_build()

    python = get_venv_python(venv_name)
    spec_file = get_spec_file()

    print(f"\nBuilding for {get_platform()} using {spec_file}...")

    # Run PyInstaller
    cmd = [python, '-m', 'PyInstaller', spec_file, '--noconfirm']

    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd)

    if result.returncode == 0:
        print("\n" + "=" * 50)
        print("BUILD SUCCESSFUL!")
        print("=" * 50)

        plat = get_platform()
        if plat == 'macos':
            app_path = os.path.join('dist', 'FinanceDashboard.app')
            print(f"\nmacOS Application: {app_path}")
            print("\nTo install, drag FinanceDashboard.app to your Applications folder.")
        elif plat == 'windows':
            exe_path = os.path.join('dist', 'FinanceDashboard.exe')
            print(f"\nWindows Executable: {exe_path}")
        else:
            exe_path = os.path.join('dist', 'FinanceDashboard', 'FinanceDashboard')
            print(f"\nLinux Executable: {exe_path}")
    else:
        print("\n" + "=" * 50)
        print("BUILD FAILED!")
        print("=" * 50)
        print("Check the output above for errors.")
        sys.exit(1)

def main():
    """Main build function."""
    import argparse

    parser = argparse.ArgumentParser(description='Build Finance Dashboard application')
    parser.add_argument('--clean', action='store_true',
                        help='Clean build artifacts before building')
    parser.add_argument('--no-venv', action='store_true',
                        help='Skip virtual environment creation (use current Python)')
    parser.add_argument('--skip-deps', action='store_true',
                        help='Skip dependency installation')
    args = parser.parse_args()

    print("=" * 50)
    print("Finance Dashboard Build Script")
    print(f"Platform: {get_platform()}")
    print(f"Python: {sys.version}")
    print("=" * 50)

    # Change to script directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    print(f"\nWorking directory: {os.getcwd()}")

    if args.no_venv:
        venv_name = None
        if not args.skip_deps:
            print("\nInstalling dependencies globally...")
            subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'], check=True)
    else:
        # Create or use virtual environment
        venv_name = create_virtual_env()

        if not args.skip_deps:
            install_dependencies(venv_name)

    # Convert icon for macOS
    if get_platform() == 'macos':
        convert_ico_to_icns()

    # Build the application
    build_app(venv_name if venv_name else '.', clean=args.clean)

if __name__ == '__main__':
    main()
