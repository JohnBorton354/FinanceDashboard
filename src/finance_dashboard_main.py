#!/usr/bin/env python3
"""
Personal Finance Dashboard - Main Application
Entry point for the finance dashboard application.
"""
import sys
import os

# Set up import path for PyInstaller bundled executable
# This MUST happen before importing local modules like dashboard
if getattr(sys, 'frozen', False):
    # Running as compiled executable - add the bundle directory to path
    bundle_dir = sys._MEIPASS
    if bundle_dir not in sys.path:
        sys.path.insert(0, bundle_dir)
else:
    # Running in development - add the script's directory to path
    script_dir = os.path.dirname(os.path.abspath(__file__))
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)

# Now import other modules after path is set up
import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
from dashboard import FinanceDashboard


def get_resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    if hasattr(sys, '_MEIPASS'):
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    else:
        base_path = os.path.abspath(os.path.dirname(__file__))
    return os.path.join(base_path, relative_path)


def main():
    """Main function to start the finance dashboard application"""
    root = tb.Window(themename="darkly")
    root.title("Finance Dashboard")

    # Set icon using resource path helper
    try:
        icon_path = get_resource_path("dashImage.ico")
        if os.path.exists(icon_path):
            root.iconbitmap(icon_path)
    except Exception:
        pass  # Icon not critical, continue without it

    # Set window icon and other properties if needed
    root.resizable(True, True)
    # Create and run the application
    app = FinanceDashboard(root)
    
    try:
        root.mainloop()
    except KeyboardInterrupt:
        print("\nApplication closed by user")
    except Exception as e:
        print(f"Application error: {e}")
    finally:
        root.quit()

if __name__ == "__main__":
    main()
