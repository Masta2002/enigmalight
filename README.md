# <p align="center">EnigmaLight for Enigma2 (E²)</p>

Ambient light for Enigma2 receivers: the LEDs behind the TV show the colors of the picture.

- **Program** `enigmalight` (C++, `src/`): reads the picture with `grab`, calculates the colors and sends them to the LED controllers. It is also a server for other boblight clients
- **Plugin** (Python 3, `python/plugin/EnigmaLight/`): switches the lights, tunes the colors, creates the configuration
- **Scripts** (`elight-addons/`): Philips Hue and WifiLight lamps, sample configurations

Package: `enigma2-plugin-extensions-enigmalight`

---

## Features

- **Dynamic:** the lights follow the picture, with the detection of black bars, 3D modes and a delay for slow TVs
- **Moodlamp:** static color, color fader or rainbow, also possible in standby
- **Config editor:** creates `/etc/enigmalight.conf` for all supported controllers and tests the colors
- **Tuning:** brightness, saturation, gamma, speed, threshold and color adjustment with 7 profiles, every change is visible at once
- **Timer:** switches the lights on and off. The start and the end are not missed if the receiver was off or in standby
- **Network:** the lights can be connected to another receiver or computer with EnigmaLight or boblight
- **Web remote** for the browser
- **Several controllers** at the same time, for example a strip and Philips Hue lamps
- Skins for HD, FHD and WQHD. German is complete, French and Russian partly

## Supported controllers

| Connection | Controllers |
|---|---|
| Network | WLED, all controllers that accept raw RGB bytes over UDP, WifiLight/LimitlessLED, Philips Hue |
| USB, serial | Adalight/Momo, WLED (as Adalight with 115200 baud), Atmolight, Oktolight, Karatelight, Sedulight, AmbiODer |
| USB | iBelight, Lightpack |

Dioder and LTBL work with a configuration file that is written by hand.

## First steps

1. Open the plugin and choose **Config Editor**
2. Choose the controller and the number of LEDs, the yellow key starts a test with red, green and blue
3. Save with the green key, the file is `/etc/enigmalight.conf`. The old one is kept as `/etc/enigmalight.conf.bak`

Samples for special setups, for example two controllers at the same time, are in `/home/elight-addons/config_samples`.
A `boblight.conf` can be used too. The key `adjust` in a `[color]` section has no effect, use *Tuning* for it.

**WLED:** nothing has to be set up in WLED for the network, it listens on port 21324. The number of LEDs and the color
order are set in WLED. Switch off the transitions there, otherwise the lights are slow.
WLED is switched off together with the lights, this can be changed in the settings.

**Philips Hue:** choose the device type *Philips Hue*, or *Also use Philips Hue lamps* together with another controller.
Press OK on *Connect the bridge* and then the button on the bridge. There are two modes:

- *Normal*: every lamp gets a place at the TV. The bridge accepts about 10 commands per second for all lamps together, so
  this is good for one to three lamps
- *Entertainment*: create an entertainment area in the Hue app first. The place of the lamps comes from the app and they
  follow every picture

The square bridge with current software is needed, not the round one of the first generation. The keys of the bridge are
in `/etc/enigma2/enigmalight_hue.json`. The lamps can be switched off or get their old color back at the end.

**One key of the remote control:** put the entry *EnigmaLight | on/off* on a key in the hotkey settings.

**Web remote:** can be switched on in the settings, the address is `http://<receiver>:<port>`, the port is 1414 if it is
not changed. There is no password, everybody in the network can use it.

## If something does not work

- The status line shows *No connection* and the name of a device that does not work. The program tries it again every
  10 seconds, the other devices go on
- Key **0** in the main menu stops the program if it hangs
- **Logs:** the folder is chosen in the settings, *Debug logs*: `/tmp/enigmalight`, `/hdd/enigmalight` or
  `/home/root/logs`. The lights have to be started again after a change. `enigmalight.log` is from the program,
  `enigmalight_gui.log` from the plugin and `enigmalight_hue.log` from the Hue script
- *Save logs for support* writes the logs, the settings and the configuration into one file, without the keys of the Hue
  bridge

## Command line

```sh
enigmalight -m 2 -c /etc/enigmalight.conf    # dynamic, -h shows all options
enigmalight -m 2 -s 192.168.1.20:19333       # use the lights of another EnigmaLight or boblight
```

## Build

```sh
autoreconf -i
./configure
make
```

libusb 1.0 is needed. The receiver needs `grab` (aio-grab).

## Translations

`python/plugin/EnigmaLight/locale/EnigmaLight.pot` has all texts, the compiled `.mo` files have to be committed too:

```sh
msgfmt --check -o EnigmaLight.mo EnigmaLight.po
```

---

<div align="center">
<table>
  <tr>
    <td><b>🏗️ Build</b></td>
    <td>
      <a href="https://github.com/oe-mirrors/enigmalight/actions/workflows/build.yml"><img alt="Build" src="https://github.com/oe-mirrors/enigmalight/actions/workflows/build.yml/badge.svg"></a>
      <a href="https://github.com/oe-mirrors/enigmalight/actions/workflows/compile.yml"><img alt="Compile" src="https://github.com/oe-mirrors/enigmalight/actions/workflows/compile.yml/badge.svg"></a>
      <a href="https://github.com/oe-mirrors/enigmalight/actions/workflows/pylint.yml"><img alt="Lint" src="https://github.com/oe-mirrors/enigmalight/actions/workflows/pylint.yml/badge.svg"></a>
      <a href="https://github.com/oe-mirrors/enigmalight/actions/workflows/ruff.yml"><img alt="Ruff" src="https://github.com/oe-mirrors/enigmalight/actions/workflows/ruff.yml/badge.svg"></a>
    </td>
  </tr>
  <tr>
    <td><b>🔍 Code quality</b></td>
    <td>
      <a href="https://sonarcloud.io/summary/new_code?id=oe-mirrors_enigmalight"><img alt="Quality Gate" src="https://sonarcloud.io/api/project_badges/measure?project=oe-mirrors_enigmalight&metric=alert_status"></a>
      <a href="https://sonarcloud.io/summary/new_code?id=oe-mirrors_enigmalight"><img alt="Reliability" src="https://sonarcloud.io/api/project_badges/measure?project=oe-mirrors_enigmalight&metric=reliability_rating"></a>
      <a href="https://sonarcloud.io/summary/new_code?id=oe-mirrors_enigmalight"><img alt="Security" src="https://sonarcloud.io/api/project_badges/measure?project=oe-mirrors_enigmalight&metric=security_rating"></a>
      <a href="https://sonarcloud.io/summary/new_code?id=oe-mirrors_enigmalight"><img alt="Maintainability" src="https://sonarcloud.io/api/project_badges/measure?project=oe-mirrors_enigmalight&metric=sqale_rating"></a>
      <br>
      <a href="https://sonarcloud.io/summary/new_code?id=oe-mirrors_enigmalight"><img alt="Bugs" src="https://sonarcloud.io/api/project_badges/measure?project=oe-mirrors_enigmalight&metric=bugs"></a>
      <a href="https://sonarcloud.io/summary/new_code?id=oe-mirrors_enigmalight"><img alt="Vulnerabilities" src="https://sonarcloud.io/api/project_badges/measure?project=oe-mirrors_enigmalight&metric=vulnerabilities"></a>
      <a href="https://sonarcloud.io/summary/new_code?id=oe-mirrors_enigmalight"><img alt="Code smells" src="https://sonarcloud.io/api/project_badges/measure?project=oe-mirrors_enigmalight&metric=code_smells"></a>
      <a href="https://sonarcloud.io/summary/new_code?id=oe-mirrors_enigmalight"><img alt="Duplicated lines" src="https://sonarcloud.io/api/project_badges/measure?project=oe-mirrors_enigmalight&metric=duplicated_lines_density"></a>
      <a href="https://sonarcloud.io/summary/new_code?id=oe-mirrors_enigmalight"><img alt="Lines of code" src="https://sonarcloud.io/api/project_badges/measure?project=oe-mirrors_enigmalight&metric=ncloc"></a>
    </td>
  </tr>
  <tr>
    <td><b>📈 Activity</b></td>
    <td>
      <a href="https://github.com/oe-mirrors/enigmalight/commits"><img alt="Last commit" src="https://img.shields.io/github/last-commit/oe-mirrors/enigmalight"></a>
      <a href="https://github.com/oe-mirrors/enigmalight/commits"><img alt="Commits per year" src="https://img.shields.io/github/commit-activity/y/oe-mirrors/enigmalight.svg?label=commits%2Fyear"></a>
      <a href="https://github.com/oe-mirrors/enigmalight/graphs/contributors"><img alt="Contributors" src="https://img.shields.io/github/contributors/oe-mirrors/enigmalight?style=flat"></a>
    </td>
  </tr>
  <tr>
    <td><b>🧾 Project</b></td>
    <td>
      <a href="LICENSE"><img alt="License GPLv3" src="https://img.shields.io/badge/License-GPLv3-blue.svg"></a>
      <img alt="Platform Enigma2" src="https://img.shields.io/badge/Platform-Enigma2-orange.svg">
      <a href="https://python.org"><img alt="Python 3" src="https://img.shields.io/badge/Python-3.x-darkviolet.svg?style=flat"></a>
      <img alt="C++" src="https://img.shields.io/badge/C%2B%2B-daemon-blue.svg?style=flat">
    </td>
  </tr>
</table>
</div>

---

## License

GPLv3 or later, see [LICENSE](LICENSE). Copyright (C) 2015 Martijn Vos.

## Credits

- Created by **Speedy1985** (Martijn Vos) and **Oktay Oeztueter**
- Based on boblight by **Bob Loosen**, some parts of the code were taken from aio-grab
- All contributors, translators and testers
