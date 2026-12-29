# Status in detail

Measured on one iPhone6,1. iPhone6,2 is built from the same parts (see "iPhone6,2" in PORT.md) but has not run on a real phone yet.

| Part | State |
| --- | --- |
| Boot from flash, tethered | works |
| Display | works, correct colours at 640x1136 |
| 32-bit programs with 4K pages | works |
| Audio | works, microphone too |
| Processor speed | full 1.3 GHz when needed. Before `device/a5s_clock.c` it stayed near 300 MHz whenever something moved on the screen |
| Wi-Fi | works, also after a reboot; a small daemon asks for an address when a joined network gave none |
| Bluetooth | works, no sound over Bluetooth yet |
| Touch | works; dying after a screen lock is fixed (the fix is loaded when `backboardd` starts), long use not tested |
| Location | partly: over Wi-Fi only, no GPS and no cell towers. `locationd` found the right time zone by itself 2 seconds after its start; not tried in Maps yet |
| GPU acceleration | works: the screen and OpenGL ES 2.0 run on Apple's native A7 driver (`device/`); games not tested |
| Installing IPAs | works over USB: `./install-ipa.sh APP.ipa` (32-bit, iOS 6 or older, not App Store encrypted) |
| System updates | turned off, so that iOS 6 does not offer or load iOS 12 |
| Camera | front works (preview and photos); rear takes 8 MP frames and focuses, records 720p at 24 pictures/s with sound; no flash or torch |
| Touch ID | works: a finger can be enrolled and unlocks the phone (few tries so far); fingers survive a reboot. Enrolling is moody: it needs sharp pictures (clean button, clean finger) |
| Safari | iOS 10's WebKit draws the pages (Skeuse). Google, Wikipedia and GitHub open, scroll and follow links; sites that need newer JavaScript stay blank, YouTube among them (`Unexpected token '.'`) |
| Video decoding | works in hardware: H.264 on the A7's own decoder, 1080p at about 97 pictures/s (12.8 in software), output identical to ffmpeg's; MPEG-4 at 720p 91 pictures/s |
| Video encoding | hardware H.264: 720p at 74 pictures/s, 48 dB at 8 Mbit/s. **1080p hangs the phone**, cause not known, so anything above 720p is refused; Camera records 720p video with the rear camera |
| Cellular | partly: the modem starts by itself, reads the SIM and stays registered (watched for 5 minutes; in an earlier run it fell to "emergency calls only"). Outgoing calls ring at the other side and the phone sees them end (`device/calls`); this needs a phone activated by Apple. Sound in calls, incoming calls and SMS do not work properly yet; mobile internet not tested |
| Motion sensors | accelerometer, gyroscope and magnetometer give iOS 6 apps data (CoreMotion). The M7 coprocessor sometimes crashes while sensors are being switched off; `a5s_oscar` starts it again and a running app gets data again after about 6 seconds. Seen once: the accelerometer went silent without a crash after `backboardd` had restarted; `a5s_oscar -r` restarts the M7 by hand. iOS 6 has no step counter |
| Compass | `locationd` gives headings; needs the usual figure-of-eight calibration, not tried in the Compass app yet |
| Light sensor | works: iOS 6's automatic brightness gets values from 0 (covered) to over 1600 (flashlight) |
| Proximity sensor | works: near and far were reported on every try with a hand. Not tried in a call |
