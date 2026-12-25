# -*- coding: utf-8 -*-
"""
Creates the text of enigmalight.conf from the settings of the config editor.

This module needs nothing from Enigma2, so it can be tested on every computer.

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""

from collections import namedtuple

# position: left, top, right or bottom; the scan ranges are percent of the picture
Light = namedtuple("Light", "position hmin hmax vmin vmax")

# Device types of the editor and the type name the daemon knows
SERIAL_TYPES = {
	"Adalight/Momo": "momo",
	"Atmolight": "atmo",
	"Karatelight": "karate",
	"Oktolight": "karate",
	"Sedulight 5A A0 A5": "momo",
	"Sedulight 5A A1 A5": "momo",
	"Sedulight 5A A2 A5": "momo",
	"Sedulight 5A B0 A5": "momo",
	"Ambioder": "ambioder",
}
USB_TYPES = {
	"Lightpack1": "lightpack",
	"Lightpack2": "lightpack",
	"iBelight": "ibelight",
}
UDP_TYPES = {
	"WLED": "wled",
	"UDP": "udpraw",
}
INTERVALS = {"wled": 25000, "udpraw": 25000, "momo": 20000, "atmo": 16000, "karate": 16000, "ambioder": 20000, "lightpack": 20000, "ibelight": 20000}

# The Sedulight protocols always transfer this number of channels
SEDU_CHANNELS = {"5A A0": 96, "5A A1": 256, "5A A2": 512, "5A B0": 768}

# One raw packet has to fit into a network packet, WLED gets more than one packet
UDP_CHANNELS = 1470

# The first three channels of an Atmolight are the sum channel
ATMO_FIRST_CHANNEL = 4

COLOR_ORDERS = {"0": "rgb", "1": "bgr", "2": "gbr", "3": "grb", "4": "brg", "5": "rbg"}
COLORS = {"r": ("red", "FF0000"), "g": ("green", "00FF00"), "b": ("blue", "0000FF")}

WIFILIGHT_COMMAND = "python3 /home/elight-addons/wifilight/wifilight.py"


class ConfigError(Exception):
	"""The settings can not be written to a working config file"""


def formatFloat(value):
	"""[0, 5] is shown as 0.05 in the editor, so it has to be 0.05 in the file"""
	return "%d.%02d" % (value[0], value[1])


def adalightPrefix(leds):
	high, low = ((leds - 1) >> 8) & 0xFF, (leds - 1) & 0xFF
	return " ".join("%02X" % x for x in (*b"Ada", high, low, high ^ low ^ 0x55))


def lightName(number):
	"""The daemon wants exactly 3 characters: 1XX, 25X, 300. From 1000 on: A00, A01 ..."""
	if number < 1000:
		return str(number).ljust(3, "X")
	number -= 1000
	digits = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
	return chr(ord("A") + number // 1296) + digits[number // 36 % 36] + digits[number % 36]


def _split(count, start=0.0, end=100.0):
	step = (end - start) / count if count else 0
	return [(round(start + step * i, 2), round(start + step * (i + 1), 2)) for i in range(count)]


def buildLights(s):
	"""
	Returns all lights in the order of the strip.

	The strip is laid out once clockwise around the TV, beginning in the lower left corner. The start point and the
	direction only decide where to enter that ring and which way to walk.
	"""
	left = [Light("left", 0, s["scanl"], a, b) for a, b in reversed(_split(s["left"]))]
	top = [Light("top", a, b, 0, s["scant"]) for a, b in _split(s["top"])]
	right = [Light("right", 100 - s["scanr"], 100, a, b) for a, b in _split(s["right"])]

	if s["floorstand"]:
		gap = s["bottom_center"]
		step = 100.0 / max(1, s["bottom_left"] + gap + s["bottom_right"])
		bottomLeft = _split(s["bottom_left"], 0.0, step * s["bottom_left"])
		bottomRight = _split(s["bottom_right"], 100.0 - step * s["bottom_right"], 100.0)
		bottom = bottomLeft + bottomRight
		# the middle is the gap
		middle = len(bottomRight) if s["clockwise"] else len(bottomLeft)
	else:
		bottom = _split(s["bottom"])
		middle = len(bottom) // 2
	bottom = [Light("bottom", a, b, 100 - s["scanb"], 100) for a, b in reversed(bottom)]

	sides = {"left": left, "top": top, "right": right, "bottom": bottom}
	order = ["left", "top", "right", "bottom"]
	if not s["clockwise"]:
		order = ["left", "bottom", "right", "top"]
		for lights in sides.values():
			lights.reverse()

	side = s["begin"].split("-")[0]
	index = order.index(side)
	ring = [light for name in order[index:] + order[:index] for light in sides[name]]
	if s["begin"].startswith("bottom-middle"):
		ring = ring[middle:] + ring[:middle]
	return ring


def _deviceLines(s, lights):
	kind = s["type"]
	channels = len(lights) * 3

	if kind == "WifiLight":
		return ["name wifilight", "output " + WIFILIGHT_COMMAND, "type popen", "interval 100000", "channels 3"]

	device = SERIAL_TYPES.get(kind) or USB_TYPES.get(kind) or UDP_TYPES.get(kind)
	if device is None:
		raise ConfigError("Unknown device type: %s" % kind)

	lines = ["name ambilight", "type " + device]
	interval = INTERVALS[device]

	if kind in USB_TYPES:
		if kind == "Lightpack2":
			if s["serial"]:
				lines.append("serial " + s["serial"])
		elif kind == "Lightpack1":
			# 0 = take the first device
			if s["bus"]:
				lines.append("bus %d" % s["bus"])
			if s["address"]:
				lines.append("address %d" % s["address"])
	elif kind in UDP_TYPES:
		if s["ip"] == "0.0.0.0":
			raise ConfigError("The IP address is missing")
		lines.append("output %s:%d" % (s["ip"], s["port"]))
		if kind == "UDP" and channels > UDP_CHANNELS:
			raise ConfigError("Too many lights: %d of %d channels" % (channels, UDP_CHANNELS))
	else:
		lines.append("output " + s["output"])
		lines.append("rate %d" % s["rate"])

	if kind == "Adalight/Momo":
		lines.append("prefix " + adalightPrefix(len(lights)))
	elif kind == "Atmolight":
		channels += ATMO_FIRST_CHANNEL - 1
	elif kind == "Ambioder":
		lines.append("precision %d" % max(1, s["precision"]))
	elif kind.startswith("Sedulight"):
		start = kind[len("Sedulight "):len("Sedulight 5A A0")]
		if channels > SEDU_CHANNELS[start]:
			raise ConfigError("Too many lights: %d of %d channels" % (channels, SEDU_CHANNELS[start]))
		channels = SEDU_CHANNELS[start]
		interval = 10000
		lines += ["prefix " + start, "postfix A5", "delayafteropen 1000000"]

	if kind in ("Atmolight", "Karatelight", "Oktolight") and channels > 255:
		raise ConfigError("Too many lights: %d of %d channels" % (channels, 255))

	return lines + ["interval %d" % interval, "channels %d" % channels]


def buildConfig(s):
	"""Returns the whole file as text. Raises ConfigError if the settings can not work."""
	if s["type"] in ("WifiLight", "Ambioder"):
		# one lamp shows the average color of the whole picture
		lights = [Light("top", 0, 100, 0, 100)]
	else:
		lights = buildLights(s)
	if not lights:
		raise ConfigError("No lights are configured")

	out = ["[global]", "interface 127.0.0.1", "port 19333", "", "[device]"]
	device = _deviceLines(s, lights)
	out += device + ["debug off", ""]
	name = device[0].split()[1]

	order = COLOR_ORDERS[s["color_order"]]
	for color in order:
		label, rgb = COLORS[color]
		gamma, adjust, blacklevel = s["colors"][color]
		out += [
			"[color]",
			"name " + label,
			"rgb " + rgb,
			"gamma " + formatFloat(gamma),
			"adjust " + formatFloat(min(adjust, [1, 0])),
			"blacklevel " + formatFloat(min(blacklevel, [1, 0])),
			""
		]

	channel = ATMO_FIRST_CHANNEL if s["type"] == "Atmolight" else 1
	for number, light in enumerate(lights, 1):
		out += ["[light]", "position " + light.position, "name " + lightName(number)]
		for color in order:
			out.append("color %s %s %d" % (COLORS[color][0], name, channel))
			channel += 1
		out += ["hscan %s %s" % (light.hmin, light.hmax), "vscan %s %s" % (light.vmin, light.vmax), ""]

	return "\n".join(out)
