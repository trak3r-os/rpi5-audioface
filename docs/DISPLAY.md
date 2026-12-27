# Display: a small screen and an encoder for rpi-audio

A 128×64 OLED, a rotary encoder with a push button, and two more buttons control rpi-audio without a host: pick a preset, choose which device feeds which, mute, set levels. The display is one more client of the service. It sends the same commands as the command line and the MIDI control port (`docs/MIDI.md`), so the audio never depends on it, and everything keeps working with no display attached.

For a new assembly, start with the [build guide](https://o3chords.com/rpi-audio/build/): parts, a printed case, a picture of each step, wiring and first start. [Chapter 16 of the manual](MANUAL.md#16-build-your-own-device) is the reference behind it. This page documents the display implementation and configurable pins.

**Status:** the panel (OLED, encoder, PUSH and BACK) was checked physically. CONFIRM is on GPIO 5 by default; its physical confirmation is still pending, and PUSH does the same thing everywhere. The [illustrated user guide](MANUAL.md) explains how to use it step by step. `tools/ui-sim.py` plays the interface in a terminal, and `tools/ui-shots.py OUTDIR` draws every screen to PNG; neither needs hardware.

![The main screens](manual/img/display-tour.png)

## Controls

| Input | Does |
|---|---|
| Encoder turn | Moves through what is on the screen, or changes the level on a level page |
| Encoder push, or CONFIRM | Opens or does what is highlighted |
| BACK | Goes back one screen. It never changes the sound |

The display rests on the **live screen**: the loaded scene, the input and output meters, and one line that says what the host does or, if something stops the sound, what it is. Any turn or press opens **Home**, and that first touch never changes anything. With a warning on the live screen, Home opens on Check. After five minutes without a touch, or once it has gone dark, the display is back on the live screen.

## Screens

Home is a row of seven places that goes round, each with a line of live information.

| Place | What it is for |
|---|---|
| **Audio** | Connect sources to outputs |
| **Levels** | A mixer with every input and output |
| **Scenes** | Eight pads: load or save the whole setup |
| **MIDI** | Connect MIDI senders to receivers |
| **Check** | What is wrong and how to fix it, a meter for every signal, and every device |
| **System** | Network, USB host, audio mode, display, diagnostics |
| **Power** | Shut down or restart |

- **Audio** lists the sources; from the highlighted one, a line goes to each output it plays on, dotted when it waits for something. Press it (and, for a device with several stereo pairs, choose the pair) to see one output at a time with the cable drawn: turn to go through the outputs, press to plug or unplug. An output with several pairs, such as the USB host, gets the first free pair; another press opens the list of its pairs with what is already on each one, to add, move or remove. With no free pair, the list opens at once. Several sources on one output are mixed, and the display says so on a host pair. Each switch changes exactly one connection. A device that is not plugged in keeps its connections: it stays in the list as unplugged so that they can be removed. Connections that belong to another audio mode are not shown. In USB-host mode, the line also shows the host channels that each device gets by itself.
- **MIDI** works the same way. The USB host is among the receivers: each port has a cable of its own to it, always connected. The USB host's row opens the map of those cables. In USB-host mode the host does the MIDI, and there is nothing to connect here.
- **Levels** shows a strip per input and output of the audio mode in use, inputs first, and starts on the DAC. Press one for its own page: turn to change the level (it is heard at once), press to mute or unmute. A device whose level was never set says so: turning proposes one, and a press applies it. Some devices have no level control and can only be muted.
- **Scenes:** press a saved pad to choose between Load and Save; saving over one asks first. An empty pad offers to save there. A triangle marks the loaded scene. When something has changed since it was loaded, its pad offers Reload and Save, and the other pads warn that loading loses the changes.
- **Check** puts the problems first, the ones that stop the sound at the top. A press explains one and, where it can, offers the fix (its level and mute, or the connections). Something that is muted but not connected is not a problem. **Signals** has a live meter for each input and output; a press shows its state, rate and buffers. **Devices** lists what is plugged in and what is missing, with channels, USB port and the reason when one cannot start.
- **System → Network:** WiFi and cable addresses, and the RTP and Link Audio streams with their switch and level. **USB host:** the map of host channels, the host setups (use, save, link to a scene, delete), the USB latency and the connection. **Audio mode:** all outputs (the DAC, the host and the network together: Hub), USB host only, or DAC only. **Diagnostics:** the machine, how full each USB port is, the event log, the counters since the start, and whether everything the setup needs is there.
- **System → Display:** a press steps a row to its next value and wraps round. A change applies at once and is kept across restarts.

  | Row | Values |
  |---|---|
  | Sleep | never, 15 s, 30 s, 1, 2, 5 or 10 min without input before the display goes dark (`idle_s`) |
  | Screensaver | off, 10, 20 or 30 s, 1, 2 or 5 min without input before the screensaver (`saver_s`) |
  | Saver shows | the name, the clock or the status (`saver_style`) |
  | Brightness | 10, 25, 50, 75 or 100 % (`contrast`) |
  | Upside down | turns the picture 180° (`flip`) |
  | Knob reversed | for a knob that turns the wrong way (`invert_encoder`) |

- **Power** asks before it does anything, with Cancel highlighted. Once accepted, nothing else can be queued; if it fails, the error stays on the screen and BACK returns. Shut down stops the system cleanly: wait for the Pi to finish before unplugging. A dark OLED alone is no proof of that, because the display stops before the rest does. These are actions of this panel, not commands of the service.

Everything that replaces, deletes or interrupts asks first, always on the same two-button screen with the harmless answer highlighted.

### Messages

A card over the lower half says that something was done (two seconds) or that a device, the WiFi or the USB host came or went (three seconds; it also wakes the display). An error stays, in full, until a touch once it has been shown, and that touch only closes it. A command that takes more than half a second shows an hourglass in the corner.

A change shows as made at once and is confirmed by the service's status within a couple of seconds; if the service refuses it, the display goes back to what the service has. Turning a level sends at most two commands a second, always the newest value, and the last one always arrives.

### Sleep and screensaver

The display goes dark after `idle_s` seconds without input. The screensaver dims it and moves its picture every six seconds, so that no pixel stays lit. The first touch only wakes it. The clock is the Pi's own (set the time zone with `timedatectl`). The `status` screensaver goes through three pages: the machine, the audio engine, and the connections or the problem that stops the sound.

### Meters

The meters show real peaks, from -60 to 0 dBFS. `--` means that there is no measurement, `-inf` digital silence and `CLIP` a peak at or above 0 dBFS. They rise at once, fall at 18 dB/s, hold the peak mark for 0.8 s and `CLIP` for 1.5 s. On the live screen, in Hub and DAC-only modes IN is what the devices send and OUT what plays on the outputs; in USB-host mode IN is what goes to the host and OUT what comes from it.

They read JACK through passive taps, without opening ALSA devices or changing routes. A native C helper (`rpi-audio-meter`, built by `install.sh --hat`) collects the peaks and never starts JACK. It runs only while a screen that shows meters is visible and awake, with at most 64 endpoints and 128 taps.

## How it is built

`ui.py` is a state machine from the encoder's events to a frame (`views.py`) and the commands to send. `render.py` and `gfx.py` draw the frame, `health.py` finds the problems, and `uiservice.py` runs the loop. None of the first five touches hardware or the system.

Commands run in order in a worker. Another one owns the I²C bus, including wake, settings and recovery. It keeps only the latest frame, so a slow transfer cannot queue old screens or block the encoder, and it sends only the changed columns of changed pages: a whole frame takes about 0.1 s at the default bus speed. Input decoding uses the kernel's edge times, so queued button releases are not mistaken for bounce. A failed transfer is retried after 10 ms, up to a 50 ms cap, without switching the OLED off and on, and its page is sent whole again; a removed adapter is reopened. Recovery times, slow transfers and input-loop stalls are logged in `journalctl -u rpi-audio-ui`.

## Wiring (a 9-pin encoder board with an I2C OLED, and a Pimoroni pHAT DAC)

The pins are the ones the same board used with MiniDexed on a Raspberry Pi 3B, read from the `minidexed.ini` on its SD card (`EncoderPin*`, `ButtonPin*`; BCM numbers). The 3B and the 4B share the 40-pin header.

| Board pin | Raspberry Pi pin | MiniDexed setting |
|---|---|---|
| VCC | 1 (3.3 V; not 5 V: the buttons may be pulled up to VCC) | |
| GND | 6, or 9 in the [printed case](../hardware/enclosure/README.md), where pin 6 goes to the DAC | |
| SDA | 3 (GPIO 2) | I2C bus 1 |
| SCL | 5 (GPIO 3) | I2C bus 1 |
| TRA | 11 (GPIO 17) | `EncoderPinClock` (the board's TRA/TRB order is a guess: swapping them only reverses the turning direction) |
| TRB | 13 (GPIO 27) | `EncoderPinData` |
| PUSH | 15 (GPIO 22) | `EncoderPinButton` |
| CONFIRM | 29 (GPIO 5) | `ButtonPinSelect` (MiniDexed used GPIO 23, pin 16) |
| BACK | 31 (GPIO 6) | `ButtonPinBack` (MiniDexed used GPIO 24, pin 18) |

The OLED is an **SH1106**, 128×64, at I2C address **0x3C** (`SH1106LCDI2CAddress=0x3C` in the same file), not an SSD1306. The pHAT DAC is on I2S (`SoundDevice=i2s`) and uses GPIO 18, 19 and 21, so there is no conflict. In the reference unit the DAC sits on the Pi and its header is soldered from below: the wires go to the pads on top. In the printed case it lies beside the Pi, so the wires go straight to the Pi's pins. Enabling I2C and the pHAT needs `dtparam=i2c_arm=on` and `dtoverlay=hifiberry-dac` in the boot config and a reboot.

## The service

`rpi-audio-ui.service` reads `/run/rpi-audio/status.json` twice a second (a file older than ten seconds counts as no service, and the live screen then says so) and runs each command through `rpi-audiod cmd TEXT`. A separate background worker reads NetworkManager's connection information (`nmcli`, without rescanning), the USB controller state in sysfs and physical audio/MIDI cards in `/proc/asound` every two seconds. These reads do not block the encoder or depend on commands finishing. Missing GPIO is retried every five seconds; the display worker retries I²C independently. `install.sh --hat` (or `tools/deploy.sh --enable --hat`) enables it and installs `python3-smbus2` and `python3-libgpiod`; without `--hat` its files are installed but it does not run. For Python-only UI updates on an installed Pi, `tools/deploy.sh --ui-only` backs up and updates the display service and restarts it if running, preserving the audio service, configuration and boot settings.

Settings go in the `[ui]` table of `/etc/rpi-audio/rpi-audio.toml` or a file in `rpi-audio.d/` (all optional):

| Key | Default | |
|---|---|---|
| `bus` | 1 | I2C bus of the OLED |
| `address` | 0x3C | 0x3D on some boards |
| `flip` | false | turns the picture 180° |
| `contrast` | 127 | 0 to 255 |
| `idle_s` | 60 | seconds before the display goes dark; 0 never |
| `saver_s` | 30 | seconds before the screensaver; 0 never |
| `saver_style` | `"bounce"` | `"bounce"`, `"clock"` or `"status"` |
| `invert_encoder` | false | for a knob that turns the wrong way |
| `pins` | the table above | BCM numbers, only the ones that differ: `pins = { confirm = 23 }` |

What the Display screen keeps goes in `/var/lib/rpi-audio-ui/settings.json` and wins over the file; delete it to go back to the file's values. A key that is unknown or has a wrong value is logged and ignored. Clockwise is the encoder's A line (TRA) changing before B, as on a KY-040; swap with `invert_encoder` if yours is wired the other way.
