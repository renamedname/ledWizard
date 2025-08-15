import numpy as np  
from main import *  

class LEDGroup:
    def __init__(self, start, end, mode, screen_submode=None, brightness=DEFAULT_BRIGHTNESS,
                 contrast=DEFAULT_CONTRAST, intensity_threshold=DEFAULT_INTENSITY_THRESHOLD,
                 screen_allocation='group', static_color=DEFAULT_STATIC_COLOR,
                 speed=DEFAULT_SPEED, smoothness=DEFAULT_SMOOTHNESS,
                 twinkle_density=DEFAULT_TWINKLE_DENSITY, comet_tail=DEFAULT_COMET_TAIL,
                 sparkle_intensity=DEFAULT_SPARKLE_INTENSITY, saturation=DEFAULT_SATURATION,
                 meteor_frequency=DEFAULT_METEOR_FREQUENCY, fire_randomness=DEFAULT_FIRE_RANDOMNESS,
                 fire_smoothness=DEFAULT_FIRE_SMOOTHNESS, ripple_waves=DEFAULT_RIPPLE_WAVES,
                 color_palette=None, color_offset=0):

        self.start = start
        self.end = end
        self.mode = mode
        self.screen_submode = screen_submode
        self.brightness = brightness
        self.contrast = contrast
        self.intensity_threshold = intensity_threshold
        self.screen_allocation = screen_allocation
        self.static_color = static_color
        self.speed = speed
        self.smoothness = smoothness
        self.twinkle_density = twinkle_density
        self.comet_tail = comet_tail
        self.sparkle_intensity = sparkle_intensity
        self.saturation = saturation
        self.meteor_frequency = meteor_frequency
        self.fire_randomness = fire_randomness
        self.fire_smoothness = fire_smoothness
        self.ripple_waves = ripple_waves
        self.color_palette = color_palette if color_palette else []
        self.color_offset = color_offset