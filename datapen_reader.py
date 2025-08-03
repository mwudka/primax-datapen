#!/usr/bin/env -S uv run
# /// script
# dependencies = [
#     "pyserial>=3.5",
#     "pillow>=10.0.0",
# ]
# ///

"""
Primax DataPen Handheld Scanner Reader

This script reads data from a Primax DataPen handheld scanner connected via serial port
and reconstructs scanned images from the device's proprietary protocol.

Usage:
    python datapen_reader.py /dev/ttyUSB0
    python datapen_reader.py /dev/ttyUSB0 --baudrate 57600

The scanner must be connected via serial-to-USB adapter at 57600 baud, 8N1.
Scanned images are saved with timestamps as scan_YYYYMMDD_HHMMSS.png

Protocol Overview:
    The Primax DataPen uses a state-based protocol over serial communication:
    
    IDLE State:
        0x0C    - Start of scan (transitions to SCANNING state)
        0x14    - Button down event
        0x1C    - Button up event
    
    SCANNING State:
        0x8E    - Start of packet/column data (transitions to PACKET state)
        0x1C    - End of scan (saves image, returns to IDLE state)
    
    PACKET State:
        0x8E    - End current packet, start new packet
        0x1C    - End of scan (process final packet, save image)
        other   - RLE-encoded pixel data bytes
    
    Image Format:
        - Images are 243 pixels tall (0xF3)
        - Each packet contains one column of pixels
        - Pixels are encoded using Run-Length Encoding (RLE)
        - RLE alternates between white and black pixels
        - Each byte represents the count of pixels of the current color

Dependencies:
    - pyserial: Serial communication with the scanner
    - pillow: Image creation and saving
"""

import serial
import numpy as np
from PIL import Image
from enum import Enum
import argparse
from datetime import datetime

class ScannerState(Enum):
    IDLE = "idle"           # Waiting for scan start (0x0C)
    SCANNING = "scanning"   # In scan, waiting for packets or end
    PACKET = "packet"       # Reading packet data until next 0x8E or 0x1C

class ScannerStateMachine:
    def __init__(self):
        self.state = ScannerState.IDLE
        self.packet_bytes = []
        self.scan_columns = []
        
    def process_byte(self, byte):
        if self.state == ScannerState.IDLE:
            return self._handle_idle(byte)
        elif self.state == ScannerState.SCANNING:
            return self._handle_scanning(byte)
        elif self.state == ScannerState.PACKET:
            return self._handle_packet(byte)
    
    def _handle_idle(self, byte):
        if byte == 0x0C:
            print("Scan start")
            self.state = ScannerState.SCANNING
            self.scan_columns = []
            return None
        elif byte == 0x14:
            print("Button down")
            return None
        elif byte == 0x1C:
            print("Button up")
            return None
        else:
            print(f"Unexpected byte: {byte:02X}")
            return None
    
    def _handle_scanning(self, byte):
        if byte == 0x8E:
            self.state = ScannerState.PACKET
            self.packet_bytes = []
            return None
        elif byte == 0x1C:
            print("Scan end")
            self.state = ScannerState.IDLE
            
            if self.scan_columns:
                save_image(self.scan_columns)
                self.scan_columns = []
            return "scan_complete"
        else:
            # Unexpected byte in scanning state - ignore
            return None
    
    def _handle_packet(self, byte):
        """Handle byte when in PACKET state"""
        if byte == 0x8E:
            # End of current packet, start of new packet
            if self.packet_bytes:
                self._process_packet()
            self.packet_bytes = []
            return None
        elif byte == 0x1C:
            # End of scan
            if self.packet_bytes:
                self._process_packet()
            
            print("Scan end")
            self.state = ScannerState.IDLE
            
            # Save the complete scan as an image
            if self.scan_columns:
                save_image(self.scan_columns)
                self.scan_columns = []
            return "scan_complete"
        else:
            # Packet data byte
            self.packet_bytes.append(byte)
            return None
    
    def _process_packet(self):
        """Process completed packet"""
        if self.packet_bytes:
            column = decode_rle_column(self.packet_bytes)
            self.scan_columns.append(column)

def decode_rle_column(packet_bytes):
    """Decode RLE data into a column of pixels"""
    HEIGHT = 0xF3  # 243 pixels tall
    column = []
    
    is_white = True  # Start with white pixels
    pixel_pos = 0
    
    for count in packet_bytes:
        if pixel_pos >= HEIGHT:
            break
            
        # Add pixels of current color
        for _ in range(min(count, HEIGHT - pixel_pos)):
            column.append(255 if is_white else 0)  # 255=white, 0=black
            pixel_pos += 1
            
        is_white = not is_white  # Alternate between white and black
    
    # Fill remaining pixels with white if column is shorter than HEIGHT
    while len(column) < HEIGHT:
        column.append(255)
        
    return column


def save_image(columns):
    """Save columns as a PNG image with timestamped filename"""
    if not columns:
        return
        
    HEIGHT = len(columns[0])
    WIDTH = len(columns)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"scan_{timestamp}.png"
    
    img = Image.new('L', (WIDTH, HEIGHT))  # 'L' for grayscale
    
    for x, column in enumerate(columns):
        for y, pixel in enumerate(column):
            img.putpixel((x, y), pixel)
            
    img.save(filename)
    print(f"Image saved as {filename} ({WIDTH}x{HEIGHT})")


def main():
    parser = argparse.ArgumentParser(description='Read data from Primax DataPen scanner')
    parser.add_argument('device', help='Serial device path (e.g., /dev/ttyUSB0)')
    parser.add_argument('--baudrate', '-b', type=int, default=57600, 
                        help='Baud rate (default: 57600)')
    
    args = parser.parse_args()
    
    device = args.device
    baudrate = args.baudrate
    
    print(f"Attempting to connect to Primax DataPen on {device} at {baudrate} baud (8N1)")
    
    scanner = ScannerStateMachine()
    
    with serial.Serial(
        port=device,
        baudrate=baudrate,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=1
    ) as ser:
        print(f"Successfully connected to {device}")
        print(f"State machine initialized in {scanner.state.value} state")
        print("Listening for data... Press Ctrl+C to stop")
        
        while True:
            data = ser.read(1)
            if data:
                byte = data[0]
                result = scanner.process_byte(byte)
                
                # Optional: handle special results
                if result == "scan_complete":
                    print(f"Scan completed, returning to {scanner.state.value} state")

if __name__ == "__main__":
    main()