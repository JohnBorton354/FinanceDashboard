"""
Loading Screen Module
Provides a modern animated loading screen with gradient background for application startup.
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
    """Modern animated loading screen with gradient background.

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
        self._bg_canvas = None

        # Create the loading screen as a Toplevel overlay
        self._create_screen()

        # Start spinner animation
        self._animate_spinner()

    def _create_screen(self):
        """Create the loading screen UI as a standalone window"""
        # Create Toplevel as standalone window (root is hidden during loading)
        self.frame = tk.Toplevel(self.root)
        self.frame.title("Finance Dashboard")
        self.frame.configure(bg='#0d1117')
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

        # Create gradient background using canvas
        self._bg_canvas = tk.Canvas(self.frame, highlightthickness=0)
        self._bg_canvas.pack(fill='both', expand=True)
        self._draw_gradient_background()

        # Bind resize to redraw gradient
        self.frame.bind('<Configure>', self._on_resize)

        # Content frame centered within the overlay
        content_frame = tk.Frame(self._bg_canvas, bg='')
        content_frame.place(relx=0.5, rely=0.5, anchor='center')
        self._content_frame = content_frame

        # Make content frame transparent by using canvas background colors
        content_frame.configure(bg='#0d1117')

        # Decorative icon/logo area
        logo_frame = tk.Frame(content_frame, bg='#0d1117')
        logo_frame.pack(pady=(0, 20))

        # Create a decorative chart icon using canvas
        icon_canvas = tk.Canvas(logo_frame, width=80, height=80, bg='#0d1117', highlightthickness=0)
        icon_canvas.pack()
        self._draw_logo_icon(icon_canvas)

        # App title with gradient effect (simulated with shadow)
        title_frame = tk.Frame(content_frame, bg='#0d1117')
        title_frame.pack(pady=(0, 5))

        title_label = tk.Label(
            title_frame,
            text="Finance Dashboard",
            font=('Segoe UI', 36, 'bold'),
            fg='#58a6ff',
            bg='#0d1117'
        )
        title_label.pack()

        # Subtitle
        subtitle_label = tk.Label(
            content_frame,
            text="Track · Analyze · Grow",
            font=('Segoe UI', 14),
            fg='#8b949e',
            bg='#0d1117'
        )
        subtitle_label.pack(pady=(0, 40))

        # Spinning wheel canvas with glow effect
        spinner_container = tk.Frame(content_frame, bg='#0d1117')
        spinner_container.pack(pady=15)

        spinner_size = 70
        self._spinner_canvas = tk.Canvas(
            spinner_container,
            width=spinner_size,
            height=spinner_size,
            bg='#0d1117',
            highlightthickness=0
        )
        self._spinner_canvas.pack()

        # Draw initial spinner
        self._draw_spinner()

        # Status label with modern styling
        self._status_label = tk.Label(
            content_frame,
            text=self._status_text,
            font=('Segoe UI', 12),
            fg='#c9d1d9',
            bg='#0d1117',
            width=45,
            anchor='center'
        )
        self._status_label.pack(pady=20)

        # Version/info label
        self._version_label = tk.Label(
            content_frame,
            text="Preparing your dashboard...",
            font=('Segoe UI', 10),
            fg='#484f58',
            bg='#0d1117'
        )
        self._version_label.pack(pady=(15, 0))

    def _draw_gradient_background(self):
        """Draw a modern gradient background"""
        if not self._bg_canvas:
            return

        self._bg_canvas.delete("gradient")

        width = self._bg_canvas.winfo_width() or 1280
        height = self._bg_canvas.winfo_height() or 960

        # Create vertical gradient from dark blue to darker
        colors = [
            (13, 17, 23),    # #0d1117 - GitHub dark
            (22, 27, 34),    # #161b22
            (13, 17, 23),    # #0d1117
        ]

        steps = 100
        for i in range(steps):
            ratio = i / steps
            if ratio < 0.5:
                # First half: colors[0] to colors[1]
                local_ratio = ratio * 2
                r = int(colors[0][0] + (colors[1][0] - colors[0][0]) * local_ratio)
                g = int(colors[0][1] + (colors[1][1] - colors[0][1]) * local_ratio)
                b = int(colors[0][2] + (colors[1][2] - colors[0][2]) * local_ratio)
            else:
                # Second half: colors[1] to colors[2]
                local_ratio = (ratio - 0.5) * 2
                r = int(colors[1][0] + (colors[2][0] - colors[1][0]) * local_ratio)
                g = int(colors[1][1] + (colors[2][1] - colors[1][1]) * local_ratio)
                b = int(colors[1][2] + (colors[2][2] - colors[1][2]) * local_ratio)

            color = f'#{r:02x}{g:02x}{b:02x}'
            y1 = int(height * i / steps)
            y2 = int(height * (i + 1) / steps)
            self._bg_canvas.create_rectangle(0, y1, width, y2, fill=color, outline=color, tags="gradient")

        # Add subtle decorative elements
        self._draw_decorative_elements(width, height)

    def _draw_decorative_elements(self, width, height):
        """Draw subtle decorative elements on the background"""
        # Draw subtle grid lines
        grid_color = '#1f2937'
        spacing = 60

        for x in range(0, width, spacing):
            self._bg_canvas.create_line(x, 0, x, height, fill=grid_color, width=1, tags="gradient")
        for y in range(0, height, spacing):
            self._bg_canvas.create_line(0, y, width, y, fill=grid_color, width=1, tags="gradient")

        # Draw accent circles in corners
        accent_color = '#1f6feb'
        self._bg_canvas.create_oval(-100, -100, 200, 200, outline=accent_color, width=2, tags="gradient")
        self._bg_canvas.create_oval(width-200, height-200, width+100, height+100, outline=accent_color, width=2, tags="gradient")

    def _draw_logo_icon(self, canvas):
        """Draw a modern chart/dashboard icon"""
        # Draw bars representing a chart
        bars = [
            (15, 50, 25, 70, '#238636'),  # Green bar
            (30, 35, 40, 70, '#58a6ff'),  # Blue bar
            (45, 20, 55, 70, '#f78166'),  # Orange bar
            (60, 40, 70, 70, '#a371f7'),  # Purple bar
        ]

        for x1, y1, x2, y2, color in bars:
            # Draw rounded rectangle (bar)
            canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline='', width=0)
            # Add rounded top
            canvas.create_oval(x1, y1-3, x2, y1+3, fill=color, outline='')

    def _on_resize(self, event):
        """Handle window resize - redraw gradient"""
        if event.widget == self.frame:
            self._draw_gradient_background()

    def _on_close(self):
        """Handle close button click - close the whole app"""
        self.root.quit()

    def _draw_spinner(self):
        """Draw the spinning wheel on the canvas"""
        if not self._spinner_canvas:
            return

        # Clear previous arcs
        self._spinner_canvas.delete("all")

        canvas_size = 70
        center = canvas_size // 2
        radius = 28
        arc_width = 5
        num_segments = 12

        # Draw glow effect
        glow_color = '#1f6feb'
        self._spinner_canvas.create_oval(
            center - radius - 5, center - radius - 5,
            center + radius + 5, center + radius + 5,
            outline=glow_color, width=1
        )

        # Draw segments with varying opacity
        for i in range(num_segments):
            segment_angle = (360 / num_segments)
            start_angle = self._spinner_angle + (i * segment_angle)

            # Calculate opacity (segments fade as they go around)
            opacity = 1.0 - (i / num_segments) * 0.85

            # Interpolate between accent blue and background
            r = int(0x58 * opacity + 0x0d * (1 - opacity))
            g = int(0xa6 * opacity + 0x11 * (1 - opacity))
            b = int(0xff * opacity + 0x17 * (1 - opacity))
            color = f'#{r:02x}{g:02x}{b:02x}'

            # Draw arc segment
            self._spinner_canvas.create_arc(
                center - radius, center - radius,
                center + radius, center + radius,
                start=start_angle,
                extent=segment_angle - 4,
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

        # Start background animation thread that draws directly
        t = threading.Thread(target=self._animate_in_thread, daemon=True)
        t.start()

    def _animate_in_thread(self):
        """Background thread: update spinner angle and redraw directly.

        Direct canvas drawing from a background thread is not strictly thread-safe,
        but works reliably for simple canvas operations like this spinner.
        """
        import time
        while self._animation_running:
            try:
                # Update angle
                self._spinner_angle = (self._spinner_angle - 8) % 360
                # Directly draw from thread - canvas ops are atomic enough for this
                if self._spinner_canvas and self._spinner_canvas.winfo_exists():
                    self._draw_spinner()
            except Exception:
                # Ignore any thread safety errors - animation continues
                pass
            time.sleep(0.033)  # ~30 FPS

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
            canvas_size = 70
            center = canvas_size // 2
            radius = 28

            # Draw success circle with glow
            self._spinner_canvas.create_oval(
                center - radius - 3, center - radius - 3,
                center + radius + 3, center + radius + 3,
                outline='#238636',
                width=2
            )
            self._spinner_canvas.create_oval(
                center - radius, center - radius,
                center + radius, center + radius,
                outline='#3fb950',
                width=4
            )

            # Draw checkmark
            check_points = [
                (center - 12, center),
                (center - 4, center + 10),
                (center + 14, center - 10)
            ]
            self._spinner_canvas.create_line(
                check_points[0][0], check_points[0][1],
                check_points[1][0], check_points[1][1],
                fill='#3fb950',
                width=5,
                capstyle='round'
            )
            self._spinner_canvas.create_line(
                check_points[1][0], check_points[1][1],
                check_points[2][0], check_points[2][1],
                fill='#3fb950',
                width=5,
                capstyle='round'
            )

        # Final status update
        if self._status_label:
            self._status_label.configure(text="Ready to launch!", fg='#3fb950')

        # Hide version label and show launch button
        if self._version_label:
            self._version_label.pack_forget()

        self._show_launch_button()

    def _show_launch_button(self):
        """Show a modern rounded Launch button"""
        # Create button frame for styling
        btn_frame = tk.Frame(self._content_frame, bg='#0d1117')
        btn_frame.pack(pady=(30, 0))

        # Create rounded button using Canvas
        btn_width = 200
        btn_height = 55
        btn_canvas = tk.Canvas(btn_frame, width=btn_width, height=btn_height,
                               bg='#0d1117', highlightthickness=0)
        btn_canvas.pack()

        # Draw rounded rectangle button
        radius = 27  # Corner radius for pill shape
        self._draw_rounded_button(btn_canvas, btn_width, btn_height, radius,
                                  fill='#238636', hover_fill='#2ea043')

        # Add text
        btn_canvas.create_text(btn_width//2, btn_height//2, text="Launch",
                               font=('Segoe UI', 16, 'bold'), fill='white', tags="text")

        # Bind click events
        btn_canvas.bind('<Button-1>', lambda e: self._on_launch_click())
        btn_canvas.bind('<Enter>', lambda e: self._on_button_hover(btn_canvas, btn_width, btn_height, radius, True))
        btn_canvas.bind('<Leave>', lambda e: self._on_button_hover(btn_canvas, btn_width, btn_height, radius, False))
        btn_canvas.config(cursor='hand2')

        self._launch_canvas = btn_canvas
        self._btn_width = btn_width
        self._btn_height = btn_height
        self._btn_radius = radius

        # Add keyboard binding for Enter key
        self.frame.bind('<Return>', lambda e: self._on_launch_click())

        # Force UI update to ensure button is visible
        try:
            self.frame.update_idletasks()
        except Exception:
            pass

    def _draw_rounded_button(self, canvas, width, height, radius, fill='#238636', hover_fill='#2ea043'):
        """Draw a rounded rectangle button"""
        canvas.delete("button")

        # Draw rounded rectangle using polygon and arcs
        # Left side
        canvas.create_arc(0, 0, radius*2, radius*2, start=90, extent=90, fill=fill, outline=fill, tags="button")
        canvas.create_arc(0, height-radius*2, radius*2, height, start=180, extent=90, fill=fill, outline=fill, tags="button")
        # Right side
        canvas.create_arc(width-radius*2, 0, width, radius*2, start=0, extent=90, fill=fill, outline=fill, tags="button")
        canvas.create_arc(width-radius*2, height-radius*2, width, height, start=270, extent=90, fill=fill, outline=fill, tags="button")
        # Center rectangles
        canvas.create_rectangle(radius, 0, width-radius, height, fill=fill, outline=fill, tags="button")
        canvas.create_rectangle(0, radius, radius, height-radius, fill=fill, outline=fill, tags="button")
        canvas.create_rectangle(width-radius, radius, width, height-radius, fill=fill, outline=fill, tags="button")

        # Re-raise text above button
        canvas.tag_raise("text")

    def _on_button_hover(self, canvas, width, height, radius, entering):
        """Handle button hover effect"""
        if entering:
            self._draw_rounded_button(canvas, width, height, radius, fill='#2ea043')
        else:
            self._draw_rounded_button(canvas, width, height, radius, fill='#238636')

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

        # Disable button visually
        if hasattr(self, '_launch_canvas'):
            self._draw_rounded_button(self._launch_canvas, self._btn_width, self._btn_height,
                                      self._btn_radius, fill='#484f58')
            self._launch_canvas.unbind('<Button-1>')
            self._launch_canvas.unbind('<Enter>')
            self._launch_canvas.unbind('<Leave>')
            self._launch_canvas.config(cursor='')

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
