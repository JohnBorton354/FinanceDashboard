"""
Loading Screen Module
Provides an animated loading screen for application startup.
"""

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional


class LoadingScreen:
    """Animated loading screen with progress indication.

    Uses indeterminate progress bar for smooth animation that doesn't
    depend on main thread timing.
    """

    def __init__(self, root: tk.Tk, on_complete: Optional[Callable] = None):
        self.root = root
        self.on_complete = on_complete
        self._animation_running = True
        self._progress = 0
        self._status_text = "Initializing..."
        self._progress_bar = None
        self._status_label = None
        self._determinate_mode = False
        self._launch_button = None
        self._version_label = None

        # Create the loading screen
        self._create_screen()

    def _create_screen(self):
        """Create the loading screen UI"""
        # Configure root for loading screen
        self.root.configure(bg='#1a1a2e')

        # Full-window overlay frame that covers everything
        self.frame = tk.Frame(self.root, bg='#1a1a2e')
        self.frame.place(x=0, y=0, relwidth=1, relheight=1)

        # Content frame centered within the overlay
        content_frame = tk.Frame(self.frame, bg='#1a1a2e')
        content_frame.place(relx=0.5, rely=0.5, anchor='center')
        self._content_frame = content_frame

        # App title
        title_label = tk.Label(
            content_frame,
            text="Finance Dashboard",
            font=('Segoe UI', 28, 'bold'),
            fg='#a8dadc',
            bg='#1a1a2e'
        )
        title_label.pack(pady=(0, 10))

        # Subtitle
        subtitle_label = tk.Label(
            content_frame,
            text="Personal Finance Management",
            font=('Segoe UI', 12),
            fg='#6c757d',
            bg='#1a1a2e'
        )
        subtitle_label.pack(pady=(0, 40))

        # Progress bar - use indeterminate mode for smooth animation
        style = ttk.Style()
        style.configure(
            "Loading.Horizontal.TProgressbar",
            troughcolor='#2b3e50',
            background='#4a90e2',
            thickness=8
        )

        self._progress_bar = ttk.Progressbar(
            content_frame,
            style="Loading.Horizontal.TProgressbar",
            length=350,
            mode='indeterminate'
        )
        self._progress_bar.pack(pady=30)

        # Start indeterminate animation
        self._progress_bar.start(15)  # 15ms interval for smooth animation

        # Status label with fixed width to prevent jumping
        self._status_label = tk.Label(
            content_frame,
            text=self._status_text,
            font=('Segoe UI', 11),
            fg='#a8dadc',
            bg='#1a1a2e',
            width=40,
            anchor='center'
        )
        self._status_label.pack(pady=15)

        # Version/copyright
        self._version_label = tk.Label(
            content_frame,
            text="Loading application...",
            font=('Segoe UI', 9),
            fg='#495057',
            bg='#1a1a2e'
        )
        self._version_label.pack(pady=(30, 0))

    def update_progress(self, progress: int, status: str = None):
        """Update the progress and status text.

        Args:
            progress: Progress percentage (0-100)
            status: Optional status message to display
        """
        self._progress = min(100, max(0, progress))

        # Switch to determinate mode once we have real progress
        if not self._determinate_mode and progress > 0:
            self._determinate_mode = True
            self._progress_bar.stop()
            self._progress_bar.configure(mode='determinate', maximum=100)

        if self._determinate_mode and self._progress_bar:
            self._progress_bar['value'] = self._progress

        if status and self._status_label:
            self._status_text = status
            self._status_label.configure(text=status)

        # Force UI update
        try:
            self.root.update_idletasks()
        except Exception:
            pass

    def complete(self):
        """Signal that loading is complete and show Launch button"""
        self._animation_running = False

        # Stop progress bar animation
        if self._progress_bar:
            self._progress_bar.stop()
            self._progress_bar.configure(mode='determinate', maximum=100)
            self._progress_bar['value'] = 100

        # Final status update
        if self._status_label:
            self._status_label.configure(text="Ready to launch!")

        # Hide version label and show launch button
        if self._version_label:
            self._version_label.pack_forget()

        self._show_launch_button()

    def _show_launch_button(self):
        """Show the Launch button when loading is complete"""
        # Use tk.Button for consistent appearance on dark background
        self._launch_button = tk.Button(
            self._content_frame,
            text="Launch",
            font=('Segoe UI', 14, 'bold'),
            fg='white',
            bg='#4a90e2',
            activeforeground='white',
            activebackground='#3a7bc8',
            relief='flat',
            padx=40,
            pady=12,
            cursor='hand2',
            command=self._on_launch_click
        )
        self._launch_button.pack(pady=(25, 0))

        # Add keyboard binding for Enter key
        self.root.bind('<Return>', lambda e: self._on_launch_click())

        # Force UI update to ensure button is visible
        try:
            self.root.update_idletasks()
        except Exception:
            pass

    def _on_launch_click(self):
        """Handle Launch button click"""
        # Unbind Enter key
        self.root.unbind('<Return>')

        # Disable button to prevent double-click
        if self._launch_button:
            self._launch_button.configure(state='disabled', bg='#6c757d')

        # Transition to dashboard
        self._transition_out()

    def _transition_out(self):
        """Remove loading screen and show main app"""
        # Remove loading screen
        if self.frame and self.frame.winfo_exists():
            self.frame.destroy()

        # Reset root background
        self.root.configure(bg='')

        # Call completion callback
        if self.on_complete:
            self.on_complete()

    def destroy(self):
        """Clean up the loading screen"""
        self._animation_running = False
        if self._progress_bar:
            self._progress_bar.stop()
        if self.frame and self.frame.winfo_exists():
            self.frame.destroy()
