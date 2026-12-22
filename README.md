# Python: Bambu Lab

[![GitHub Release][releases-shield]][releases]
[![Python Versions][python-versions-shield]][pypi]
![Project Stage][project-stage-shield]
![Project Maintenance][maintenance-shield]
[![License][license-shield]](LICENSE.md)

[![Build Status][build-shield]][build]
[![Code Coverage][codecov-shield]][codecov]
[![Code Smells][code-smells]][sonarcloud]

Asynchronous Python client for Bambu Lab 3D printers on the local network.

## About

The client connects to the MQTT server that every Bambu Lab printer runs, and follows what the printer reports: the state of the print job, its progress, temperatures, and more. It does not use the Bambu Lab cloud.

- Fully asynchronous, built on [aiomqtt](https://github.com/empicano/aiomqtt). No threads.
- Push based: the printer tells the client what changed, and the client tells you.
- Typed models and typed errors.
- Verifies that it talks to your printer: it only accepts a certificate that Bambu Lab issued to the serial number you pass in.
- Connects again by itself when the connection is lost.
- Knows what the printer is doing in detail: the stage of the print job, fans, nozzle, errors, and the filament in each tray of an AMS.
- Sends commands: pause, resume, or stop a print, set the speed profile, temperatures, and fans, switch the light, and more.
- Gives you the camera: images for the printers that send images, and the address of the video stream for the printers that have one.
- Finds the printers on your network.

## Installation

```bash
pip install aiobambulab
```

## Usage

### What you need

- The IP address of the printer.
- The serial number of the printer. It is not case sensitive.
- The LAN access code of the printer.

You find all three on the screen of the printer. The printer does not have to be in LAN only mode.

### Finding printers

A printer announces itself on the network every few seconds. `discover()` listens for that, so you do not have to look up the IP address and the serial number:

```python
from aiobambulab import discover

for printer in await discover():
    print(printer.serial, printer.host, printer.name)
```

It returns shortly after the last printer showed up, or after 15 seconds when there are none. The access code is not announced: that one you still read from the screen of the printer.

Announcements do not cross routers, so this only finds printers on the same network.

### Connecting

```python
import asyncio

from aiobambulab import BambuLabClient


async def main() -> None:
    async with BambuLabClient("192.168.1.50", "01P00A000000001", "12345678") as client:
        print(client.info.model_name, client.info.firmware_version)
        print(client.state)

        def on_change() -> None:
            if not client.available:
                print("The printer is gone")
                return
            print(client.state.print_state, client.state.progress)

        remove_listener = client.add_listener(on_change)
        await asyncio.sleep(3600)
        remove_listener()


asyncio.run(main())
```

`connect()`, which the context manager calls, returns once the client knows which printer it is and what its state is. From then on:

- `client.info` is what the printer is: its model, firmware version, and hardware version.
- `client.state` is what the printer is doing. A value is `None` when the printer does not report it. Temperatures are in whole degrees Celsius, like the printer shows them.
- `client.available` is `False` while the connection is lost. The client keeps trying to connect again, and `client.state` keeps the last known state.
- `client.error` is why the printer is not available, if that is known. The client keeps trying whatever the error is. An error like a rejected access code does not go away by itself, so act on it.
- Listeners are called when the state, the info, or the availability changes.

### State

`client.state` is a `PrinterState`. Next to the print job and the temperatures, it holds:

- `stage`: what the printer is doing right now, like leveling its bed, changing filament, or being paused because the filament ran out. See `PrintStage`.
- `part_fan_speed`, `aux_fan_speed`, `chamber_fan_speed`, and `heatbreak_fan_speed`: the speed of each fan, as a percentage.
- `print_error`: the code of what went wrong with the print job, like `0700_8006`.
- `errors`: the problems the printer reports, each with the code that Bambu Lab calls an HMS code, and a severity.
- `extruders`: one or two, by their position, the right one first. Each has its temperature and the temperature it is set to, the `Nozzle` that is on it, whether it is the one that prints, and the tray or external spool its filament comes from. `state.loaded_filament(position)` gives the `Filament` that is loaded in an extruder.
- `nozzle_rack`: the slots of the rack of a printer that changes nozzles, by their number, and nothing for other printers. A slot is docked, mounted, or empty, and keeps its nozzle while that one is on the extruder. A nozzle from the rack has a serial number and the time it printed for. Every `Nozzle` tells its diameter, its `material` and its `flow`. `model` is the flow and the diameter together, like `standard_0_4` or `high_0_6`, for a nozzle of a known flow and diameter. See `NozzleModel`. `filament` is the one that was last in the nozzle, with its preset and its color, and its name and its type when the preset is a known one. A cutter or a pen is a `Nozzle` too, and `tool` tells which.
- `ams`: the AMS units, by their id, each with its kind, the extruder it feeds, its humidity, its temperature, how long it still dries its filament, and its trays, by their id. `label` is the name the apps of Bambu Lab show for a unit, like `AMS-A` or `HT-A`. An AMS that a printer can only have one of, like an AMS Lite or one that is built in, goes by the name of its kind. A tray has the `Filament` that is in it, with its type, name, color, and what remains of it. A spool that is set by hand gets the name of its preset. Its `label` is the name to show for it: its name, or its type when it has no name. An empty tray has none, and a spool the printer knows nothing of has a `Filament` without a type. What remains is only known for a spool with a tag of Bambu Lab. `active` tells which tray the printer prints from.
- `external_spools`: the spools that are not in an AMS, by the position of their extruder, with the same as a tray. A printer that changes tools, like the H3C, has none: the spool of a tool is in the tray of that tool in the built-in AMS.
- `timelapse_enabled` and `recording_enabled`: what the camera does during a print job.
- `sd_card_present`.
- `upgrade_kit_installed`: whether a P1P has the kit that makes it a P1S. None for other models.
- `door_open` and `top_cover_open`: None for a printer without a sensor for them, and with firmware that does not report it.
- `available_firmware_version`: the version the printer can update to, if there is one.

The texts that go with the codes of errors are not part of this library. Bambu Lab publishes them.

`client.info.ams` has what each AMS is, by its id: its kind, its serial number, its versions, and the same `label`.

### Features

Not every printer or AMS has the same parts. Once connected, the client tells what this one has, so you only show what exists.

```python
from aiobambulab import AmsFeature, Fan, PrinterFeature

if PrinterFeature.CHAMBER_FAN in client.features:
    await client.set_fan_speed(Fan.CHAMBER, 50)

for ams_id, unit in client.state.ams.items():
    if AmsFeature.DRYING in client.ams_features(ams_id):
        print(unit.drying_remaining_minutes)
```

`client.features` is a `PrinterFeature`:

- `AUXILIARY_FAN` and `CHAMBER_FAN`: the fans `set_fan_speed` controls next to the part cooling fan.
- `CHAMBER_TEMPERATURE`: a sensor for `state.chamber_temperature`.
- `CAMERA_IMAGES` or `CAMERA_STREAM`: how to reach the camera. See [Camera](#camera).
- `DOOR_SENSOR` and `TOP_COVER_SENSOR`: sensors for `state.door_open` and `state.top_cover_open`.
- `PRINT_IMAGE`: the image of the model that is printed. See [Image of the model](#image-of-the-model).
- `TOOL_CHANGER`: the printer changes whole tools, not only nozzles, so `state.nozzle_rack` has its tools.

They come from the model. A P1P only has the fans with the kit that makes it a P1S, and an X1 only tells about its door with recent firmware. The printer tells itself whether it has the image of the model.

`client.ams_features(ams_id)` is an `AmsFeature`:

- `HUMIDITY`: `humidity` and `humidity_index`.
- `TEMPERATURE`: `temperature`.
- `DRYING`: `drying`, `drying_remaining_minutes`.

They come from the kind of the unit, and from the firmware of the printer, since older firmware does not report them. In the state, what a unit does not measure is None, even when the printer sends a value for it.

Both are empty before `connect()` returns, and for a model the library does not know. A printer that has a part still only takes commands for it when `state.accepts_commands` is true.

### Commands

```python
from aiobambulab import Fan, SpeedProfile

await client.set_chamber_light(on=True)
await client.pause_print()
await client.resume_print()
await client.stop_print()
await client.set_speed_profile(SpeedProfile.SILENT)
await client.set_nozzle_temperature(215)
await client.set_bed_temperature(60)
await client.set_fan_speed(Fan.PART_COOLING, 50)
await client.set_timelapse(enabled=True)
await client.set_recording(enabled=False)
await client.skip_objects([206])
await client.calibrate(bed_leveling=True)
await client.home()
await client.send_gcode("M400")
await client.refresh()
```

Temperatures, fans, and homing are sent as G-code. Whether a printer accepts a G-code depends on its model and its firmware.

A command raises `BambuLabConnectionError` when the printer is not connected. The printer does not confirm a command in a way to rely on: what it did shows in the state it reports afterwards.

Newer firmware only accepts commands when the printer is in developer mode. `client.state.accepts_commands` tells whether it does. The light is the exception: the printer always accepts the command for it.

### Camera

Printers have one of two kinds of camera access, depending on the model.

The A1 and P1 series, and the A2L, send images:

```python
if PrinterFeature.CAMERA_IMAGES in client.features:
    image = await client.camera_image()  # A JPEG image
```

The first image takes a moment, because the connection to the camera only opens when you ask for an image. It stays open while you keep asking, so the next images come right away. It closes when you stop asking for 30 seconds, and on `disconnect()`.

The other printers serve a video stream, when that is turned on on the printer:

```python
if (url := client.camera_stream_url) is not None:
    ...  # An rtsps:// address for a video player. It holds the access code.
```

`client.state.camera_stream_enabled` is `None` for a printer without a video stream, and `False` when the stream is turned off on the printer.

### Image of the model

Most printers can send the image of the plate they print, the one the slicer shows:

```python
if PrinterFeature.PRINT_IMAGE in client.features:
    image = await client.print_image()  # A PNG image, or None
```

It is `None` when the printer has no image for the print job. A `BambuLabConnectionError` means that getting it failed, so try again later. Each call gets the image from the printer again: keep it until `state.job_name` or `state.plate` changes. The printer still has the image of the last print job when that is over.

The A1 and P1 series, and the A2L, do not serve it.

### Errors

`connect()` raises one of these, all subclasses of `BambuLabError`:

| Error                         | Meaning                                                                   |
| ----------------------------- | ------------------------------------------------------------------------- |
| `BambuLabAuthenticationError` | The printer rejected the access code.                                     |
| `BambuLabSerialMismatchError` | The printer at this address has another serial number.                    |
| `BambuLabCertificateError`    | The device at this address has no certificate issued by Bambu Lab.        |
| `BambuLabConnectionError`     | The printer could not be reached, or it did not report its state in time. |

`BambuLabSerialMismatchError` is a `BambuLabCertificateError`, which is a `BambuLabConnectionError`. Catch the specific ones first.

### TLS

A printer serves a certificate that Bambu Lab issued to its serial number. By default, the client only trusts the certificate authorities of Bambu Lab, and checks the serial number in the certificate before it sends the access code.

To decide this yourself, pass your own `ssl.SSLContext` as `ssl_context`.

Creating the default context reads files from disk. The client does that in an executor. To create it yourself, for example to reuse it, call `create_ssl_context(serial)` in an executor.

## What is not in this library

- Anything that goes through the Bambu Lab cloud.
- Starting a print job, and everything else that needs the files on the printer: uploading, and downloading a timelapse.
- Loading and unloading filament, and drying it in an AMS.
- Setting the temperature of one extruder of a printer with two, and switching nozzles.
- What only a few models have, like a laser, a cutter, a door sensor, or an air filter.
- Updating the firmware.

## Changelog & Releases

This repository keeps a change log using [GitHub's releases][releases]
functionality. The format of the log is based on
[Keep a Changelog][keepchangelog].

Releases are based on [Semantic Versioning][semver], and use the format
of `MAJOR.MINOR.PATCH`. In a nutshell, the version will be incremented
based on the following:

- `MAJOR`: Incompatible or major changes.
- `MINOR`: Backwards-compatible new features and enhancements.
- `PATCH`: Backwards-compatible bugfixes and package updates.

## Contributing

This is an active open-source project. We are always open to people who want to
use the code or contribute to it.

We've set up a separate document for our
[contribution guidelines](.github/CONTRIBUTING.md).

Thank you for being involved! :heart_eyes:

## Setting up development environment

This Python project is fully managed using the [uv][uv] dependency manager. But also relies on the use of NodeJS for certain checks during development.

You need at least:

- Python 3.13+
- [uv][uv-install]
- NodeJS 12+ (including NPM)

To install all packages, including all development requirements:

```bash
npm install
uv sync --all-groups
```

As this repository uses the [prek][prek] framework, all changes
are linted and tested with each commit. You can run all checks and tests
manually, using the following command:

```bash
uv run prek run --all-files
```

To run just the Python tests:

```bash
uv run pytest
```

The tests run the client against a fake printer: a small MQTT server over TLS, in `tests/fake_printer.py`. Nothing in the tests is mocked between the client and the network.

## Credits

The protocol of the printers is not documented by Bambu Lab. This library builds on what others found out and wrote down:

- [OpenBambuAPI](https://github.com/Doridian/OpenBambuAPI), the community documentation of the protocol.
- [ha-bambulab](https://github.com/greghesp/ha-bambulab), the custom integration for Home Assistant. The certificate authorities in `src/aiobambulab/certs/bambulab.pem` are the ones of Bambu Lab that this project collected.

This library is not affiliated with or endorsed by Bambu Lab.

## Authors & contributors

The content is by [Joost Lekkerkerker][joostlek].

For a full list of all authors and contributors,
check [the contributor's page][contributors].

## License

MIT License

Copyright (c) 2026 Joost Lekkerkerker

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

[build-shield]: https://github.com/joostlek/python-bambulab/actions/workflows/tests.yaml/badge.svg
[build]: https://github.com/joostlek/python-bambulab/actions
[code-smells]: https://sonarcloud.io/api/project_badges/measure?project=joostlek_python-bambulab&metric=code_smells
[codecov-shield]: https://codecov.io/gh/joostlek/python-bambulab/branch/main/graph/badge.svg
[codecov]: https://codecov.io/gh/joostlek/python-bambulab
[contributors]: https://github.com/joostlek/python-bambulab/graphs/contributors
[joostlek]: https://github.com/joostlek
[keepchangelog]: http://keepachangelog.com/en/1.0.0/
[license-shield]: https://img.shields.io/github/license/joostlek/python-bambulab.svg
[maintenance-shield]: https://img.shields.io/maintenance/yes/2026.svg
[uv-install]: https://docs.astral.sh/uv/getting-started/installation/
[uv]: https://docs.astral.sh/uv/
[prek]: https://prek.j178.dev/
[project-stage-shield]: https://img.shields.io/badge/project%20stage-beta-yellow.svg
[python-versions-shield]: https://img.shields.io/pypi/pyversions/aiobambulab
[releases-shield]: https://img.shields.io/github/release/joostlek/python-bambulab.svg
[releases]: https://github.com/joostlek/python-bambulab/releases
[semver]: http://semver.org/spec/v2.0.0.html
[sonarcloud]: https://sonarcloud.io/summary/new_code?id=joostlek_python-bambulab
[pypi]: https://pypi.org/project/aiobambulab/
