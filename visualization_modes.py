import numpy as np

from color_utils import *  
from main import * 

# Visualization mode functions
def colorful_mode(index, value, num_leds):
    # Colorful mode calculation
    r = int(value * (1 - index / num_leds))
    g = int(value * (index / num_leds if index < num_leds / 2 else 1 - index / num_leds))
    b = int(value * (index / num_leds))
    return [min(r, 255), min(g, 255), min(b, 255)]

def soft_mode(value):
    # Soft mode calculation
    r = int(value)
    g = int(value * 0.7)
    b = int(value * 0.2)
    return [min(r, 255), min(g, 255), min(b, 255)]

def energetic_mode(value):
    # Energetic mode calculation
    hue = (value / 255 * 360) % 360
    return hsv_to_rgb(hue, 1.0, 1.0)

def rainbow_mode(value, frame_count):
    # Rainbow mode calculation
    hue = (frame_count + value / 255 * 360) % 360
    return hsv_to_rgb(hue, 1.0, value / 255)

def wave_mode(index, value, num_leds, frame_count):
    # Wave mode calculation
    wave_pos = (frame_count % num_leds + index) % num_leds
    intensity = max(0, value * (1 - abs(wave_pos - num_leds / 2) / (num_leds / 2)))
    return hsv_to_rgb(200, 1.0, intensity / 255)

def pulse_mode(value):
    # Pulse mode calculation
    intensity = value / 255
    return hsv_to_rgb(30, 1.0, intensity)

def spectrum_mode(index, value, num_leds):
    # Spectrum mode calculation
    hue = (index / num_leds) * 360
    return hsv_to_rgb(hue, 1.0, value / 255)

def frequency_wave_mode(index, band_index, value, num_leds, frame_count, num_bands):
    # Frequency wave mode calculation
    hue = (band_index / num_bands) * 360
    wave_pos = (frame_count + index) % num_leds
    wave_width = num_leds / 10
    intensity = value * (0.5 + 0.5 * np.sin(np.pi * (wave_pos % num_leds) / wave_width))
    return hsv_to_rgb(hue, 1.0, intensity / 255)

def static_color_mode(color, brightness):
    # Static color mode
    return apply_brightness(color, brightness)

def ripple_mode(index, num_leds, frame_count, speed, ripple_waves, palette, offset):
    # Ripple mode calculation
    center = num_leds / 2
    distance = abs(index - center)
    intensity = 0
    for wave in range(ripple_waves):
        phase = ((frame_count * speed + wave * 60 / ripple_waves) % 60) / 60
        intensity += max(0, np.sin(2 * np.pi * (phase - distance / num_leds)) * 255)
    intensity = min(intensity, 255)
    if palette:
        color = get_color_from_palette(palette, offset, index, num_leds)
        return hsv_to_rgb(color[0], color[1], intensity / 255)
    return hsv_to_rgb(200, 1.0, intensity / 255)

def breathing_mode(index, num_leds, frame_count, speed, smoothness):
    # Breathing mode calculation
    intensity = (np.sin(frame_count * speed / 30) * 0.5 + 0.5) * 255
    intensity = intensity * smoothness + (1 - smoothness) * 255
    hue = (index / num_leds) * 360
    return hsv_to_rgb(hue, 1.0, intensity / 255)

def fire_mode(index, num_leds, frame_count, speed, randomness, smoothness, palette, offset):
    # Fire mode calculation
    flicker = np.random.uniform(0.5 - randomness / 2, 0.5 + randomness / 2) * 255 * speed
    base_hue = 0 + 30 * randomness * np.random.random()
    intensity = min(255, flicker * (1 - index / num_leds))
    intensity = intensity * smoothness + (1 - smoothness) * 255
    if palette:
        color = get_color_from_palette(palette, offset, index, num_leds)
        return hsv_to_rgb(color[0], color[1], intensity / 255)
    return hsv_to_rgb(base_hue, 1.0, intensity / 255)

def twinkle_mode(index, num_leds, frame_count, speed, smoothness, density):
    # Twinkle mode calculation
    if np.random.random() < density:
        intensity = (np.sin(frame_count * speed / 15) * 0.5 + 0.5) * 255
        intensity = intensity * smoothness + (1 - smoothness) * 255
        hue = np.random.uniform(0, 360)
        return hsv_to_rgb(hue, 1.0, intensity / 255)
    return [0, 0, 0]

def comet_mode(index, num_leds, frame_count, speed, smoothness, tail_length):
    # Comet mode calculation
    comet_pos = (frame_count * speed % num_leds)
    distance = abs(index - comet_pos)
    intensity = max(0, 255 * (1 - distance / max(tail_length, 1)))
    intensity = intensity * smoothness + (1 - smoothness) * 255
    return hsv_to_rgb(180, 1.0, intensity / 255)

def sparkle_mode(index, num_leds, frame_count, speed, smoothness, intensity):
    # Sparkle mode calculation
    if np.random.random() < 0.1 * speed:
        sparkle = 255 * intensity
        sparkle = sparkle * smoothness + (1 - smoothness) * 255
        hue = np.random.uniform(0, 360)
        return hsv_to_rgb(hue, 1.0, sparkle / 255)
    return [0, 0, 0]

def color_cycle_mode(index, num_leds, frame_count, speed, smoothness, saturation, palette, offset):
    # Color cycle mode calculation
    hue = (frame_count * speed + index * 360 / num_leds) % 360
    intensity = (np.sin(frame_count * speed / 30) * 0.5 + 0.5) * 255
    intensity = intensity * smoothness + (1 - smoothness) * 255
    if palette:
        color = get_color_from_palette(palette, offset, index, num_leds)
        return hsv_to_rgb(color[0], saturation, intensity / 255)
    return hsv_to_rgb(hue, saturation, intensity / 255)

def meteor_shower_mode(index, num_leds, frame_count, speed, smoothness, frequency):
    # Meteor shower mode calculation
    meteor_pos = (frame_count * speed % num_leds)
    if np.random.random() < frequency:
        distance = abs(index - meteor_pos)
        intensity = max(0, 255 * (1 - distance / 5)) * smoothness
        return hsv_to_rgb(240, 1.0, intensity / 255)
    return [0, 0, 0]