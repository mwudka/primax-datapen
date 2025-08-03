# Primax DataPen

In the mid-90s, Primax released a handheld pen scanner for PPC/68k macs called the DataPen. The companion software included OCR, allowing for text entry by running the pen over printed (not handwritten) text.

![Primax DataPen box](Box.jpg)

# Hardware

The device is powered either briefly with numerous AA batteries, or more pratically with a center-positive, 6V 600mA DC adapter.

# Original Drivers

The original drivers are in primax-datapen-{1,2,3,4}.img, and available on the [internet archive](https://archive.org/details/primax-datapen-mac-drivers).

# Protocol

The DataPen communicates over serial at 57600 baud, 8N1. When the pen is pressed against paper, the light illuminates and the pen sends 0x0C. As the pen slides, it streams
RLE encoded image data that is 243px tall. Even bytes indicate the number of white pixels in the run, and odd bytes indicate the number of even pixels in the run. 0x8E bytes are sent periodically as the pen slides and the sensor wheel turns.

For example, suppose the DataPen sends `0C 0E 07 21 31 15 85 1C` that would be interpreted as:

* `0C`: User pressed the pen against paper to start scanning
* `0E 07 21 31 15 85`: On column of pixels, from top to bottom: 0xE white pixels, then 0x07 black pixels, then 0x31 white pixels, etc 
* `1C`: User lifted pen from paper to finish scanning

# Client

[datapen_reader.py](datapen_reader.py) reads the scans from a connected DataPen, and saves them as PNGs. It can be invoked by running `./datapen_reader.py [usb device]`.