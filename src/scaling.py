"""
Scaling Utilities
Provides DPI-aware scaling for fonts, widgets, and layouts to ensure
the application displays correctly on screens of various sizes.
"""

import tkinter as tk


class ScalingManager:
    """Manages UI scaling based on screen size and DPI"""

    _instance = None
    _root = None
    _scale_factor = 1.0
    _base_dpi = 96  # Standard Windows DPI

    # Base sizes for a 1920x1080 screen
    BASE_SCREEN_WIDTH = 1920
    BASE_SCREEN_HEIGHT = 1080
    MIN_SCREEN_WIDTH = 1366  # Typical 14" laptop
    MIN_SCREEN_HEIGHT = 768

    @classmethod
    def initialize(cls, root: tk.Tk):
        """Initialize the scaling manager with the root window"""
        cls._root = root
        cls._calculate_scale_factor()
        return cls._instance

    @classmethod
    def _calculate_scale_factor(cls):
        """Calculate the scale factor based on screen dimensions and DPI"""
        if cls._root is None:
            cls._scale_factor = 1.0
            return

        # Get screen dimensions
        screen_width = cls._root.winfo_screenwidth()
        screen_height = cls._root.winfo_screenheight()

        # Get DPI scaling (Windows-specific)
        try:
            dpi = cls._root.winfo_fpixels('1i')
        except Exception:
            dpi = cls._base_dpi

        # Calculate scale factor based on screen size
        # Use the smaller dimension ratio to ensure everything fits
        width_ratio = screen_width / cls.BASE_SCREEN_WIDTH
        height_ratio = screen_height / cls.BASE_SCREEN_HEIGHT
        size_factor = min(width_ratio, height_ratio)

        # Also factor in DPI scaling
        dpi_factor = dpi / cls._base_dpi

        # Combine factors, but don't scale down too much for small screens
        # Minimum scale of 0.75 ensures readability on 14" laptops
        cls._scale_factor = max(0.75, min(size_factor, dpi_factor, 1.25))

    @classmethod
    def get_scale_factor(cls) -> float:
        """Get the current scale factor"""
        return cls._scale_factor

    @classmethod
    def scale(cls, value: int) -> int:
        """Scale a pixel value"""
        return int(value * cls._scale_factor)

    @classmethod
    def scale_font(cls, base_size: int) -> int:
        """Scale a font size, with minimum readability threshold"""
        scaled = int(base_size * cls._scale_factor)
        # Minimum font size for readability
        return max(scaled, 8)

    @classmethod
    def recalculate(cls):
        """Recalculate scale factor (call after window resize)"""
        cls._calculate_scale_factor()


# Font size constants (base sizes for 1920x1080)
class FontSizes:
    """Base font sizes that will be scaled"""
    TINY = 8
    SMALL = 9
    NORMAL = 10
    MEDIUM = 11
    LARGE = 12
    XLARGE = 14
    TITLE = 16
    HEADER = 18
    HUGE = 24


# Dimension constants (base sizes for 1920x1080)
class Dimensions:
    """Base dimensions that will be scaled"""
    SIDEBAR_WIDTH = 180
    BUTTON_PADDING_X = 15
    BUTTON_PADDING_Y = 12
    FRAME_PADDING = 10
    WIDGET_SPACING = 5
    TREEVIEW_ROW_HEIGHT = 28
    ENTRY_WIDTH = 15
    COMBOBOX_WIDTH = 20


def get_scaled_font(family: str = "Segoe UI", size: int = FontSizes.NORMAL,
                    weight: str = "normal") -> tuple:
    """Get a font tuple with scaled size"""
    scaled_size = ScalingManager.scale_font(size)
    if weight == "normal":
        return (family, scaled_size)
    return (family, scaled_size, weight)


def get_scaled_dimension(base_value: int) -> int:
    """Get a scaled dimension value"""
    return ScalingManager.scale(base_value)


def scaled_dialog_size(base_width: int, base_height: int) -> str:
    """Return a WxH geometry string scaled to the current screen size.

    Keeps dialogs proportional to screen resolution so they never overflow
    on small screens and don't look tiny on high-DPI / large displays.
    A 10% lower-bound ensures the dialog is never unusably small.
    """
    scale = ScalingManager.get_scale_factor()
    w = max(int(base_width * scale), int(base_width * 0.7))
    h = max(int(base_height * scale), int(base_height * 0.7))
    return f"{w}x{h}"


def scaled_figsize(base_width: float, base_height: float) -> tuple:
    """Return a (w, h) figsize tuple scaled to the current screen size."""
    scale = ScalingManager.get_scale_factor()
    return (base_width * scale, base_height * scale)


def configure_widget_scaling(root: tk.Tk):
    """Configure ttk widget scaling based on screen size"""
    scale = ScalingManager.get_scale_factor()

    # Scale the default font
    import tkinter.font as tkfont
    default_font = tkfont.nametofont("TkDefaultFont")
    default_font.configure(size=ScalingManager.scale_font(10))

    text_font = tkfont.nametofont("TkTextFont")
    text_font.configure(size=ScalingManager.scale_font(10))

    fixed_font = tkfont.nametofont("TkFixedFont")
    fixed_font.configure(size=ScalingManager.scale_font(10))
