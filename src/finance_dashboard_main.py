#!/usr/bin/env python3
"""
Personal Finance Dashboard - Main Application
Entry point for the finance dashboard application.
"""
import sys
import os
from datetime import datetime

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


def setup_logging():
    """Set up logging to file when running as executable."""
    if getattr(sys, 'frozen', False):
        # Running as executable - set up log file
        exe_dir = os.path.dirname(sys.executable)
        logs_folder = os.path.join(exe_dir, "Logs")

        # Create Logs folder if it doesn't exist
        if not os.path.exists(logs_folder):
            os.makedirs(logs_folder)

        # Create log file with current date
        log_filename = f"finance_dashboard_{datetime.now().strftime('%Y-%m-%d')}.log"
        log_path = os.path.join(logs_folder, log_filename)

        # Redirect stdout and stderr to log file
        log_file = open(log_path, 'a', encoding='utf-8')
        sys.stdout = log_file
        sys.stderr = log_file

        # Write startup message
        print(f"\n{'='*50}")
        print(f"Finance Dashboard started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*50}")

        return log_file
    return None


# Set up logging before importing other modules
log_file = setup_logging()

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
        import traceback
        traceback.print_exc()
    finally:
        print(f"Application closed at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        root.quit()
        # Close log file if it was opened
        if log_file:
            log_file.close()

if __name__ == "__main__":
    main()
