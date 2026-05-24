"""
Loading Screen Module
Provides an animated loading screen with spinning wheel for application startup.
Uses a Toplevel overlay that stays on top of the main window.
"""

import os
import sys
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional


def _get_resource_path(filename):
    """Get absolute path to resource, works for dev and PyInstaller"""
    if getattr(sys, 'frozen', False):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, filename)


class LoadingScreen:
    """Animated loading screen with spinning wheel indicator.

    Uses a Toplevel window that overlays the main window and stays on top
    until the user clicks Launch.
    """

    def __init__(self, root: tk.Tk, on_complete: Optional[Callable] = None):
        self.root = root
        self.on_complete = on_complete
        self._animation_running = True
        self._building_mode = False
        self._status_text = "Initializing..."
        self._spinner_angle = 0
        self._spinner_canvas = None
        self._status_label = None
        self._launch_button = None
        self._version_label = None
        self._transitioning = False
        self._lift_timer_active = False

        # Create the loading screen as a Toplevel overlay
        self._create_screen()

        # Start spinner animation
        self._animate_spinner()

    def _create_screen(self):
        """Create the loading screen UI as a standalone window"""
        # Create Toplevel as standalone window (root is hidden during loading)
        self.frame = tk.Toplevel(self.root)
        self.frame.title("Finance Dashboard")
        self.frame.configure(bg='#1a1a2e')
        self.frame.overrideredirect(False)  # Keep window decorations
        self.frame.resizable(True, True)

        # Center on screen with same dimensions as main dashboard
        width = 1280
        height = 960
        screen_width = self.frame.winfo_screenwidth()
        screen_height = self.frame.winfo_screenheight()
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        self.frame.geometry(f"{width}x{height}+{x}+{y}")

        # Store geometry for syncing with root window later
        self._window_geometry = f"{width}x{height}+{x}+{y}"

        # Keep loading screen focused
        self.frame.focus_force()

        # Set window icon to match the main app
        try:
            icon_path = _get_resource_path("dashImage.ico")
            if os.path.exists(icon_path):
                self.frame.iconbitmap(default=icon_path)
        except Exception:
            pass

        # Periodically lift the window to stay on top during dashboard building
        self._lift_timer_active = True
        self._periodic_lift()

        # Handle close button - close the whole app
        self.frame.protocol('WM_DELETE_WINDOW', self._on_close)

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
        subtitle_label.pack(pady=(0, 30))

        # Spinning wheel canvas
        spinner_size = 60
        self._spinner_canvas = tk.Canvas(
            content_frame,
            width=spinner_size,
            height=spinner_size,
            bg='#1a1a2e',
            highlightthickness=0
        )
        self._spinner_canvas.pack(pady=20)

        # Draw initial spinner
        self._draw_spinner()

        # Status label with fixed width to prevent jumping
        self._status_label = tk.Label(
            content_frame,
            text=self._status_text,
            font=('Segoe UI', 11),
            fg='#a8dadc',
            bg='#1a1a2e',
            width=45,
            anchor='center'
        )
        self._status_label.pack(pady=15)

        # Version/info label
        self._version_label = tk.Label(
            content_frame,
            text="Loading application...",
            font=('Segoe UI', 9),
            fg='#495057',
            bg='#1a1a2e'
        )
        self._version_label.pack(pady=(20, 0))

    def _on_close(self):
        """Handle close button click - close the whole app"""
        self.root.quit()

    def _draw_spinner(self):
        """Draw the spinning wheel on the canvas"""
        if not self._spinner_canvas:
            return

        # Clear previous arcs
        self._spinner_canvas.delete("all")

        canvas_size = 60
        center = canvas_size // 2
        radius = 22
        arc_width = 4
        num_segments = 12

        # Draw segments with varying opacity
        for i in range(num_segments):
            # Calculate angle for this segment
            segment_angle = (360 / num_segments)
            start_angle = self._spinner_angle + (i * segment_angle)

            # Calculate opacity (segments fade as they go around)
            opacity = 1.0 - (i / num_segments) * 0.8

            # Convert opacity to color (interpolate between #4a90e2 and #1a1a2e)
            r = int(0x4a + (0x1a - 0x4a) * (1 - opacity))
            g = int(0x90 + (0x1a - 0x90) * (1 - opacity))
            b = int(0xe2 + (0x2e - 0xe2) * (1 - opacity))
            color = f'#{r:02x}{g:02x}{b:02x}'

            # Draw arc segment
            self._spinner_canvas.create_arc(
                center - radius, center - radius,
                center + radius, center + radius,
                start=start_angle,
                extent=segment_angle - 3,  # Small gap between segments
                style='arc',
                outline=color,
                width=arc_width
            )

    def _animate_spinner(self):
        """Animate the spinning wheel"""
        if not self._animation_running:
            return

        # Update angle
        self._spinner_angle = (self._spinner_angle - 8) % 360

        # Redraw spinner
        self._draw_spinner()

        # Schedule next frame
        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.after(30, self._animate_spinner)
        except Exception:
            pass

    def set_building_state(self):
        """Switch to thread-driven animation while the main thread builds the dashboard."""
        import threading
        # Stop the main-thread after() loop
        self._animation_running = False

        # Re-enable for the thread loop
        self._animation_running = True
        self._building_mode = True
        t = threading.Thread(target=self._animate_in_thread, daemon=True)
        t.start()

    def _animate_in_thread(self):
        """Background thread: directly update spinner and force redraw.

        During building mode, we can't rely on the main thread's event loop
        to process after() callbacks, so we directly update the canvas and
        call update_idletasks() to flush the drawing.
        """
        import time
        while self._animation_running:
            try:
                if self.frame and self.frame.winfo_exists():
                    # Directly update spinner state and redraw
                    self._spinner_angle = (self._spinner_angle - 8) % 360
                    self._draw_spinner()
                    # Force the canvas to redraw immediately
                    if self._spinner_canvas:
                        self._spinner_canvas.update_idletasks()
                else:
                    break
            except Exception:
                break
            time.sleep(0.033)

    def _step_spinner(self):
        """Advance angle and redraw — used by main thread animation."""
        if not self._animation_running:
            return
        self._spinner_angle = (self._spinner_angle - 8) % 360
        self._draw_spinner()

    def _periodic_lift(self):
        """Periodically lift the loading screen to stay on top during dashboard building."""
        if not self._lift_timer_active:
            return
        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.lift()
                self.frame.focus_force()
                self.frame.after(100, self._periodic_lift)
        except Exception:
            pass

    def update_progress(self, progress: int, status: str = None):
        """Update the status text."""
        if status and self._status_label:
            self._status_text = status
            try:
                self._status_label.configure(text=status)
            except Exception:
                pass

        # Force UI update
        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.update_idletasks()
        except Exception:
            pass

    def ensure_on_top(self):
        """Ensure the loading screen stays on top of other widgets."""
        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.lift()
                self.frame.focus_force()
        except Exception:
            pass

    def complete(self):
        """Signal that loading is complete and show Launch button"""
        # Stop spinner animation
        self._animation_running = False

        # Ensure frame is on top before showing launch button
        self.ensure_on_top()

        # Draw a static completed spinner (full circle with checkmark)
        if self._spinner_canvas:
            self._spinner_canvas.delete("all")
            canvas_size = 60
            center = canvas_size // 2
            radius = 22

            # Draw checkmark circle
            self._spinner_canvas.create_oval(
                center - radius, center - radius,
                center + radius, center + radius,
                outline='#4a90e2',
                width=4
            )

            # Draw checkmark
            check_points = [
                (center - 10, center),
                (center - 3, center + 8),
                (center + 12, center - 8)
            ]
            self._spinner_canvas.create_line(
                check_points[0][0], check_points[0][1],
                check_points[1][0], check_points[1][1],
                fill='#6bcf7f',
                width=4,
                capstyle='round'
            )
            self._spinner_canvas.create_line(
                check_points[1][0], check_points[1][1],
                check_points[2][0], check_points[2][1],
                fill='#6bcf7f',
                width=4,
                capstyle='round'
            )

        # Final status update
        if self._status_label:
            self._status_label.configure(text="Ready to launch!")

        # Hide version label and show launch button
        if self._version_label:
            self._version_label.pack_forget()

        self._show_launch_button()

    def _show_launch_button(self):
        """Show the Launch button when loading is complete"""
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
        self.frame.bind('<Return>', lambda e: self._on_launch_click())

        # Force UI update to ensure button is visible
        try:
            self.frame.update_idletasks()
        except Exception:
            pass

    def _on_launch_click(self):
        """Handle Launch button click"""
        if self._transitioning:
            return
        self._transitioning = True

        # Unbind Enter key
        try:
            self.frame.unbind('<Return>')
        except Exception:
            pass

        # Disable button to prevent double-click
        if self._launch_button:
            self._launch_button.configure(state='disabled', bg='#6c757d')

        self._transition_out()

    def _transition_out(self):
        """Remove loading screen and reveal dashboard."""
        self._animation_running = False
        self._lift_timer_active = False

        # Get current loading screen geometry to sync with root window
        try:
            current_geometry = self.frame.geometry()
        except Exception:
            current_geometry = self._window_geometry

        # Show the root window with the same geometry as loading screen
        try:
            self.root.geometry(current_geometry)
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass

        # Call completion callback (triggers dashboard refresh)
        if self.on_complete:
            self.on_complete()

        # Destroy the loading screen Toplevel
        if self.frame and self.frame.winfo_exists():
            self.frame.destroy()

    def destroy(self):
        """Clean up the loading screen."""
        self._animation_running = False
        self._lift_timer_active = False
        try:
            # Show root window if it was hidden
            self.root.deiconify()
        except Exception:
            pass
        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.destroy()
        except Exception:
            pass
