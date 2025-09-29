#!/usr/bin/env python3
"""
Personal Finance Dashboard - Main Application
Entry point for the finance dashboard application.
"""
import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb # Assuming ttkbootstrap is installed
from dashboard import FinanceDashboard

def main():
    """Main function to start the finance dashboard application"""
    root = tb.Window(themename="darkly")
    root.title("Dark Mode Notebook")

    root.iconbitmap("./dashImage.ico") # Replace with the path to your .ico file
    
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
