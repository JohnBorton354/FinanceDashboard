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

# Import and initialize logging
from Logger import Logger, LogLevel

# Determine log level based on execution context
# Use DEBUG in development, INFO in production
if getattr(sys, 'frozen', False):
    log_level = LogLevel.INFO
    console_output = False
else:
    log_level = LogLevel.DEBUG
    console_output = True

# Initialize the global logger
logger = Logger.initialize(level=log_level, console_output=console_output)
logger.info("Finance Dashboard starting...")

# Now import other modules after path and logging are set up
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
    logger.info("Initializing main window...")

    root = tb.Window(themename="darkly")
    root.title("Finance Dashboard")

    # Hide window while setting up to prevent flash
    root.withdraw()

    # Set icon using resource path helper
    try:
        icon_path = get_resource_path("dashImage.ico")
        if os.path.exists(icon_path):
            root.iconbitmap(icon_path)
            logger.debug(f"Icon loaded from: {icon_path}")
    except Exception as e:
        logger.warning(f"Could not load icon: {e}")

    # Set window icon and other properties if needed
    root.resizable(True, True)
    root.protocol("WM_DELETE_WINDOW", root.quit)

    # Create and run the application
    logger.info("Creating Finance Dashboard...")
    app = FinanceDashboard(root)
    logger.info("Finance Dashboard created successfully")

    # Center window on screen and show it
    root.update_idletasks()
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    # Use requested dimensions since window is withdrawn
    window_width = root.winfo_reqwidth() -200
    window_height = root.winfo_reqheight() - 200
    # Fallback to known size if requested dimensions are too small
    if window_width < 100:
        window_width = 1280
    if window_height < 100:
        window_height = 960
    print(window_width, window_height)
    x = (screen_width - window_width) // 2
    y = (screen_height - window_height) // 2
    root.geometry(f"{window_width}x{window_height}+{x}+{y}")
    root.deiconify()

    try:
        logger.info("Starting main event loop...")
        root.mainloop()
    except KeyboardInterrupt:
        logger.info("Application closed by user (KeyboardInterrupt)")
    except Exception as e:
        logger.exception("Application error", e)
    finally:
        logger.info("Application shutting down...")
        root.quit()
        logger.close()


if __name__ == "__main__":
    main()
