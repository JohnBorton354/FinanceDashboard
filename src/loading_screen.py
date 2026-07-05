"""
Loading Screen Module
Provides a modern animated loading screen with gradient background for application startup.
Uses a Toplevel overlay that stays on top of the main window.
"""

import os
import sys
import math
import random
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional, List, Tuple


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

    # Modern color palette
    COLORS = {
        'bg_dark': '#0d1117',
        'bg_mid': '#161b22',
        'bg_light': '#21262d',
        'accent_blue': '#58a6ff',
        'accent_green': '#3fb950',
        'accent_purple': '#a371f7',
        'accent_orange': '#f78166',
        'accent_cyan': '#79c0ff',
        'text_primary': '#f0f6fc',
        'text_secondary': '#8b949e',
        'text_muted': '#484f58',
        'glow_blue': '#1f6feb',
        'success': '#238636',
        'success_light': '#2ea043',
    }

    def __init__(self, root: tk.Tk, on_complete: Optional[Callable] = None):
        self.root = root
        self.on_complete = on_complete
        self._animation_running = True
        self._particles_running = True  # Separate flag - particles continue after complete()
        self._building_mode = False
        self._pending_spinner_draw = False  # Prevents duplicate spinner draws from thread
        self._status_text = "Initializing"
        self._spinner_angle = 0
        self._spinner_canvas = None
        self._status_label = None
        self._launch_button = None
        self._version_label = None
        self._transitioning = False
        self._loading_complete = False  # Separate flag for dots animation
        self._lift_timer_active = False
        self._bg_canvas = None
        self._progress = 0
        self._progress_bar = None
        self._logo_canvas = None
        self._logo_pulse = 0
        self._dots_count = 0
        self._particles: List[dict] = []
        self._orbs: List[dict] = []

        # Create the loading screen as a Toplevel overlay
        self._create_screen()

        # Initialize orbs (use relative positioning)
        self._init_orbs()

        # Start animations - particles initialized after window is mapped
        self._animate_spinner()
        self._animate_logo()
        self._animate_dots()

        # Defer particle initialization until window is displayed
        self.frame.after(100, self._start_particles)

    def _create_screen(self):
        """Create the loading screen UI as a standalone window"""
        # Create Toplevel as standalone window (root is hidden during loading)
        self.frame = tk.Toplevel(self.root)
        self.frame.title("Finance Dashboard")
        self.frame.configure(bg=self.COLORS['bg_dark'])
        self.frame.overrideredirect(False)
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

        # Glass-effect content card
        self._create_content_card()

    def _create_content_card(self):
        """Create the centered content card with glass effect"""
        # Content frame centered within the overlay
        content_frame = tk.Frame(self._bg_canvas, bg=self.COLORS['bg_mid'],
                                 highlightbackground=self.COLORS['bg_light'],
                                 highlightthickness=1)
        content_frame.place(relx=0.5, rely=0.5, anchor='center')
        self._content_frame = content_frame

        # Inner padding frame
        inner_frame = tk.Frame(content_frame, bg=self.COLORS['bg_mid'])
        inner_frame.pack(padx=60, pady=50)
        self._inner_frame = inner_frame

        # Animated logo/icon area
        logo_frame = tk.Frame(inner_frame, bg=self.COLORS['bg_mid'])
        logo_frame.pack(pady=(0, 25))

        self._logo_canvas = tk.Canvas(logo_frame, width=100, height=100,
                                      bg=self.COLORS['bg_mid'], highlightthickness=0)
        self._logo_canvas.pack()
        self._draw_logo_icon()

        # App title
        title_label = tk.Label(
            inner_frame,
            text="Finance Dashboard",
            font=('Segoe UI', 38, 'bold'),
            fg=self.COLORS['text_primary'],
            bg=self.COLORS['bg_mid']
        )
        title_label.pack(pady=(0, 8))

        # Subtitle with styled separator dots
        subtitle_label = tk.Label(
            inner_frame,
            text="Track  •  Analyze  •  Grow",
            font=('Segoe UI', 13),
            fg=self.COLORS['text_secondary'],
            bg=self.COLORS['bg_mid']
        )
        subtitle_label.pack(pady=(0, 45))

        # Spinner area
        spinner_container = tk.Frame(inner_frame, bg=self.COLORS['bg_mid'])
        spinner_container.pack(pady=10)

        spinner_size = 80
        self._spinner_canvas = tk.Canvas(
            spinner_container,
            width=spinner_size,
            height=spinner_size,
            bg=self.COLORS['bg_mid'],
            highlightthickness=0
        )
        self._spinner_canvas.pack()
        self._draw_spinner()

        # Progress bar
        progress_frame = tk.Frame(inner_frame, bg=self.COLORS['bg_mid'])
        progress_frame.pack(pady=(20, 15), fill='x')

        self._progress_bar = tk.Canvas(progress_frame, width=280, height=6,
                                       bg=self.COLORS['bg_dark'], highlightthickness=0)
        self._progress_bar.pack()
        self._draw_progress_bar()

        # Status label with animated dots
        self._status_label = tk.Label(
            inner_frame,
            text=self._status_text,
            font=('Segoe UI', 12),
            fg=self.COLORS['text_secondary'],
            bg=self.COLORS['bg_mid'],
            width=40,
            anchor='center'
        )
        self._status_label.pack(pady=(10, 20))

        # Version/info label
        self._version_label = tk.Label(
            inner_frame,
            text="v1.0  •  Preparing your dashboard",
            font=('Segoe UI', 10),
            fg=self.COLORS['text_muted'],
            bg=self.COLORS['bg_mid']
        )
        self._version_label.pack(pady=(10, 0))

    def _start_particles(self):
        """Initialize and start particle animation after window is displayed"""
        self._init_particles()
        self._animate_particles()

    def _init_particles(self):
        """Initialize floating particles based on current window size"""
        self._particles = []
        # Get current canvas dimensions, fallback to defaults
        width = self._bg_canvas.winfo_width() if self._bg_canvas else 1280
        height = self._bg_canvas.winfo_height() if self._bg_canvas else 960
        if width < 100:
            width = 1280
        if height < 100:
            height = 960

        for _ in range(25):
            self._particles.append({
                'x': random.randint(0, width),
                'y': random.randint(0, height),
                'size': random.randint(2, 5),
                'speed': random.uniform(0.3, 1.2),
                'opacity': random.uniform(0.1, 0.4),
                'color': random.choice([
                    self.COLORS['accent_blue'],
                    self.COLORS['accent_purple'],
                    self.COLORS['accent_cyan']
                ])
            })

    def _adjust_particles_to_window(self):
        """Adjust particle positions to fill entire window on resize"""
        if not self._bg_canvas or not self._particles:
            return

        width = self._bg_canvas.winfo_width() or 1280
        height = self._bg_canvas.winfo_height() or 960

        # Redistribute all particles evenly across the new window size
        for p in self._particles:
            # If particle is outside bounds, respawn randomly in full area
            if p['x'] > width or p['y'] > height:
                p['x'] = random.randint(0, width)
                p['y'] = random.randint(0, height)
            else:
                # Scale existing particles to spread across new area
                # This helps fill expanded regions
                if random.random() < 0.3:  # 30% chance to redistribute
                    p['x'] = random.randint(0, width)
                    p['y'] = random.randint(0, height)

    def _init_orbs(self):
        """Initialize glowing background orbs"""
        self._orbs = [
            {'x': 0.15, 'y': 0.2, 'size': 300, 'color': self.COLORS['accent_purple'], 'phase': 0},
            {'x': 0.85, 'y': 0.75, 'size': 350, 'color': self.COLORS['accent_blue'], 'phase': 1.5},
            {'x': 0.5, 'y': 0.9, 'size': 250, 'color': self.COLORS['accent_cyan'], 'phase': 3},
        ]

    def _draw_gradient_background(self):
        """Draw a modern gradient background with orbs and particles"""
        if not self._bg_canvas:
            return

        self._bg_canvas.delete("gradient")
        self._bg_canvas.delete("orb")
        self._bg_canvas.delete("particle")

        width = self._bg_canvas.winfo_width() or 1280
        height = self._bg_canvas.winfo_height() or 960

        # Base gradient
        colors = [
            (13, 17, 23),    # #0d1117
            (22, 27, 34),    # #161b22
            (13, 17, 23),    # #0d1117
        ]

        steps = 80
        for i in range(steps):
            ratio = i / steps
            if ratio < 0.5:
                local_ratio = ratio * 2
                r = int(colors[0][0] + (colors[1][0] - colors[0][0]) * local_ratio)
                g = int(colors[0][1] + (colors[1][1] - colors[0][1]) * local_ratio)
                b = int(colors[0][2] + (colors[1][2] - colors[0][2]) * local_ratio)
            else:
                local_ratio = (ratio - 0.5) * 2
                r = int(colors[1][0] + (colors[2][0] - colors[1][0]) * local_ratio)
                g = int(colors[1][1] + (colors[2][1] - colors[1][1]) * local_ratio)
                b = int(colors[1][2] + (colors[2][2] - colors[1][2]) * local_ratio)

            color = f'#{r:02x}{g:02x}{b:02x}'
            y1 = int(height * i / steps)
            y2 = int(height * (i + 1) / steps)
            self._bg_canvas.create_rectangle(0, y1, width, y2, fill=color, outline=color, tags="gradient")

        # Draw subtle grid
        self._draw_grid(width, height)

        # Draw glowing orbs
        self._draw_orbs(width, height)

    def _draw_grid(self, width, height):
        """Draw a subtle grid pattern"""
        grid_color = '#1a1f26'
        spacing = 50

        for x in range(0, width + spacing, spacing):
            self._bg_canvas.create_line(x, 0, x, height, fill=grid_color, width=1, tags="gradient")
        for y in range(0, height + spacing, spacing):
            self._bg_canvas.create_line(0, y, width, y, fill=grid_color, width=1, tags="gradient")

    def _draw_orbs(self, width, height):
        """Draw glowing background orbs"""
        for orb in self._orbs:
            cx = int(width * orb['x'])
            cy = int(height * orb['y'])
            size = orb['size']

            # Draw multiple layers for glow effect
            for i in range(5, 0, -1):
                layer_size = size * (i / 5)
                opacity = 0.03 * (6 - i)

                # Convert hex to RGB and apply opacity
                hex_color = orb['color'].lstrip('#')
                r = int(hex_color[0:2], 16)
                g = int(hex_color[2:4], 16)
                b = int(hex_color[4:6], 16)

                # Blend with background
                bg_r, bg_g, bg_b = 13, 17, 23
                final_r = int(bg_r + (r - bg_r) * opacity)
                final_g = int(bg_g + (g - bg_g) * opacity)
                final_b = int(bg_b + (b - bg_b) * opacity)
                color = f'#{final_r:02x}{final_g:02x}{final_b:02x}'

                self._bg_canvas.create_oval(
                    cx - layer_size, cy - layer_size,
                    cx + layer_size, cy + layer_size,
                    fill=color, outline='', tags="orb"
                )

    def _draw_particles(self):
        """Draw floating particles"""
        if not self._bg_canvas:
            return

        self._bg_canvas.delete("particle")

        for p in self._particles:
            # Apply opacity to color
            hex_color = p['color'].lstrip('#')
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)

            bg_r, bg_g, bg_b = 13, 17, 23
            final_r = int(bg_r + (r - bg_r) * p['opacity'])
            final_g = int(bg_g + (g - bg_g) * p['opacity'])
            final_b = int(bg_b + (b - bg_b) * p['opacity'])
            color = f'#{final_r:02x}{final_g:02x}{final_b:02x}'

            self._bg_canvas.create_oval(
                p['x'] - p['size'], p['y'] - p['size'],
                p['x'] + p['size'], p['y'] + p['size'],
                fill=color, outline='', tags="particle"
            )

    def _animate_particles(self):
        """Animate floating particles - continues even after loading complete"""
        if not self._particles_running:
            return

        width = self._bg_canvas.winfo_width() or 1280
        height = self._bg_canvas.winfo_height() or 960

        for p in self._particles:
            p['y'] -= p['speed']
            # Respawn at bottom when particle goes off top
            if p['y'] < -10:
                p['y'] = height + 10
                p['x'] = random.randint(0, width)
            # Handle particles outside x-bounds after resize
            if p['x'] > width:
                p['x'] = random.randint(0, width)

        self._draw_particles()

        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.after(50, self._animate_particles)
        except Exception:
            pass

    def _draw_logo_icon(self):
        """Draw animated chart icon with pulse effect"""
        if not self._logo_canvas:
            return

        self._logo_canvas.delete("all")

        # Pulse effect - scale bars slightly
        pulse = 1 + math.sin(self._logo_pulse) * 0.05

        # Bar configurations: (x, base_height, color)
        bars = [
            (20, 45, self.COLORS['accent_green']),
            (38, 60, self.COLORS['accent_blue']),
            (56, 35, self.COLORS['accent_orange']),
            (74, 50, self.COLORS['accent_purple']),
        ]

        bar_width = 12
        base_y = 85

        for x, base_height, color in bars:
            height = base_height * pulse
            y1 = base_y - height
            y2 = base_y

            # Draw bar with rounded top
            self._logo_canvas.create_rectangle(x, y1 + 6, x + bar_width, y2,
                                               fill=color, outline='')
            self._logo_canvas.create_oval(x, y1, x + bar_width, y1 + 12,
                                          fill=color, outline='')

            # Add subtle highlight
            highlight = self._lighten_color(color, 0.3)
            self._logo_canvas.create_line(x + 2, y1 + 8, x + 2, y2 - 2,
                                          fill=highlight, width=2)

    def _lighten_color(self, hex_color: str, amount: float) -> str:
        """Lighten a hex color by a percentage"""
        hex_color = hex_color.lstrip('#')
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)

        r = min(255, int(r + (255 - r) * amount))
        g = min(255, int(g + (255 - g) * amount))
        b = min(255, int(b + (255 - b) * amount))

        return f'#{r:02x}{g:02x}{b:02x}'

    def _animate_logo(self):
        """Animate the logo pulse"""
        if not self._animation_running:
            return

        self._logo_pulse += 0.15
        self._draw_logo_icon()

        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.after(50, self._animate_logo)
        except Exception:
            pass

    def _animate_dots(self):
        """Animate loading dots in status"""
        if not self._animation_running:
            return

        self._dots_count = (self._dots_count + 1) % 4
        dots = "." * self._dots_count

        if self._status_label and not self._loading_complete:
            try:
                base_text = self._status_text.rstrip('.')
                self._status_label.config(text=f"{base_text}{dots}")
            except Exception:
                pass

        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.after(400, self._animate_dots)
        except Exception:
            pass

    def _draw_progress_bar(self):
        """Draw the progress bar"""
        if not self._progress_bar:
            return

        self._progress_bar.delete("all")
        width = 280
        height = 6
        radius = 3

        # Background track
        self._draw_rounded_rect(self._progress_bar, 0, 0, width, height, radius,
                                self.COLORS['bg_light'])

        # Progress fill
        if self._progress > 0:
            fill_width = int((width - 2) * (self._progress / 100))
            if fill_width > 0:
                # Gradient effect using multiple rectangles
                for i in range(fill_width):
                    ratio = i / max(fill_width, 1)
                    color = self._interpolate_color(
                        self.COLORS['accent_blue'],
                        self.COLORS['accent_cyan'],
                        ratio
                    )
                    self._progress_bar.create_rectangle(
                        1 + i, 1, 2 + i, height - 1,
                        fill=color, outline=''
                    )

    def _draw_rounded_rect(self, canvas, x1, y1, x2, y2, radius, fill):
        """Draw a rounded rectangle"""
        canvas.create_arc(x1, y1, x1 + radius * 2, y1 + radius * 2,
                          start=90, extent=90, fill=fill, outline=fill)
        canvas.create_arc(x2 - radius * 2, y1, x2, y1 + radius * 2,
                          start=0, extent=90, fill=fill, outline=fill)
        canvas.create_arc(x1, y2 - radius * 2, x1 + radius * 2, y2,
                          start=180, extent=90, fill=fill, outline=fill)
        canvas.create_arc(x2 - radius * 2, y2 - radius * 2, x2, y2,
                          start=270, extent=90, fill=fill, outline=fill)
        canvas.create_rectangle(x1 + radius, y1, x2 - radius, y2, fill=fill, outline=fill)
        canvas.create_rectangle(x1, y1 + radius, x2, y2 - radius, fill=fill, outline=fill)

    def _interpolate_color(self, color1: str, color2: str, ratio: float) -> str:
        """Interpolate between two hex colors"""
        c1 = color1.lstrip('#')
        c2 = color2.lstrip('#')

        r1, g1, b1 = int(c1[0:2], 16), int(c1[2:4], 16), int(c1[4:6], 16)
        r2, g2, b2 = int(c2[0:2], 16), int(c2[2:4], 16), int(c2[4:6], 16)

        r = int(r1 + (r2 - r1) * ratio)
        g = int(g1 + (g2 - g1) * ratio)
        b = int(b1 + (b2 - b1) * ratio)

        return f'#{r:02x}{g:02x}{b:02x}'

    def _on_resize(self, event):
        """Handle window resize - redraw gradient and adjust particles"""
        if event.widget == self.frame:
            self._draw_gradient_background()
            # Adjust particles to fit within new window bounds
            self._adjust_particles_to_window()

    def _on_close(self):
        """Handle close button click - close the whole app"""
        self.root.quit()

    def _draw_spinner(self):
        """Draw the spinning wheel on the canvas"""
        if not self._spinner_canvas:
            return

        self._spinner_canvas.delete("all")

        canvas_size = 80
        center = canvas_size // 2
        radius = 32
        arc_width = 4
        num_segments = 12

        # Outer glow ring
        for i in range(3, 0, -1):
            glow_opacity = 0.1 * i
            hex_color = self.COLORS['glow_blue'].lstrip('#')
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            bg_r, bg_g, bg_b = 22, 27, 34  # bg_mid
            final_r = int(bg_r + (r - bg_r) * glow_opacity)
            final_g = int(bg_g + (g - bg_g) * glow_opacity)
            final_b = int(bg_b + (b - bg_b) * glow_opacity)
            glow_color = f'#{final_r:02x}{final_g:02x}{final_b:02x}'

            offset = i * 2
            self._spinner_canvas.create_oval(
                center - radius - offset, center - radius - offset,
                center + radius + offset, center + radius + offset,
                outline=glow_color, width=1
            )

        # Draw segments with gradient opacity
        for i in range(num_segments):
            segment_angle = (360 / num_segments)
            start_angle = self._spinner_angle + (i * segment_angle)

            # Calculate opacity (segments fade as they go around)
            opacity = 1.0 - (i / num_segments) * 0.9

            # Interpolate between accent blue and background
            r = int(0x58 * opacity + 0x16 * (1 - opacity))
            g = int(0xa6 * opacity + 0x1b * (1 - opacity))
            b = int(0xff * opacity + 0x22 * (1 - opacity))
            color = f'#{r:02x}{g:02x}{b:02x}'

            self._spinner_canvas.create_arc(
                center - radius, center - radius,
                center + radius, center + radius,
                start=start_angle,
                extent=segment_angle - 3,
                style='arc',
                outline=color,
                width=arc_width
            )

    def _animate_spinner(self):
        """Animate the spinning wheel"""
        if not self._animation_running:
            return

        self._spinner_angle = (self._spinner_angle - 8) % 360
        self._draw_spinner()

        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.after(30, self._animate_spinner)
        except Exception:
            pass

    def set_building_state(self):
        """Switch to thread-driven animation while the main thread builds the dashboard."""
        import threading
        self._animation_running = False
        self._animation_running = True
        self._building_mode = True
        self._pending_spinner_draw = False

        t = threading.Thread(target=self._animate_in_thread, daemon=True)
        t.start()

    def _animate_in_thread(self):
        """Background thread: update spinner angle and schedule drawing on main thread."""
        import time
        while self._animation_running:
            try:
                self._spinner_angle = (self._spinner_angle - 8) % 360
                # Schedule drawing on main thread (thread-safe)
                if not self._pending_spinner_draw and self.frame and self.frame.winfo_exists():
                    self._pending_spinner_draw = True
                    self.frame.after(0, self._draw_spinner_safe)
            except Exception:
                pass
            time.sleep(0.033)

    def _draw_spinner_safe(self):
        """Thread-safe spinner drawing - called from main thread via after()."""
        self._pending_spinner_draw = False
        if self._animation_running and self._spinner_canvas:
            try:
                self._draw_spinner()
            except Exception:
                pass

    def _periodic_lift(self):
        """Periodically lift the loading screen to stay on top during dashboard building.

        Uses lift() only to stay above the dashboard window, but does NOT use focus_force()
        which would steal focus from other applications the user is working in.
        """
        if not self._lift_timer_active:
            return
        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.lift()
                self.frame.after(100, self._periodic_lift)
        except Exception:
            pass

    def update_progress(self, progress: int, status: str = None):
        """Update the progress bar and status text."""
        self._progress = min(100, max(0, progress))

        if status:
            self._status_text = status.rstrip('.')

        try:
            self._draw_progress_bar()
            if self._status_label:
                self._status_label.configure(text=self._status_text)
        except Exception:
            pass

        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.update_idletasks()
        except Exception:
            pass

    def ensure_on_top(self):
        """Ensure the loading screen stays on top of dashboard widgets.

        Uses lift() only to stay above the dashboard, avoiding focus_force()
        which would steal focus from other applications.
        """
        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.lift()
        except Exception:
            pass

    def complete(self):
        """Signal that loading is complete and show Launch button"""
        import time

        # Stop all animations
        self._animation_running = False
        self._loading_complete = True  # Prevents dots animation from overwriting status

        # Wait for background animation thread to stop (if running from set_building_state)
        # Use longer delay and multiple sleeps to ensure thread has exited
        if self._building_mode:
            for _ in range(3):  # Wait up to ~150ms for thread to stop
                time.sleep(0.05)
            self._building_mode = False

        self.ensure_on_top()

        # Update progress to 100%
        self._progress = 100
        self._draw_progress_bar()

        # Clear spinner canvas completely before drawing checkmark
        if self._spinner_canvas:
            self._spinner_canvas.delete("all")
            # Force canvas update before drawing new content
            try:
                self._spinner_canvas.update_idletasks()
            except Exception:
                pass
            canvas_size = 80
            center = canvas_size // 2
            radius = 32

            # Success glow
            for i in range(4, 0, -1):
                glow_opacity = 0.15 * i
                hex_color = self.COLORS['accent_green'].lstrip('#')
                r = int(hex_color[0:2], 16)
                g = int(hex_color[2:4], 16)
                b = int(hex_color[4:6], 16)
                bg_r, bg_g, bg_b = 22, 27, 34
                final_r = int(bg_r + (r - bg_r) * glow_opacity)
                final_g = int(bg_g + (g - bg_g) * glow_opacity)
                final_b = int(bg_b + (b - bg_b) * glow_opacity)
                glow_color = f'#{final_r:02x}{final_g:02x}{final_b:02x}'

                offset = i * 3
                self._spinner_canvas.create_oval(
                    center - radius - offset, center - radius - offset,
                    center + radius + offset, center + radius + offset,
                    outline=glow_color, width=2
                )

            # Success circle
            self._spinner_canvas.create_oval(
                center - radius, center - radius,
                center + radius, center + radius,
                outline=self.COLORS['accent_green'],
                width=4
            )

            # Checkmark
            check_points = [
                (center - 14, center),
                (center - 4, center + 12),
                (center + 16, center - 12)
            ]
            self._spinner_canvas.create_line(
                check_points[0][0], check_points[0][1],
                check_points[1][0], check_points[1][1],
                fill=self.COLORS['accent_green'],
                width=5,
                capstyle='round'
            )
            self._spinner_canvas.create_line(
                check_points[1][0], check_points[1][1],
                check_points[2][0], check_points[2][1],
                fill=self.COLORS['accent_green'],
                width=5,
                capstyle='round'
            )

        # Force render the checkmark immediately
        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.update_idletasks()
        except Exception:
            pass

        # Update status
        if self._status_label:
            self._status_label.configure(text="Ready to launch!", fg=self.COLORS['accent_green'])

        if self._version_label:
            self._version_label.pack_forget()

        self._show_launch_button()

    def _show_launch_button(self):
        """Show a modern rounded Launch button"""
        # Add button to inner frame for consistent spacing
        btn_frame = tk.Frame(self._inner_frame, bg=self.COLORS['bg_mid'])
        btn_frame.pack(pady=(10, 0))

        btn_width = 180
        btn_height = 44
        btn_canvas = tk.Canvas(btn_frame, width=btn_width, height=btn_height,
                               bg=self.COLORS['bg_mid'], highlightthickness=0)
        btn_canvas.pack()

        radius = 22
        self._draw_rounded_button(btn_canvas, btn_width, btn_height, radius,
                                  fill=self.COLORS['success'])

        # Button text with icon
        btn_canvas.create_text(btn_width // 2, btn_height // 2, text="▶  Launch",
                               font=('Segoe UI', 13, 'bold'), fill='white', tags="text")

        btn_canvas.bind('<Button-1>', lambda e: self._on_launch_click())
        btn_canvas.bind('<Enter>', lambda e: self._on_button_hover(btn_canvas, btn_width, btn_height, radius, True))
        btn_canvas.bind('<Leave>', lambda e: self._on_button_hover(btn_canvas, btn_width, btn_height, radius, False))
        btn_canvas.config(cursor='hand2')

        self._launch_canvas = btn_canvas
        self._btn_width = btn_width
        self._btn_height = btn_height
        self._btn_radius = radius

        self.frame.bind('<Return>', lambda e: self._on_launch_click())

        try:
            self.frame.update_idletasks()
        except Exception:
            pass

    def _draw_rounded_button(self, canvas, width, height, radius, fill='#238636'):
        """Draw a rounded rectangle button with subtle shadow"""
        canvas.delete("button")
        canvas.delete("shadow")

        # Shadow (offset down and right)
        shadow_color = '#0a0c10'
        offset = 3
        self._draw_button_shape(canvas, offset, offset, width, height, radius, shadow_color, "shadow")

        # Main button
        self._draw_button_shape(canvas, 0, 0, width, height, radius, fill, "button")

        canvas.tag_raise("text")

    def _draw_button_shape(self, canvas, x_off, y_off, width, height, radius, fill, tag):
        """Draw the button shape"""
        canvas.create_arc(x_off, y_off, x_off + radius * 2, y_off + radius * 2,
                          start=90, extent=90, fill=fill, outline=fill, tags=tag)
        canvas.create_arc(x_off + width - radius * 2, y_off, x_off + width, y_off + radius * 2,
                          start=0, extent=90, fill=fill, outline=fill, tags=tag)
        canvas.create_arc(x_off, y_off + height - radius * 2, x_off + radius * 2, y_off + height,
                          start=180, extent=90, fill=fill, outline=fill, tags=tag)
        canvas.create_arc(x_off + width - radius * 2, y_off + height - radius * 2, x_off + width, y_off + height,
                          start=270, extent=90, fill=fill, outline=fill, tags=tag)
        canvas.create_rectangle(x_off + radius, y_off, x_off + width - radius, y_off + height,
                                fill=fill, outline=fill, tags=tag)
        canvas.create_rectangle(x_off, y_off + radius, x_off + width, y_off + height - radius,
                                fill=fill, outline=fill, tags=tag)

    def _on_button_hover(self, canvas, width, height, radius, entering):
        """Handle button hover effect"""
        if entering:
            self._draw_rounded_button(canvas, width, height, radius, fill=self.COLORS['success_light'])
        else:
            self._draw_rounded_button(canvas, width, height, radius, fill=self.COLORS['success'])

    def _on_launch_click(self):
        """Handle Launch button click"""
        if self._transitioning:
            return
        self._transitioning = True

        try:
            self.frame.unbind('<Return>')
        except Exception:
            pass

        if hasattr(self, '_launch_canvas'):
            self._draw_rounded_button(self._launch_canvas, self._btn_width, self._btn_height,
                                      self._btn_radius, fill=self.COLORS['text_muted'])
            self._launch_canvas.unbind('<Button-1>')
            self._launch_canvas.unbind('<Enter>')
            self._launch_canvas.unbind('<Leave>')
            self._launch_canvas.config(cursor='')

        self._transition_out()

    def _transition_out(self):
        """Remove loading screen and reveal dashboard."""
        self._animation_running = False
        self._particles_running = False  # Stop particles when transitioning out
        self._lift_timer_active = False

        # Get current geometry including position (format: WIDTHxHEIGHT+X+Y)
        try:
            current_geometry = self.frame.geometry()
        except Exception:
            current_geometry = self._window_geometry

        # Get window state (normal, zoomed/maximized, etc.)
        try:
            window_state = self.frame.state()
        except Exception:
            window_state = 'normal'

        # Destroy loading screen first
        if self.frame and self.frame.winfo_exists():
            self.frame.destroy()

        # Show the main window first, then apply geometry/state
        try:
            self.root.deiconify()

            # Apply window state (maximized/fullscreen)
            if window_state == 'zoomed':  # Maximized on Windows
                self.root.state('zoomed')
            elif window_state == 'fullscreen':
                self.root.attributes('-fullscreen', True)
            else:
                # Normal state - apply geometry for position and size
                self.root.geometry(current_geometry)

            self.root.update()  # Process geometry and state changes
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass

        # Run the completion callback after window is visible
        if self.on_complete:
            self.on_complete()

    def destroy(self):
        """Clean up the loading screen."""
        self._animation_running = False
        self._particles_running = False
        self._lift_timer_active = False
        try:
            self.root.deiconify()
        except Exception:
            pass
        try:
            if self.frame and self.frame.winfo_exists():
                self.frame.destroy()
        except Exception:
            pass
