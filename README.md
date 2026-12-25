# EnigmaLight

Ambient light for Enigma2 receivers: the LEDs behind the TV show the colors of the picture.

- **Program** `enigmalight` (C++, `src/`): reads the picture with `grab`, calculates the colors and sends them to the LED controller. It is also a server for other boblight clients
- **Plugin** (Python 3, `python/plugin/EnigmaLight/`): switches the lights, tunes the colors, creates the configuration

## Supported controllers

| Connection | Controllers |
|---|---|
| Network | WLED, all controllers that accept raw RGB bytes over UDP, WifiLight/LimitlessLED, Philips Hue |
| USB, serial | Adalight/Momo, WLED (as Adalight with 115200 baud), Atmolight, Oktolight, Karatelight, Sedulight, Dioder, LTBL, AmbiODer |
| USB | iBelight, Lightpack |

## First steps

1. Open the plugin and choose **Config Editor**
2. Choose the controller and the number of LEDs, the yellow key starts a test with red, green and blue
3. Save with the green key, the file is `/etc/enigmalight.conf`. The old one is kept as `/etc/enigmalight.conf.bak`

Samples for special setups, for example two controllers at the same time, are in `/home/elight-addons/config_samples`.
A `boblight.conf` can be used too.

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
in `/etc/enigma2/enigmalight_hue.json`, the log is `enigmalight_hue.log`.

**One key of the remote control:** put the entry *EnigmaLight | on/off* on a key in the hotkey settings.

**Web remote:** can be switched on in the settings, the address is `http://<receiver>:<port>`. There is no password,
everybody in the network can use it.

## Logs

The folder for all logs is chosen in the settings, *Debug logs*: `/tmp/enigmalight`, `/hdd/enigmalight` or `/home/root/logs`.
*Save logs for support* writes the logs, the settings and the configuration into one file, without the keys of the Hue bridge.

## Build

```sh
autoreconf -i
./configure
make
```

libusb 1.0 is needed. The receiver needs `grab` (aio-grab).

## Translations

`locale/EnigmaLight.pot` has all texts, the compiled `.mo` files have to be committed too:

```sh
msgfmt --check -o EnigmaLight.mo EnigmaLight.po
```

## License

GPLv3 or later, see [LICENSE](LICENSE). Copyright (C) 2015 Martijn Vos.
Some parts of the code were taken from aio-grab and boblight.
