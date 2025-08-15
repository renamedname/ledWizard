#include <FastLED.h>

#define NUM_LEDS 70        // Number of LEDs in the strip
#define DATA_PIN 6         // Data pin connected to LED strip

CRGB leds[NUM_LEDS];

void setup() {
  // Initialize LED strip with WS2812 type LEDs, using GRB color order
  FastLED.addLeds<WS2812, DATA_PIN, GRB>(leds, NUM_LEDS);
  Serial.begin(115200); // Start serial communication at 115200 baud
}

void loop() {
  static byte buffer[NUM_LEDS * 3];    // Buffer for LED data (3 bytes per LED)
  static int index = 0;                // Position in the buffer
  static byte marker_buffer[4];        // Buffer for start marker bytes
  static int marker_index = 0;         // Position in the marker buffer
  static bool in_data = false;         // Indicates if we are currently receiving LED data

  while (Serial.available() > 0) {
    byte data = Serial.read();

    if (!in_data) {
      // Collect 4 bytes to check for the START_MARKER
      marker_buffer[marker_index++] = data;
      if (marker_index == 4) {
        uint32_t marker;
        memcpy(&marker, marker_buffer, 4);
        if (marker == 0xAAAAAAAA) { // START_MARKER detected
          in_data = true;
          index = 0;
          marker_index = 0;
        } else {
          // Shift marker buffer to keep last 3 bytes and add the new one
          for (int i = 0; i < 3; i++) {
            marker_buffer[i] = marker_buffer[i + 1];
          }
          marker_buffer[3] = data;
          marker_index = 3;
        }
      }
    } else {
      // Collect LED color data
      if (index < NUM_LEDS * 3) {
        buffer[index++] = data;
      }
      if (index == NUM_LEDS * 3) {
        // Apply the received data to the LED strip
        for (int i = 0; i < NUM_LEDS; i++) {
          // The Python script sends RGB order, but FastLED expects GRB
          leds[i].g = buffer[i * 3 + 1]; // R from Python → G in GRB
          leds[i].r = buffer[i * 3];     // G from Python → R in GRB
          leds[i].b = buffer[i * 3 + 2]; // B from Python → B in GRB
        }
        FastLED.show(); // Update the LEDs
        in_data = false;
        marker_index = 0;
      }
    }
  }
}

