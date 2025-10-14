import cv2
import pyaudio
import numpy as np
import serial
import serial.tools.list_ports
import time
import mss
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, colorchooser
import threading
from queue import Queue
from scipy.cluster.vq import kmeans
import json
import os
import struct
import uuid


from led_group import *
from color_utils import *
from visualization_modes import *

import pyaudio

# Configuration constants
CHUNK = 1024
FORMAT = pyaudio.paInt16
DEFAULT_CHANNELS = 2
RATE = 44100
NUM_LEDS = 70
NOISE_THRESHOLD = 50
GAIN = 1.1
MAX_QUEUE_SIZE = 1
SMOOTHING_FRAMES = 4
DEFAULT_BRIGHTNESS = 1.0
DEFAULT_CONTRAST = 1.0
DEFAULT_INTENSITY_THRESHOLD = 0.0
DEFAULT_STATIC_COLOR = [255, 255, 255]
DEFAULT_SPEED = 1.0
DEFAULT_SMOOTHNESS = 0.5
DEFAULT_TWINKLE_DENSITY = 0.2
DEFAULT_COMET_TAIL = 5
DEFAULT_SPARKLE_INTENSITY = 0.7
DEFAULT_SATURATION = 1.0
DEFAULT_METEOR_FREQUENCY = 0.3
DEFAULT_FIRE_RANDOMNESS = 0.5
DEFAULT_FIRE_SMOOTHNESS = 0.5
DEFAULT_RIPPLE_WAVES = 1
STOP_MARKER = 999
START_MARKER = 0xAAAAAAAA

# Main GUI class
class LEDControllerGUI:
    def __init__(self, root):
        # Initialize root window
        self.root = root
        self.root.title("LED Controller")
        self.num_leds = NUM_LEDS
        self.groups = []  # List to hold LED groups
        self.selection_start = None
        self.running = False
        self.led_data = [0] * (NUM_LEDS * 3)
        self.data_lock = threading.Lock()
        self.group_queues = []
        self.last_valid_data = {}
        self.ser = None
        self.stream_in = None
        self.stream_out = None
        self.p = None
        self.device_info = {}
        self.out_device_info = {}
        self.use_input = True
        self.audio_in_queue = Queue(maxsize=10)
        self.audio_out_queue = Queue(maxsize=10)
        self.static_color = DEFAULT_STATIC_COLOR
        self.editing_group_index = None
        
        # Initialize screen capture
        try:
            self.sct = mss.mss()
            self.monitor = self.sct.monitors[1]
            self.sct.close()
        except Exception as e:
            self.update_status(f"MSS initialization error: {e}")
            self.monitor = {"width": 1920, "height": 1080}
        
        # Mode names dictionary
        self.mode_names = {
            '1': 'Colorful', '2': 'Soft', '3': 'Energetic', '4': 'Monochrome',
            '5': 'Rainbow', '6': 'Wave', '7': 'Pulse', '8': 'Spectrum',
            '9': 'Screen', '10': 'Frequency Wave', '11': 'Static Color',
            '12': 'Ripple', '13': 'Breathing', '14': 'Fire',
            '15': 'Twinkle', '16': 'Comet', '17': 'Sparkle',
            '18': 'Color Cycle', '19': 'Meteor Shower'
        }
        
        # Main frame for GUI elements
        main_frame = ttk.Frame(root)
        main_frame.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        
        # LED selection bar
        ttk.Label(main_frame, text="Select LED range:").pack(anchor=tk.W)
        led_frame = ttk.Frame(main_frame)
        led_frame.pack(pady=5, fill=tk.X)
        ttk.Label(led_frame, text="Number of LEDs:").pack(side=tk.LEFT)
        self.num_leds_var = tk.IntVar(value=NUM_LEDS)
        self.num_leds_entry = ttk.Entry(led_frame, textvariable=self.num_leds_var, width=5)
        self.num_leds_entry.pack(side=tk.LEFT)
        ttk.Button(led_frame, text="Set", command=self.update_num_leds).pack(side=tk.LEFT, padx=5)

        # Create a dedicated frame for the canvas
        self.canvas_frame = ttk.Frame(main_frame)
        self.canvas_frame.pack(pady=5, fill=tk.X)
        self.create_led_canvas()




        
        # Control panel
        control_frame = ttk.Frame(main_frame)
        control_frame.pack(pady=10, fill=tk.X)
        
        ttk.Label(control_frame, text="COM Port:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.com_var = tk.StringVar()
        self.com_ports = self.get_com_ports()
        self.com_menu = ttk.Combobox(control_frame, textvariable=self.com_var,
                                    values=self.com_ports if self.com_ports else ["None"],
                                    state='readonly', width=15)
        self.com_menu.grid(row=0, column=1, padx=5, pady=2)
        self.com_menu.bind('<<ComboboxSelected>>', self.connect_arduino)
        self.com_menu.set(self.com_ports[0] if self.com_ports else "None")
        self.com_menu.configure(postcommand=self.update_com_ports)
        
        self.arduino_status = tk.Label(control_frame, text="Disconnected", fg="red")
        self.arduino_status.grid(row=0, column=2, padx=5, pady=2)
        
        ttk.Label(control_frame, text="Audio Input:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.audio_in_var = tk.StringVar()
        self.audio_in_devices, self.in_device_indices, self.device_info = self.get_audio_devices(input=True)
        self.audio_in_menu = ttk.Combobox(control_frame, textvariable=self.audio_in_var,
                                         values=self.audio_in_devices if self.audio_in_devices else ["None"],
                                         state='readonly', width=30)
        self.audio_in_menu.grid(row=1, column=1, columnspan=2, padx=5, pady=2, sticky=tk.W)
        self.audio_in_menu.bind('<<ComboboxSelected>>', self.select_audio_device)
        self.audio_in_menu.set(self.audio_in_devices[0] if self.audio_in_devices else "None")
        
        self.use_input_var = tk.BooleanVar(value=True)
        self.use_input_check = ttk.Checkbutton(control_frame, text="Use Input",
                                              variable=self.use_input_var, command=self.toggle_input)
        self.use_input_check.grid(row=1, column=3, padx=5, pady=2)
        
        ttk.Label(control_frame, text="Audio Output:").grid(row=2, column=0, padx=5, pady=2, sticky=tk.W)
        self.audio_out_var = tk.StringVar(value="None")
        self.audio_out_devices, self.out_device_indices, self.out_device_info = self.get_audio_devices(input=False)
        self.audio_out_menu = ttk.Combobox(control_frame, textvariable=self.audio_out_var,
                                          values=["None"] + self.audio_out_devices,
                                          state='readonly', width=30)
        self.audio_out_menu.grid(row=2, column=1, columnspan=2, padx=5, pady=2, sticky=tk.W)
        self.audio_out_menu.bind('<<ComboboxSelected>>', self.select_audio_output)
        self.audio_out_menu.set("None")
        
        ttk.Label(control_frame, text="Channels:").grid(row=2, column=3, padx=5, pady=2, sticky=tk.W)
        self.channel_var = tk.StringVar(value=str(DEFAULT_CHANNELS))
        self.channel_menu = ttk.Combobox(control_frame, textvariable=self.channel_var,
                                        values=['1', '2'], state='readonly', width=5)
        self.channel_menu.grid(row=2, column=4, padx=5, pady=2)
        self.channel_menu.bind('<<ComboboxSelected>>', self.select_audio_device)
        
        # Mode and settings
        settings_frame = ttk.LabelFrame(main_frame, text="Mode Settings")
        settings_frame.pack(pady=10, fill=tk.X)
        
        ttk.Label(settings_frame, text="Mode:").grid(row=0, column=0, padx=5, pady=5, sticky=tk.W)
        self.mode_var = tk.StringVar(value='5')
        self.mode_menu = ttk.Combobox(settings_frame, textvariable=self.mode_var,
                                     values=list(self.mode_names.values()),
                                     state='readonly', width=20)
        self.mode_menu.grid(row=0, column=1, padx=5, pady=5)
        self.mode_menu.bind('<<ComboboxSelected>>', self.update_mode_settings)
        self.mode_menu.set('Rainbow')
        
        self.settings_container = ttk.Frame(settings_frame)
        self.settings_container.grid(row=1, column=0, columnspan=6, padx=5, pady=5, sticky=tk.W)
        
        # Common settings
        self.common_settings = {}
        self.common_settings['brightness'] = {'label': ttk.Label(self.settings_container, text="Brightness:"),
                                             'scale': ttk.Scale(self.settings_container, from_=0.1, to=1.0, orient=tk.HORIZONTAL),
                                             'var': tk.DoubleVar(value=DEFAULT_BRIGHTNESS)}
        self.common_settings['contrast'] = {'label': ttk.Label(self.settings_container, text="Contrast:"),
                                           'scale': ttk.Scale(self.settings_container, from_=0.5, to=2.0, orient=tk.HORIZONTAL),
                                           'var': tk.DoubleVar(value=DEFAULT_CONTRAST)}
        self.common_settings['intensity_threshold'] = {'label': ttk.Label(self.settings_container, text="Intensity Threshold:"),
                                                      'scale': ttk.Scale(self.settings_container, from_=0.0, to=0.5, orient=tk.HORIZONTAL),
                                                      'var': tk.DoubleVar(value=DEFAULT_INTENSITY_THRESHOLD)}
        
        # Specific settings
        self.specific_settings = {}
        self.specific_settings['screen_submode'] = {'label': ttk.Label(self.settings_container, text="Screen Mode:"),
                                                   'menu': ttk.Combobox(self.settings_container,
                                                                       values=['Full Screen', 'Dominant Color', 'Gradient', 'Edges'],
                                                                       state='readonly', width=15),
                                                   'var': tk.StringVar(value='1')}
        self.specific_settings['screen_allocation'] = {'label': ttk.Label(self.settings_container, text="Allocation:"),
                                                      'menu': ttk.Combobox(self.settings_container,
                                                                          values=['All LEDs', 'Group Only', 'Linked Groups'],
                                                                          state='readonly', width=15),
                                                      'var': tk.StringVar(value='group')}
        self.specific_settings['static_color'] = {'label': ttk.Label(self.settings_container, text="Color:"),
                                                 'button': ttk.Button(self.settings_container, text="Choose Color", command=self.choose_color),
                                                 'display': tk.Label(self.settings_container, width=5, bg=f'#{DEFAULT_STATIC_COLOR[0]:02x}{DEFAULT_STATIC_COLOR[1]:02x}{DEFAULT_STATIC_COLOR[2]:02x}')}
        self.specific_settings['speed'] = {'label': ttk.Label(self.settings_container, text="Speed:"),
                                          'scale': ttk.Scale(self.settings_container, from_=0.1, to=2.0, orient=tk.HORIZONTAL),
                                          'var': tk.DoubleVar(value=DEFAULT_SPEED)}
        self.specific_settings['smoothness'] = {'label': ttk.Label(self.settings_container, text="Smoothness:"),
                                               'scale': ttk.Scale(self.settings_container, from_=0.1, to=3.0, orient=tk.HORIZONTAL),
                                               'var': tk.DoubleVar(value=DEFAULT_SMOOTHNESS)}
        self.specific_settings['twinkle_density'] = {'label': ttk.Label(self.settings_container, text="Twinkle Density:"),
                                                    'scale': ttk.Scale(self.settings_container, from_=0.1, to=0.5, orient=tk.HORIZONTAL),
                                                    'var': tk.DoubleVar(value=DEFAULT_TWINKLE_DENSITY)}
        self.specific_settings['comet_tail'] = {'label': ttk.Label(self.settings_container, text="Comet Tail:"),
                                               'scale': ttk.Scale(self.settings_container, from_=2, to=10, orient=tk.HORIZONTAL),
                                               'var': tk.DoubleVar(value=DEFAULT_COMET_TAIL)}
        self.specific_settings['sparkle_intensity'] = {'label': ttk.Label(self.settings_container, text="Sparkle Intensity:"),
                                                      'scale': ttk.Scale(self.settings_container, from_=0.1, to=1.0, orient=tk.HORIZONTAL),
                                                      'var': tk.DoubleVar(value=DEFAULT_SPARKLE_INTENSITY)}
        self.specific_settings['saturation'] = {'label': ttk.Label(self.settings_container, text="Saturation:"),
                                               'scale': ttk.Scale(self.settings_container, from_=0.1, to=1.0, orient=tk.HORIZONTAL),
                                               'var': tk.DoubleVar(value=DEFAULT_SATURATION)}
        self.specific_settings['meteor_frequency'] = {'label': ttk.Label(self.settings_container, text="Meteor Frequency:"),
                                                    'scale': ttk.Scale(self.settings_container, from_=0.1, to=0.5, orient=tk.HORIZONTAL),
                                                    'var': tk.DoubleVar(value=DEFAULT_METEOR_FREQUENCY)}
        self.specific_settings['fire_randomness'] = {'label': ttk.Label(self.settings_container, text="Fire Randomness:"),
                                                    'scale': ttk.Scale(self.settings_container, from_=0.1, to=1.0, orient=tk.HORIZONTAL),
                                                    'var': tk.DoubleVar(value=DEFAULT_FIRE_RANDOMNESS)}
        self.specific_settings['fire_smoothness'] = {'label': ttk.Label(self.settings_container, text="Fire Smoothness:"),
                                                    'scale': ttk.Scale(self.settings_container, from_=0.1, to=3.0, orient=tk.HORIZONTAL),
                                                    'var': tk.DoubleVar(value=DEFAULT_FIRE_SMOOTHNESS)}
        self.specific_settings['ripple_waves'] = {'label': ttk.Label(self.settings_container, text="Ripple Waves:"),
                                                 'scale': ttk.Scale(self.settings_container, from_=1, to=5, orient=tk.HORIZONTAL),
                                                 'var': tk.DoubleVar(value=DEFAULT_RIPPLE_WAVES)}
        self.specific_settings['color_palette'] = {'label': ttk.Label(self.settings_container, text="Color Palette:"),
                                                  'button': ttk.Button(self.settings_container, text="Choose Palette", command=self.choose_palette)}
        self.specific_settings['color_offset'] = {'label': ttk.Label(self.settings_container, text="Color Offset:"),
                                                 'scale': ttk.Scale(self.settings_container, from_=0, to=360, orient=tk.HORIZONTAL),
                                                 'var': tk.DoubleVar(value=0)}
        
        # Control buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=5)
        ttk.Button(button_frame, text="Start", command=self.start_visualization).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Stop", command=self.stop_visualization).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Apply", command=self.apply_mode).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Save", command=self.save_config).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Load", command=self.load_config).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(main_frame, text="LED Groups:").pack(anchor=tk.W)
        self.group_listbox = tk.Listbox(main_frame, width=80, height=5)
        self.group_listbox.pack(pady=5, fill=tk.X)
        self.group_listbox.bind('<<ListboxSelect>>', self.load_group_settings)
        ttk.Button(main_frame, text="Delete Group", command=self.delete_group).pack()
        
        self.status_var = tk.StringVar(value="Ready")
        self.status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        
        self.auto_select_com_port()
        self.connect_arduino()
        self.select_audio_device()
        self.select_audio_output()
        self.update_mode_settings()
        

    def update_num_leds(self):
        try:
            new_num = int(self.num_leds_var.get())
            if new_num < 1 or new_num > 300:
                messagebox.showerror("Error", "Number of LEDs must be between 1 and 300.")
                return
            self.num_leds = new_num
            self.create_led_canvas() 
            self.update_status(f"Number of LEDs set to {new_num}")
        except Exception as e:
            messagebox.showerror("Error", f"Invalid number: {e}")

    def create_led_canvas(self):
        # Remove old canvas if exists
        for widget in self.canvas_frame.winfo_children():
            widget.destroy()
        self.canvas = tk.Canvas(self.canvas_frame, width=600, height=50, bg='white')
        self.canvas.pack(fill=tk.X)
        self.led_rects = []
        for i in range(self.num_leds):
            x = 10 + i * (580 / self.num_leds)
            rect = self.canvas.create_rectangle(x, 10, x + 5, 40, fill='gray')
            self.led_rects.append(rect)
        self.canvas.bind("<Button-1>", self.start_selection)
        self.canvas.bind("<B1-Motion>", self.update_selection)
        self.canvas.bind("<ButtonRelease-1>", self.end_selection)




    
    def update_com_ports(self):
        # Function for update_com_ports
        self.com_ports = self.get_com_ports()
        self.com_menu['values'] = self.com_ports if self.com_ports else ["None"]
        if not self.com_var.get() in self.com_ports:
            self.com_menu.set(self.com_ports[0] if self.com_ports else "None")

    
    def auto_select_com_port(self):
        # Function for auto_select_com_port
        ports = serial.tools.list_ports.comports()
        arduino_port = None
        arduino_ids = [
            ('2341', '0043'), ('2341', '0001'), ('0403', '6001'), ('1A86', '7523'),
        ]
        for port in ports:
            if port.vid is not None and port.pid is not None:
                vid_pid = (f'{port.vid:04X}', f'{port.pid:04X}')
                if vid_pid in arduino_ids:
                    arduino_port = port.device
                    break
                elif 'Arduino' in port.description or 'CH340' in port.description or 'CH341' in port.description:
                    arduino_port = port.device
                    break
        if arduino_port:
            self.com_var.set(arduino_port)
            self.update_status(f"Automatically selected port: {arduino_port}")
        else:
            self.com_var.set("None")
            self.update_status("Arduino not found")

    # Function for get_com_ports
    def get_com_ports(self):
        ports = serial.tools.list_ports.comports()
        return [port.device for port in ports] or ["None"]

    # Function for get_audio_devices
    def get_audio_devices(self, input=True):
        p = pyaudio.PyAudio()
        devices = []
        indices = []
        info = {}
        for i in range(p.get_device_count()):
            dev = p.get_device_info_by_index(i)
            if (input and dev['maxInputChannels'] > 0) or (not input and dev['maxOutputChannels'] > 0):
                devices.append(f"{dev['name']} (Channels: {dev['maxInputChannels' if input else 'maxOutputChannels']}, Rate: {int(dev['defaultSampleRate'])})")
                indices.append(i)
                info[i] = {
                    'maxChannels': dev['maxInputChannels' if input else 'maxOutputChannels'],
                    'defaultSampleRate': dev['defaultSampleRate']
                }
        p.terminate()
        return devices, indices, info

    # Function for connect_arduino
    def connect_arduino(self, *args):
        if self.ser:
            try:
                self.ser.close()
            except:
                pass
        com_port = self.com_var.get()
        if com_port == "None":
            self.arduino_status.config(text="Disconnected", fg="red")
            self.update_status("Port not selected")
            return
        try:
            self.ser = serial.Serial(com_port, 115200, timeout=1)
            time.sleep(1)
            self.ser.reset_input_buffer()
            self.ser.reset_output_buffer()
            self.arduino_status.config(text="Connected", fg="green")
            self.update_status(f"Connected to {com_port}")
        except Exception as e:
            self.arduino_status.config(text="Disconnected", fg="red")
            self.update_status(f"Connection error to {com_port}: {e}")
            messagebox.showerror("Error", f"Failed to connect to {com_port}: {e}")

    # Function for select_audio_device
    def select_audio_device(self, *args):
        if self.stream_in:
            try:
                self.stream_in.stop_stream()
                self.stream_in.close()
            except:
                pass
        if self.p:
            try:
                self.p.terminate()
            except:
                pass
        self.p = pyaudio.PyAudio()
        device_name = self.audio_in_var.get()
        if device_name == "None" or not self.use_input_var.get():
            self.stream_in = None
            self.use_input = False
            self.update_status("Audio input disabled")
            return
        
        self.use_input = True
        device_index = self.in_device_indices[self.audio_in_devices.index(device_name)] if device_name in self.audio_in_devices else 0
        channels = int(self.channel_var.get())
        device_info = self.device_info.get(device_index, {})
        max_channels = device_info.get('maxChannels', 2)
        
        if channels > max_channels:
            channels = max_channels
            self.channel_var.set(str(channels))
            self.update_status(f"Set {channels} channel(s) for {device_name}")
        
        try:
            self.stream_in = self.p.open(
                format=FORMAT,
                channels=channels,
                rate=RATE,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=CHUNK
            )
            self.update_status(f"Audio input: {device_name} ({channels} channel(s))")
        except Exception as e:
            self.update_status(f"Audio input error: {e}")
            messagebox.showerror("Error", f"Failed to open audio input: {e}")
            try:
                default_index = self.p.get_default_input_device_info()['index']
                channels = min(channels, self.device_info.get(default_index, {}).get('maxChannels', 2))
                self.stream_in = self.p.open(
                    format=FORMAT,
                    channels=channels,
                    rate=RATE,
                    input=True,
                    input_device_index=default_index,
                    frames_per_buffer=CHUNK
                )
                self.audio_in_var.set(self.audio_in_devices[self.in_device_indices.index(default_index)])
                self.channel_var.set(str(channels))
                self.update_status(f"Switched to default device: {self.audio_in_var.get()} ({channels} channel(s))")
            except Exception as e:
                self.stream_in = None
                self.use_input = False
                self.update_status(f"Switching error: {e}")
                messagebox.showerror("Error", f"Failed to open default device: {e}")

    # Function for select_audio_output
    def select_audio_output(self, *args):
        if self.stream_out:
            try:
                self.stream_out.stop_stream()
                self.stream_out.close()
            except:
                pass
        if self.audio_out_var.get() == "None":
            self.stream_out = None
            self.update_status("Audio output not selected")
            return
        
        device_name = self.audio_out_var.get()
        device_index = self.out_device_indices[self.audio_out_devices.index(device_name)] if device_name in self.audio_out_devices else 0
        channels = int(self.channel_var.get())
        device_info = self.out_device_info.get(device_index, {})
        max_channels = device_info.get('maxChannels', 2)
        
        if channels > max_channels:
            channels = max_channels
            self.channel_var.set(str(channels))
            self.update_status(f"Set {channels} channel(s) for output {device_name}")
        
        try:
            self.stream_out = self.p.open(
                format=FORMAT,
                channels=channels,
                rate=RATE,
                output=True,
                output_device_index=device_index,
                frames_per_buffer=CHUNK
            )
            self.update_status(f"Audio output: {device_name} ({channels} channel(s))")
        except Exception as e:
            self.stream_out = None
            self.update_status(f"Audio output error: {e}")
            messagebox.showerror("Error", f"Failed to open audio output: {e}")

    # Function for toggle_input
    def toggle_input(self):
        if not self.use_input_var.get():
            if self.stream_in:
                try:
                    self.stream_in.stop_stream()
                    self.stream_in.close()
                    self.stream_in = None
                except:
                    pass
            self.use_input = False
            self.update_status("Audio input disabled")
        else:
            self.use_input = True
            self.select_audio_device()

    # Function for choose_color
    def choose_color(self):
        color = colorchooser.askcolor(title="Choose Color")[1]
        if color:
            r, g, b = tuple(int(color.lstrip('#')[i:i+2], 16) for i in (0, 2, 4))
            self.static_color = [r, g, b]
            self.specific_settings['static_color']['display'].config(bg=color)
            self.update_status(f"Selected color: RGB({r}, {g}, {b})")

    # Function for choose_palette
    def choose_palette(self):
        palette = []
        while True:
            color = colorchooser.askcolor(title="Choose color for palette (or OK to finish)")[1]
            if not color:
                break
            r, g, b = tuple(int(color.lstrip('#')[i:i+2], 16) for i in (0, 2, 4))
            h, s, v = rgb_to_hsv(r, g, b)
            palette.append((h, s, v))
        if palette:
            self.current_palette = palette
            self.update_status(f"Selected palette with {len(palette)} colors")
        else:
            self.current_palette = []
            self.update_status("Palette reset")

    # Function for update_status
    def update_status(self, message):
        self.status_var.set(message)

    # Function for start_selection
    def start_selection(self, event):
        self.selection_start = self.canvas.canvasx(event.x)
        self.canvas.delete("selection")
        
    # Function for update_selection
    def update_selection(self, event):
        self.canvas.delete("selection")
        x_end = self.canvas.canvasx(event.x)
        self.canvas.create_rectangle(self.selection_start, 10, x_end, 40,
                                  outline='blue', tags="selection")
        
    # Function for end_selection
    def end_selection(self, event):
        x_end = self.canvas.canvasx(event.x)
        led_width = 580 / self.num_leds
        start_led = max(0, min(self.num_leds - 1, int((min(self.selection_start, x_end) - 10) / led_width)))
        end_led = max(0, min(self.num_leds - 1, int((max(self.selection_start, x_end) - 10) / led_width)))
        if start_led <= end_led:
            self.highlight_leds(start_led, end_led)
            self.current_selection = (start_led, end_led)
        else:
            self.canvas.delete("selection")
        
    # Function for highlight_leds
    def highlight_leds(self, start, end):
        for i in range(self.num_leds):
            color = 'blue' if start <= i <= end else 'gray'
            self.canvas.itemconfig(self.led_rects[i], fill=color)

    # Function for update_mode_settings
    def update_mode_settings(self, *args):
        for widget in self.settings_container.winfo_children():
            widget.grid_remove()
        
        mode_name = self.mode_var.get()
        mode_key = [k for k, v in self.mode_names.items() if v == mode_name][0]
        
        row = 0
        for key, setting in self.common_settings.items():
            if mode_key in ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11']:
                setting['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                setting['scale'].config(variable=setting['var'])
                setting['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                row += 1
            if mode_key in ['1', '2', '3', '4', '5', '6', '7', '8', '10']:
                if key == 'intensity_threshold':
                    setting['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                    setting['scale'].config(variable=setting['var'])
                    setting['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                    row += 1
        
        if mode_key == '9':
            self.specific_settings['screen_submode']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
            self.specific_settings['screen_submode']['menu'].config(textvariable=self.specific_settings['screen_submode']['var'])
            self.specific_settings['screen_submode']['menu'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
            row += 1
            self.specific_settings['screen_allocation']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
            self.specific_settings['screen_allocation']['menu'].config(textvariable=self.specific_settings['screen_allocation']['var'])
            self.specific_settings['screen_allocation']['menu'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
        elif mode_key == '11':
            self.specific_settings['static_color']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
            self.specific_settings['static_color']['button'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
            self.specific_settings['static_color']['display'].grid(row=row, column=2, padx=5, pady=2)
        elif mode_key in ['12', '13', '14', '15', '16', '17', '18', '19']:
            self.specific_settings['speed']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
            self.specific_settings['speed']['scale'].config(variable=self.specific_settings['speed']['var'])
            self.specific_settings['speed']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
            row += 1
            if mode_key in ['13', '15', '16', '17', '18', '19']:
                self.specific_settings['smoothness']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['smoothness']['scale'].config(variable=self.specific_settings['smoothness']['var'])
                self.specific_settings['smoothness']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                row += 1
            if mode_key == '12':
                self.specific_settings['ripple_waves']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['ripple_waves']['scale'].config(variable=self.specific_settings['ripple_waves']['var'])
                self.specific_settings['ripple_waves']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                row += 1
                self.specific_settings['color_palette']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['color_palette']['button'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                row += 1
                self.specific_settings['color_offset']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['color_offset']['scale'].config(variable=self.specific_settings['color_offset']['var'])
                self.specific_settings['color_offset']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
            elif mode_key == '14':
                self.specific_settings['fire_randomness']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['fire_randomness']['scale'].config(variable=self.specific_settings['fire_randomness']['var'])
                self.specific_settings['fire_randomness']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                row += 1
                self.specific_settings['fire_smoothness']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['fire_smoothness']['scale'].config(variable=self.specific_settings['fire_smoothness']['var'])
                self.specific_settings['fire_smoothness']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                row += 1
                self.specific_settings['color_palette']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['color_palette']['button'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                row += 1
                self.specific_settings['color_offset']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['color_offset']['scale'].config(variable=self.specific_settings['color_offset']['var'])
                self.specific_settings['color_offset']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
            elif mode_key == '15':
                self.specific_settings['twinkle_density']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['twinkle_density']['scale'].config(variable=self.specific_settings['twinkle_density']['var'])
                self.specific_settings['twinkle_density']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
            elif mode_key == '16':
                self.specific_settings['comet_tail']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['comet_tail']['scale'].config(variable=self.specific_settings['comet_tail']['var'])
                self.specific_settings['comet_tail']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
            elif mode_key == '17':
                self.specific_settings['sparkle_intensity']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['sparkle_intensity']['scale'].config(variable=self.specific_settings['sparkle_intensity']['var'])
                self.specific_settings['sparkle_intensity']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
            elif mode_key == '18':
                self.specific_settings['saturation']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['saturation']['scale'].config(variable=self.specific_settings['saturation']['var'])
                self.specific_settings['saturation']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                row += 1
                self.specific_settings['color_palette']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['color_palette']['button'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
                row += 1
                self.specific_settings['color_offset']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['color_offset']['scale'].config(variable=self.specific_settings['color_offset']['var'])
                self.specific_settings['color_offset']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)
            elif mode_key == '19':
                self.specific_settings['meteor_frequency']['label'].grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
                self.specific_settings['meteor_frequency']['scale'].config(variable=self.specific_settings['meteor_frequency']['var'])
                self.specific_settings['meteor_frequency']['scale'].grid(row=row, column=1, padx=5, pady=2, sticky=tk.W)

    # Function for apply_mode
    def apply_mode(self):
        if not hasattr(self, 'current_selection'):
            messagebox.showwarning("Warning", "Select LED range!")
            self.update_status("Range not selected")
            return
            
        start, end = self.current_selection
        mode_name = self.mode_var.get()
        mode = [k for k, v in self.mode_names.items() if v == mode_name][0]
        screen_submode = self.specific_settings['screen_submode']['var'].get() if mode == '9' else None
        brightness = self.common_settings['brightness']['var'].get()
        contrast = self.common_settings['contrast']['var'].get()
        intensity_threshold = self.common_settings['intensity_threshold']['var'].get()
        screen_allocation = self.specific_settings['screen_allocation']['var'].get() if mode == '9' else 'group'
        static_color = self.static_color if mode == '11' else DEFAULT_STATIC_COLOR
        speed = self.specific_settings['speed']['var'].get()
        smoothness = self.specific_settings['smoothness']['var'].get()
        twinkle_density = self.specific_settings['twinkle_density']['var'].get()
        comet_tail = self.specific_settings['comet_tail']['var'].get()
        sparkle_intensity = self.specific_settings['sparkle_intensity']['var'].get()
        saturation = self.specific_settings['saturation']['var'].get()
        meteor_frequency = self.specific_settings['meteor_frequency']['var'].get()
        fire_randomness = self.specific_settings['fire_randomness']['var'].get()
        fire_smoothness = self.specific_settings['fire_smoothness']['var'].get()
        ripple_waves = int(self.specific_settings['ripple_waves']['var'].get())
        color_palette = getattr(self, 'current_palette', [])
        color_offset = self.specific_settings['color_offset']['var'].get()
        
        if self.editing_group_index is not None:
            self.groups[self.editing_group_index] = LEDGroup(
                start, end, mode, screen_submode, brightness, contrast,
                intensity_threshold, screen_allocation, static_color,
                speed, smoothness, twinkle_density, comet_tail,
                sparkle_intensity, saturation, meteor_frequency,
                fire_randomness, fire_smoothness, ripple_waves,
                color_palette, color_offset
            )
            self.editing_group_index = None
        else:
            self.groups = [g for g in self.groups if g.end < start or g.start > end]
            self.groups.append(LEDGroup(
                start, end, mode, screen_submode, brightness, contrast,
                intensity_threshold, screen_allocation, static_color,
                speed, smoothness, twinkle_density, comet_tail,
                sparkle_intensity, saturation, meteor_frequency,
                fire_randomness, fire_smoothness, ripple_waves,
                color_palette, color_offset
            ))
        
        self.update_group_listbox()
        self.update_status(f"Applied mode {mode_name} for LEDs {start}-{end}")

    # Function for update_group_listbox
    def update_group_listbox(self):
        self.group_listbox.delete(0, tk.END)
        for g in self.groups:
            mode_name = self.mode_names[g.mode]
            extra = ""
            if g.mode == '9':
                submode_names = ['Full Screen', 'Dominant Color', 'Gradient', 'Edges']
                allocation_names = {'all': 'All LEDs', 'group': 'Group Only', 'linked': 'Linked Groups'}
                extra = f" ({submode_names[int(g.screen_submode)-1]}, {allocation_names[g.screen_allocation]})"
            elif g.mode == '11':
                extra = f" (RGB{g.static_color})"
            elif g.mode == '12':
                extra = f" (Waves: {g.ripple_waves})"
            elif g.mode == '14':
                extra = f" (Randomness: {g.fire_randomness:.2f}, Smoothness: {g.fire_smoothness:.2f})"
            elif g.mode == '15':
                extra = f" (Density: {g.twinkle_density:.2f})"
            elif g.mode == '16':
                extra = f" (Tail: {g.comet_tail:.1f})"
            elif g.mode == '17':
                extra = f" (Intensity: {g.sparkle_intensity:.2f})"
            elif g.mode == '18':
                extra = f" (Saturation: {g.saturation:.2f})"
            elif g.mode == '19':
                extra = f" (Frequency: {g.meteor_frequency:.2f})"
            palette_info = f" (Palette: {len(g.color_palette)} colors)" if g.color_palette else ""
            self.group_listbox.insert(tk.END, f"LEDs {g.start}-{g.end}: {mode_name}{extra} (Brightness: {g.brightness:.2f}, Speed: {g.speed:.2f})")

    # Function for load_group_settings
    def load_group_settings(self, event):
        selection = self.group_listbox.curselection()
        if selection:
            index = selection[0]
            group = self.groups[index]
            self.editing_group_index = index
            self.current_selection = (group.start, group.end)
            self.highlight_leds(group.start, group.end)
            
            self.mode_var.set(self.mode_names[group.mode])
            self.common_settings['brightness']['var'].set(group.brightness)
            self.common_settings['contrast']['var'].set(group.contrast)
            self.common_settings['intensity_threshold']['var'].set(group.intensity_threshold)
            if group.mode == '9':
                self.specific_settings['screen_submode']['var'].set(group.screen_submode)
                self.specific_settings['screen_allocation']['var'].set(group.screen_allocation)
            if group.mode == '11':
                self.static_color = group.static_color
                color = f'#{group.static_color[0]:02x}{group.static_color[1]:02x}{group.static_color[2]:02x}'
                self.specific_settings['static_color']['display'].config(bg=color)
            self.specific_settings['speed']['var'].set(group.speed)
            self.specific_settings['smoothness']['var'].set(group.smoothness)
            self.specific_settings['twinkle_density']['var'].set(group.twinkle_density)
            self.specific_settings['comet_tail']['var'].set(group.comet_tail)
            self.specific_settings['sparkle_intensity']['var'].set(group.sparkle_intensity)
            self.specific_settings['saturation']['var'].set(group.saturation)
            self.specific_settings['meteor_frequency']['var'].set(group.meteor_frequency)
            self.specific_settings['fire_randomness']['var'].set(group.fire_randomness)
            self.specific_settings['fire_smoothness']['var'].set(group.fire_smoothness)
            self.specific_settings['ripple_waves']['var'].set(group.ripple_waves)
            self.current_palette = group.color_palette
            self.specific_settings['color_offset']['var'].set(group.color_offset)
            
            self.update_mode_settings()
            self.update_status(f"Loaded group settings {index + 1}")

    # Function for save_config
    def save_config(self):
        config = [{
            'start': g.start,
            'end': g.end,
            'mode': g.mode,
            'screen_submode': g.screen_submode,
            'brightness': g.brightness,
            'contrast': g.contrast,
            'intensity_threshold': g.intensity_threshold,
            'screen_allocation': g.screen_allocation,
            'static_color': g.static_color,
            'speed': g.speed,
            'smoothness': g.smoothness,
            'twinkle_density': g.twinkle_density,
            'comet_tail': g.comet_tail,
            'sparkle_intensity': g.sparkle_intensity,
            'saturation': g.saturation,
            'meteor_frequency': g.meteor_frequency,
            'fire_randomness': g.fire_randomness,
            'fire_smoothness': g.fire_smoothness,
            'ripple_waves': g.ripple_waves,
            'color_palette': g.color_palette,
            'color_offset': g.color_offset
        } for g in self.groups]
        file_path = filedialog.asksaveasfilename(defaultextension=".json",
                                               filetypes=[("JSON files", "*.json")])
        if file_path:
            try:
                with open(file_path, 'w') as f:
                    json.dump(config, f, indent=2)
                self.update_status(f"Configuration saved to {file_path}")
            except Exception as e:
                self.update_status(f"Save error: {e}")
                messagebox.showerror("Error", f"Failed to save configuration: {e}")

    # Function for load_config
    def load_config(self):
        file_path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if file_path:
            try:
                with open(file_path, 'r') as f:
                    config = json.load(f)
                self.groups = []
                for g in config:
                    self.groups.append(LEDGroup(
                        g['start'], g['end'], g['mode'],
                        g.get('screen_submode'),
                        g.get('brightness', DEFAULT_BRIGHTNESS),
                        g.get('contrast', DEFAULT_CONTRAST),
                        g.get('intensity_threshold', DEFAULT_INTENSITY_THRESHOLD),
                        g.get('screen_allocation', 'group'),
                        g.get('static_color', DEFAULT_STATIC_COLOR),
                        g.get('speed', DEFAULT_SPEED),
                        g.get('smoothness', DEFAULT_SMOOTHNESS),
                        g.get('twinkle_density', DEFAULT_TWINKLE_DENSITY),
                        g.get('comet_tail', DEFAULT_COMET_TAIL),
                        g.get('sparkle_intensity', DEFAULT_SPARKLE_INTENSITY),
                        g.get('saturation', DEFAULT_SATURATION),
                        g.get('meteor_frequency', DEFAULT_METEOR_FREQUENCY),
                        g.get('fire_randomness', DEFAULT_FIRE_RANDOMNESS),
                        g.get('fire_smoothness', DEFAULT_FIRE_SMOOTHNESS),
                        g.get('ripple_waves', DEFAULT_RIPPLE_WAVES),
                        g.get('color_palette', []),
                        g.get('color_offset', 0)
                    ))
                self.update_group_listbox()
                self.editing_group_index = None
                self.update_status(f"Configuration loaded from {file_path}")
            except Exception as e:
                self.update_status(f"Load error: {e}")
                messagebox.showerror("Error", f"Failed to load configuration: {e}")

    # Function for delete_group
    def delete_group(self):
        selection = self.group_listbox.curselection()
        if selection:
            index = selection[0]
            del self.groups[index]
            self.update_group_listbox()
            self.editing_group_index = None
            for i in range(self.num_leds):
                self.canvas.itemconfig(self.led_rects[i], fill='gray')
            self.update_status(f"Group {index + 1} deleted")

    # Function for start_visualization
    def start_visualization(self):
        if not self.groups:
            messagebox.showwarning("Warning", "Add at least one group!")
            self.update_status("Groups not created")
            return
        if not self.ser:
            messagebox.showwarning("Warning", "Arduino not connected!")
            self.update_status("Arduino not connected")
            return
        if self.use_input and not self.stream_in and any(self.mode_names[g.mode] not in ['Screen', 'Static Color', 'Ripple', 'Breathing', 'Fire', 'Twinkle', 'Comet', 'Sparkle', 'Color Cycle', 'Meteor Shower'] for g in self.groups):
            messagebox.showwarning("Warning", "Audio input not initialized!")
            self.update_status("Audio input not initialized")
            return
            
        if self.running:
            self.running = False
            if hasattr(self, 'visualization_thread') and self.visualization_thread.is_alive():
                self.visualization_thread.join(timeout=1.0)
            if hasattr(self, 'audio_in_thread') and self.audio_in_thread.is_alive():
                self.audio_in_thread.join(timeout=1.0)
            if hasattr(self, 'audio_out_thread') and self.audio_out_thread.is_alive():
                self.audio_out_thread.join(timeout=1.0)
            if hasattr(self, 'group_threads'):
                for thread in self.group_threads:
                    if thread.is_alive():
                        thread.join(timeout=1.0)
            
            while not self.audio_in_queue.empty():
                try:
                    self.audio_in_queue.get_nowait()
                except:
                    pass
            while not self.audio_out_queue.empty():
                try:
                    self.audio_out_queue.get_nowait()
                except:
                    pass
            
        self.running = True
        self.group_queues = [Queue(maxsize=MAX_QUEUE_SIZE) for _ in range(len(self.groups))]
        self.last_valid_data = {i: [0] * ((g.end - g.start + 1) * 3) for i, g in enumerate(self.groups)}
        
        if self.use_input and self.stream_in:
            self.audio_in_thread = threading.Thread(target=self.audio_input_loop)
            self.audio_in_thread.daemon = True
            self.audio_in_thread.start()
        
        if self.stream_out:
            self.audio_out_thread = threading.Thread(target=self.audio_output_loop)
            self.audio_out_thread.daemon = True
            self.audio_out_thread.start()
        
        self.visualization_thread = threading.Thread(target=self.visualization_loop)
        self.visualization_thread.daemon = True
        self.visualization_thread.start()
        
        self.group_threads = []
        for i, group in enumerate(self.groups):
            thread = threading.Thread(target=self.group_visualization, args=(group, i))
            thread.daemon = True
            thread.start()
            self.group_threads.append(thread)
        
        self.update_status("Visualization started")

    # Function for stop_visualization
    def stop_visualization(self):
        if self.running:
            self.running = False
            self.update_status("Visualization stopped")
            
            if hasattr(self, 'visualization_thread') and self.visualization_thread.is_alive():
                self.visualization_thread.join(timeout=1.0)
            if hasattr(self, 'audio_in_thread') and self.audio_in_thread.is_alive():
                self.audio_in_thread.join(timeout=1.0)
            if hasattr(self, 'audio_out_thread') and self.audio_out_thread.is_alive():
                self.audio_out_thread.join(timeout=1.0)
            if hasattr(self, 'group_threads'):
                for thread in self.group_threads:
                    if thread.is_alive():
                        thread.join(timeout=1.0)
            
            try:
                if self.ser and self.ser.is_open:
                    self.ser.write(struct.pack('<I', STOP_MARKER))
                    self.ser.write(bytearray([0] * (NUM_LEDS * 3)))
                    for i in range(self.num_leds):
                        self.canvas.itemconfig(self.led_rects[i], fill='gray')
            except Exception as e:
                self.update_status(f"Error turning off LEDs: {e}")
                
        self.connect_arduino()

    # Function for audio_input_loop
    def audio_input_loop(self):
        while self.running and self.use_input and self.stream_in:
            try:
                data = self.stream_in.read(CHUNK, exception_on_overflow=False)
                if not self.running:
                    break
                try:
                    self.audio_in_queue.put(data, block=False)
                except Queue.Full:
                    pass
            except Exception as e:
                if self.running:
                    self.update_status(f"Audio input error: {e}")
                break
        self.update_status("Audio input loop completed")

    # Function for audio_output_loop
    def audio_output_loop(self):
        while self.running and self.stream_out:
            try:
                data = self.audio_out_queue.get(block=True, timeout=0.1)
                if not self.running:
                    break
                self.stream_out.write(data)
            except Queue.empty:
                continue
            except Exception as e:
                if self.running:
                    self.update_status(f"Audio output error: {e}")
                break
        self.update_status("Audio output loop completed")
    
    # Function for visualization_loop
    def visualization_loop(self):
        while self.running:
            led_data = [0] * (NUM_LEDS * 3)
            
            for i, queue in enumerate(self.group_queues):
                if i < len(self.group_queues):
                    latest_data = None
                    while not queue.empty():
                        try:
                            latest_data = queue.get(block=False)
                        except:
                            break
                    if latest_data:
                        group_data, start, end = latest_data
                        self.last_valid_data[i] = group_data
                        for j in range(start, end + 1):
                            index = (j - start) * 3
                            if j < NUM_LEDS and index + 2 < len(group_data):
                                led_data[j*3:j*3+3] = group_data[index:index+3]
                    else:
                        group_data = self.last_valid_data.get(i, [0] * ((self.groups[i].end - self.groups[i].start + 1) * 3))
                        start, end = self.groups[i].start, self.groups[i].end
                        for j in range(start, end + 1):
                            index = (j - start) * 3
                            if j < NUM_LEDS and index + 2 < len(group_data):
                                led_data[j*3:j*3+3] = group_data[index:index+3]
            
            try:
                with self.data_lock:
                    self.led_data = led_data
                    self.ser.write(struct.pack('<I', START_MARKER))
                    self.ser.write(bytearray(led_data))
                self.root.after(0, self.update_canvas)
            except Exception as e:
                self.update_status(f"Write error: {e}")
            
            time.sleep(0.03)
        
    # Function for update_canvas
    def update_canvas(self):
        with self.data_lock:
            for i in range(self.num_leds):
                r, g, b = self.led_data[i*3:i*3+3]
                color = f'#{r:02x}{g:02x}{b:02x}'
                self.canvas.itemconfig(self.led_rects[i], fill=color)
    
    # Function for group_visualization
    def group_visualization(self, group, group_index):
        frame_count = 0
        smooth_buffer = [np.zeros(group.end - group.start + 1) for _ in range(3)]
        screen_smooth_buffer = []
        channels = int(self.channel_var.get())
        
        sct = mss.mss()
        monitor = sct.monitors[1]
        
        while self.running:
            group_data = []
            
            if group.mode == '9':
                try:
                    img = np.array(sct.grab(monitor))
                    #img = cv2.resize(img, (img.shape[1]//4, img.shape[0]//4))
                except Exception as e:
                    self.update_status(f"Screen capture error: {e}")
                    time.sleep(0.1)
                    continue
                    
                temp_data = []
                total_leds = self.num_leds
                start_led = group.start
                end_led = group.end
                
                if group.screen_allocation == 'group':
                    total_leds = group.end - group.start + 1
                    start_led = 0
                    end_led = total_leds - 1
                elif group.screen_allocation == 'linked':
                    linked_groups = [g for g in self.groups if g.mode == '9' and g.screen_allocation == 'linked']
                    if linked_groups:
                        start_led = min(g.start for g in linked_groups)
                        end_led = max(g.end for g in linked_groups)
                        total_leds = end_led - start_led + 1
                        group_start_offset = group.start - start_led
                        group_end_offset = group.end - start_led
                    else:
                        total_leds = group.end - group.start + 1
                        start_led = group.start
                        end_led = group.end
                        group_start_offset = 0
                        group_end_offset = total_leds - 1
                
                if group.screen_submode == '1':
                    # Ресайз изображения
                    img = cv2.resize(img, (img.shape[1]//4, img.shape[0]//4))
                    segment_width = img.shape[1] // total_leds  # Используем ширину уменьшенного изображения
                    for i in range(start_led, end_led + 1):
                        if group.screen_allocation == 'group':
                            led_index = group.start + i
                            if led_index < group.start or led_index > group.end:
                                temp_data.extend([0, 0, 0])
                                continue
                        elif group.screen_allocation == 'all' or \
                            (group.screen_allocation == 'linked' and group_start_offset <= i - start_led <= group_end_offset):
                            led_index = i
                        else:
                            temp_data.extend([0, 0, 0])
                            continue
                            
                        x_start = (i - start_led) * segment_width
                        x_end = (i - start_led + 1) * segment_width
                        # Проверка на валидность сегмента
                        if x_start < img.shape[1] and x_end <= img.shape[1] and x_start < x_end:
                            segment = img[:, x_start:x_end, :3]
                            if segment.size > 0:  # Проверка, что сегмент не пустой
                                avg_color = np.mean(segment, axis=(0, 1))
                                if np.any(np.isnan(avg_color)):  # Обработка NaN
                                    avg_color = np.array([0, 0, 0])
                                avg_color = avg_color.astype(int)
                                enhanced = apply_brightness(enhance_color(avg_color[2], avg_color[1], avg_color[0], group.contrast), group.brightness)
                            else:
                                enhanced = [0, 0, 0]
                        else:
                            enhanced = [0, 0, 0]
                        temp_data.extend(np.clip(enhanced, 0, 255))
                
                elif group.screen_submode == '2':
                    pixels = img[:, :, :3].reshape(-1, 3).astype(float)
                    try:
                        centroids, _ = kmeans(pixels[::50], 2)
                        dominant_color = centroids[0].astype(int)
                        enhanced = apply_brightness(enhance_color(dominant_color[2], dominant_color[1], dominant_color[0], group.contrast), group.brightness)
                    except:
                        enhanced = [128, 128, 128]
                        
                    for i in range(start_led, end_led + 1):
                        if group.screen_allocation == 'group':
                            led_index = group.start + (i - start_led)
                            if led_index < group.start or led_index > group.end:
                                temp_data.extend([0, 0, 0])
                                continue
                        elif group.screen_allocation == 'all' or \
                            (group.screen_allocation == 'linked' and group_start_offset <= i - start_led <= group_end_offset):
                            led_index = i
                        else:
                            temp_data.extend([0, 0, 0])
                            continue
                        temp_data.extend(enhanced)
                
                elif group.screen_submode == '3':
                    pixels = img[:, :, :3].reshape(-1, 3).astype(float)
                    try:
                        centroids, _ = kmeans(pixels[::50], 2)
                        color1, color2 = centroids.astype(int)
                        color1 = apply_brightness(enhance_color(color1[2], color1[1], color1[0], group.contrast), group.brightness)
                        color2 = apply_brightness(enhance_color(color2[2], color2[1], color2[0], group.contrast), group.brightness)
                    except:
                        color1 = [255, 0, 0]
                        color2 = [0, 0, 255]
                        
                    for i in range(start_led, end_led + 1):
                        if group.screen_allocation == 'group':
                            led_index = group.start + (i - start_led)
                            if led_index < group.start or led_index > group.end:
                                temp_data.extend([0, 0, 0])
                                continue
                        elif group.screen_allocation == 'all' or \
                            (group.screen_allocation == 'linked' and group_start_offset <= i - start_led <= group_end_offset):
                            led_index = i
                        else:
                            temp_data.extend([0, 0, 0])
                            continue
                        t = (i - start_led) / (total_leds - 1) if total_leds > 1 else 0
                        r = int(color1[0] * (1 - t) + color2[0] * t)
                        g = int(color1[1] * (1 - t) + color2[1] * t)
                        b = int(color1[2] * (1 - t) + color2[2] * t)
                        temp_data.extend([min(r, 255), min(g, 255), min(b, 255)])
                
                elif group.screen_submode == '4':
                    try:
                        edge_size = int(min(monitor["width"], monitor["height"]) * 0.1)
                        top = img[:edge_size, :, :3]
                        bottom = img[-edge_size:, :, :3]
                        left = img[:, :edge_size, :3]
                        right = img[:, -edge_size:, :3]
                        avg_color = np.mean([
                            np.mean(top, axis=(0, 1)),
                            np.mean(bottom, axis=(0, 1)),
                            np.mean(left, axis=(0, 1)),
                            np.mean(right, axis=(0, 1))
                        ], axis=0).astype(int)
                        enhanced = apply_brightness(enhance_color(avg_color[2], avg_color[1], avg_color[0], group.contrast), group.brightness)
                    except:
                        enhanced = [128, 128, 128]
                        
                    for i in range(start_led, end_led + 1):
                        if group.screen_allocation == 'group':
                            led_index = group.start + (i - start_led)
                            if led_index < group.start or led_index > group.end:
                                temp_data.extend([0, 0, 0])
                                continue
                        elif group.screen_allocation == 'all' or \
                            (group.screen_allocation == 'linked' and group_start_offset <= i - start_led <= group_end_offset):
                            led_index = i
                        else:
                            temp_data.extend([0, 0, 0])
                            continue
                        temp_data.extend(enhanced)
                
                if group.screen_allocation in ['all', 'linked']:
                    group_data = temp_data[(group.start * 3):((group.end + 1) * 3)]
                else:
                    group_data = temp_data
                    
            elif group.mode == '11':
                for _ in range(group.end - group.start + 1):
                    group_data.extend(static_color_mode(group.static_color, group.brightness))
                    
            elif group.mode in ['12', '13', '14', '15', '16', '17', '18', '19']:
                for i in range(group.end - group.start + 1):
                    if group.mode == '12':
                        group_data.extend(apply_brightness(ripple_mode(i, group.end - group.start + 1, frame_count, group.speed, group.ripple_waves, group.color_palette, group.color_offset), group.brightness))
                    elif group.mode == '13':
                        group_data.extend(apply_brightness(breathing_mode(i, group.end - group.start + 1, frame_count, group.speed, group.smoothness), group.brightness))
                    elif group.mode == '14':
                        group_data.extend(apply_brightness(fire_mode(i, group.end - group.start + 1, frame_count, group.speed, group.fire_randomness, group.fire_smoothness, group.color_palette, group.color_offset), group.brightness))
                    elif group.mode == '15':
                        group_data.extend(apply_brightness(twinkle_mode(i, group.end - group.start + 1, frame_count, group.speed, group.smoothness, group.twinkle_density), group.brightness))
                    elif group.mode == '16':
                        group_data.extend(apply_brightness(comet_mode(i, group.end - group.start + 1, frame_count, group.speed, group.smoothness, group.comet_tail), group.brightness))
                    elif group.mode == '17':
                        group_data.extend(apply_brightness(sparkle_mode(i, group.end - group.start + 1, frame_count, group.speed, group.smoothness, group.sparkle_intensity), group.brightness))
                    elif group.mode == '18':
                        group_data.extend(apply_brightness(color_cycle_mode(i, group.end - group.start + 1, frame_count, group.speed, group.smoothness, group.saturation, group.color_palette, group.color_offset), group.brightness))
                    elif group.mode == '19':
                        group_data.extend(apply_brightness(meteor_shower_mode(i, group.end - group.start + 1, frame_count, group.speed, group.smoothness, group.meteor_frequency), group.brightness))
                
            else:
                if not self.use_input or not self.stream_in:
                    time.sleep(0.02)
                    continue
                try:
                    data = self.audio_in_queue.get(block=True, timeout=0.1)
                    if self.stream_out:
                        self.audio_out_queue.put(data, block=False)
                    
                    chunk = np.frombuffer(data, dtype=np.int16)
                    if channels == 2:
                        chunk = chunk.reshape(-1, 2).mean(axis=1)
                    elif channels == 1:
                        chunk = chunk
                    fft = np.fft.fft(chunk)
                    spectrum = np.abs(fft[:CHUNK//2])
                    band_size = len(spectrum) // (group.end - group.start + 1)
                    bands = [np.mean(spectrum[j*band_size:(j+1)*band_size])
                            for j in range(group.end - group.start + 1)]
                    bands = [band if band > NOISE_THRESHOLD else 0 for band in bands]
                    max_val = np.max(bands)
                    if max_val > 0:
                        bands = (bands / max_val * 255 * GAIN).astype(int)
                        bands = [apply_contrast_and_threshold(band, group.contrast, group.intensity_threshold) for band in bands]
                        bands = np.clip(bands, 0, 255)
                    else:
                        bands = [0] * (group.end - group.start + 1)
                    if group.mode == '1':
                        for i, val in enumerate(bands):
                            group_data.extend(apply_brightness(colorful_mode(i, val, group.end - group.start + 1), group.brightness))
                    elif group.mode == '2':
                        smooth_buffer.pop(0)
                        smooth_buffer.append(bands)
                        smoothed_bands = np.mean(smooth_buffer, axis=0).astype(int)
                        for val in smoothed_bands:
                            group_data.extend(apply_brightness(soft_mode(val), group.brightness))
                    elif group.mode == '3':
                        for val in bands:
                            group_data.extend(apply_brightness(energetic_mode(val), group.brightness))
                    elif group.mode == '4':
                        for val in bands:
                            group_data.extend(apply_brightness([val, val, val], group.brightness))
                    elif group.mode == '5':
                        for val in bands:
                            group_data.extend(apply_brightness(rainbow_mode(val, frame_count), group.brightness))
                    elif group.mode == '6':
                        for i, val in enumerate(bands):
                            group_data.extend(apply_brightness(wave_mode(i, val, group.end - group.start + 1, frame_count), group.brightness))
                    elif group.mode == '7':
                        smooth_buffer.pop(0)
                        smooth_buffer.append(bands)
                        smoothed_bands = np.mean(smooth_buffer, axis=0).astype(int)
                        for val in smoothed_bands:
                            group_data.extend(apply_brightness(pulse_mode(val), group.brightness))
                    elif group.mode == '8':
                        for i, val in enumerate(bands):
                            group_data.extend(apply_brightness(spectrum_mode(i, val, group.end - group.start + 1), group.brightness))
                    elif group.mode == '10':
                        num_bands = group.end - group.start + 1
                        for i in range(num_bands):
                            val = bands[i]
                            for j in range(group.start, group.end + 1):
                                led_index = j - group.start
                                group_data.extend(apply_brightness(frequency_wave_mode(led_index, i, val, num_bands, frame_count, num_bands), group.brightness))
                except Queue.empty:
                    continue
                except Exception as e:
                    self.update_status(f"Audio processing error: {e}")
                    continue
            
            try:
                if group_index < len(self.group_queues):
                    queue = self.group_queues[group_index]
                    if queue.full():
                        try:
                            queue.get_nowait()
                        except:
                            pass
                    queue.put((group_data, group.start, group.end), block=False)
            except Exception as e:
                self.update_status(f"Data sending error: {e}")
                
            frame_count += 1
            time.sleep(0.02)
        
        try:
            sct.close()
        except:
            pass
        
    # Function for close
    def close(self):
        self.running = False
        time.sleep(0.2)
        
        if hasattr(self, 'visualization_thread') and self.visualization_thread.is_alive():
            self.visualization_thread.join(timeout=1.0)
        if hasattr(self, 'audio_in_thread') and self.audio_in_thread.is_alive():
            self.audio_in_thread.join(timeout=1.0)
        if hasattr(self, 'audio_out_thread') and self.audio_out_thread.is_alive():
            self.audio_out_thread.join(timeout=1.0)
        if hasattr(self, 'group_threads'):
            for thread in self.group_threads:
                if thread.is_alive():
                    thread.join(timeout=1.0)
        
        if hasattr(self, 'stream_in') and self.stream_in:
            try:
                self.stream_in.stop_stream()
                self.stream_in.close()
            except:
                pass
                
        if hasattr(self, 'stream_out') and self.stream_out:
            try:
                self.stream_out.stop_stream()
                self.stream_out.close()
            except:
                pass
                
        if hasattr(self, 'p') and self.p:
            try:
                self.p.terminate()
            except:
                pass
                
        if hasattr(self, 'ser') and self.ser:
            try:
                self.ser.write(struct.pack('<I', STOP_MARKER))
                self.ser.write(bytearray([0] * (NUM_LEDS * 3)))
                self.ser.close()
            except:
                pass
                
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = LEDControllerGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()
