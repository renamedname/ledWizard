import numpy as np

from main import *  

# Color conversion functions
def rgb_to_hsv(r, g, b):
    # Convert RGB to HSV
    r, g, b = r / 255.0, g / 255.0, b / 255.0
    cmax = max(r, g, b)
    cmin = min(r, g, b)
    delta = cmax - cmin
    if delta == 0:
        h = 0
    elif cmax == r:
        h = 60 * (((g - b) / delta) % 6)
    elif cmax == g:
        h = 60 * ((b - r) / delta + 2)
    else:
        h = 60 * ((r - g) / delta + 4)
    s = 0 if cmax == 0 else delta / cmax
    v = cmax
    return h, s, v

def hsv_to_rgb(h, s, v):
    # Convert HSV to RGB
    h = h % 360
    c = v * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = v - c
    if h < 60:
        r, g, b = c, x, 0
    elif h < 120:
        r, g, b = x, c, 0
    elif h < 180:
        r, g, b = 0, c, x
    elif h < 240:
        r, g, b = 0, x, c
    elif h < 300:
        r, g, b = x, 0, c
    else:
        r, g, b = c, 0, x
    return [int((r + m) * 255), int((g + m) * 255), int((b + m) * 255)]

def enhance_color(r, g, b, contrast=1.0):
    # Enhance color contrast
    h, s, v = rgb_to_hsv(r, g, b)
    s = min(s * contrast * 3.5, 1.0)
    v = min(v * contrast, 1.0)
    return hsv_to_rgb(h, s, v)

def apply_brightness(rgb, brightness):
    # Apply brightness to RGB
    return [int(min(c * brightness, 255)) for c in rgb]

def apply_contrast_and_threshold(value, contrast, intensity_threshold):
    # Apply contrast and threshold to value
    if value < intensity_threshold * 255:
        return 0
    value = (value - 127.5) * contrast + 127.5
    return np.clip(value, 0, 255)

def get_color_from_palette(palette, offset, index, num_leds):
    # Get color from palette
    if not palette:
        return None
    palette_size = len(palette)
    hue = (index / num_leds * 360 + offset) % 360
    idx = int((hue / 360) * palette_size) % palette_size
    return palette[idx]