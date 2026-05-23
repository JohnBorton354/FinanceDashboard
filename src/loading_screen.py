"""
Loading Screen Module
Provides an animated loading screen with spinning wheel for application startup.
"""

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional
import math


class LoadingScreen:
    """Animated loading screen with spinning wheel indicator.

    Uses a canvas-based spinning wheel animation that doesn't
    depend on main thread timing for smooth visuals.
    """

    def __init__(self, root: tk.Tk, on_complete: Optional[Callable] = None):
        self.root = root
        self.on_complete = on_complete
        self._animation_running = True
        self._status_text = "Initializing..."
        self._spinner_angle = 0
        self._spinner_canvas = None
        self._status_label = None
        self._launch_button = None
        self._version_label = None
        self._spinner_arcs = []
        self._configure_binding = None
        self._overlay_configure_binding = None
        self._syncing = False
        self._building = False  # Disable Configure handlers during dashboard build

        # Create the loading screen
        self._create_screen()

        # Start spinner animation
        self._animate_spinner()

    def _sync_geometry(self):
        """Match the overlay Toplevel size and position to the main window."""
        if self._syncing:
            return
        try:
            self._syncing = True
            # wm_geometry() returns the string set via geometry() before mapping,
            # unlike winfo_width() which returns 1 until the window is shown.
            import re
            geo = self.root.wm_geometry()
            m = re.match(r'(\d+)x(\d+)', geo)
            w = int(m.group(1)) if m else 1280
            h = int(m.group(2)) if m else 960
            x = self.root.winfo_x()
            y = self.root.winfo_y()
            self.frame.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            pass
        finally:
            self._syncing = False

    def _on_root_configure(self, event):
        """Keep overlay in sync when the main window moves or resizes."""
        if self._building:
            return  # Skip during dashboard creation to allow safe update() calls
        if event.widget is self.root:
            self._sync_geometry()

    def _on_overlay_configure(self, event):
        """When the overlay is dragged, move root to stay directly behind it."""
        if self._building:
            return  # Skip during dashboard creation
        if event.widget is self.frame and not self._syncing:
            try:
                self._syncing = True
                x = self.frame.winfo_x()
                y = self.frame.winfo_y()
                import re
                m = re.match(r'(\d+)x(\d+)', self.root.wm_geometry())
                w = int(m.group(1)) if m else 1280
                h = int(m.group(2)) if m else 960
                self.root.geometry(f"{w}x{h}+{x}+{y}")
            except Exception:
                pass
            finally:
                self._syncing = False

    def _create_screen(self):
        """Create the loading screen UI"""
        # Toplevel overlay — its own window layer, always above root's child widgets
        self.root.update_idletasks()
        self.frame = tk.Toplevel(self.root)
        self.frame.title("Finance Dashboard")
        self.frame.configure(bg='#1a1a2e')
        self.frame.resizable(True, True)
        self.frame.protocol('WM_DELETE_WINDOW', self.root.quit)
        self._sync_geometry()
        # Ensure loading screen stays on top of the root window
        self.frame.lift()
        self.frame.focus_force()

        # Keep overlay in sync when the main window moves or resizes
        self._configure_binding = self.root.bind(
            '<Configure>', self._on_root_configure, add='+'
        )
        # Snap back if user tries to drag the overlay away from the main window
        self._overlay_configure_binding = self.frame.bind(
            '<Configure>', self._on_overlay_configure, add='+'
        )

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
            self.root.after(30, self._animate_spinner)
        except Exception:
            pass

    def set_building_state(self):
        """Switch to thread-driven animation while the main thread builds the dashboard.

        The normal root.after(30, ...) loop can't fire when the main thread is
        blocked in widget creation. A background thread queues each frame via
        root.after(0, ...) (thread-safe) to keep the spinner visually active.
        """
        # Disable Configure handlers so update() calls during dashboard creation
        # don't cause deadlocks from geometry syncing
        self._building = True

        # Stop the main-thread after() loop so frames don't pile up from two sources
        self._animation_running = False

        import threading
        self._animation_running = True  # re-enable for the thread loop
        t = threading.Thread(target=self._animate_in_thread, daemon=True)
        t.start()

    def _animate_in_thread(self):
        """Background thread: queue one animation frame every ~33 ms."""
        import time
        while self._animation_running:
            try:
                self.root.after(0, self._step_spinner)
            except Exception:
                break
            time.sleep(0.033)

    def _step_spinner(self):
        """Advance angle and redraw — runs on main thread via after(0, ...)."""
        if not self._animation_running:
            return
        self._spinner_angle = (self._spinner_angle - 8) % 360
        self._draw_spinner()

    def update_progress(self, progress: int, status: str = None):
        """Update the status text.

        Args:
            progress: Progress percentage (0-100) - used to detect completion
            status: Status message to display
        """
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
        # Stop spinner animation
        self._animation_running = False

        # Draw a static completed spinner (full circle)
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

        self._transition_out()

    def _transition_out(self):
        """Remove loading screen overlay and show main app."""
        self._animation_running = False

        # Remove Configure bindings so we stop trying to sync a dead window
        try:
            if self._configure_binding:
                self.root.unbind('<Configure>', self._configure_binding)
                self._configure_binding = None
        except Exception:
            pass
        try:
            if self._overlay_configure_binding and self.frame.winfo_exists():
                self.frame.unbind('<Configure>', self._overlay_configure_binding)
                self._overlay_configure_binding = None
        except Exception:
            pass

        # Capture overlay size/state and apply to root while it is still
        # withdrawn, so it appears at the correct geometry the instant it
        # becomes visible — no snap.
        self.final_state = None
        self.final_geometry = None
        try:
            if self.frame and self.frame.winfo_exists():
                self.final_state = self.frame.state()
                self.final_geometry = self.frame.wm_geometry()
        except Exception:
            pass

        try:
            if self.final_geometry:
                self.root.geometry(self.final_geometry)
            # Commit the geometry to the window manager before the window
            # is made visible so there is no intermediate wrong-size frame.
            self.root.update_idletasks()
        except Exception:
            pass

        # Show root BEFORE destroying overlay — no blank-window gap
        if self.on_complete:
            self.on_complete()

        if self.frame and self.frame.winfo_exists():
            self.frame.destroy()

    def destroy(self):
        """Clean up the loading screen."""
        self._animation_running = False
        try:
            if self._configure_binding:
                self.root.unbind('<Configure>', self._configure_binding)
        except Exception:
            pass
        if self.frame and self.frame.winfo_exists():
            self.frame.destroy()
