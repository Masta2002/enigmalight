# -*- coding: utf-8 -*-
"""
Creates the text of enigmalight.conf from the settings of the config editor.

This module needs nothing from Enigma2, so it can be tested on every computer.

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""

import os
import shlex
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

# More lights take too much time on a receiver
MAX_LIGHTS = 4096

# The first three channels of an Atmolight are the sum channel
ATMO_FIRST_CHANNEL = 4

COLOR_ORDERS = {"0": "rgb", "1": "bgr", "2": "gbr", "3": "grb", "4": "brg", "5": "rbg"}
COLORS = {"r": ("red", "FF0000"), "g": ("green", "00FF00"), "b": ("blue", "0000FF")}

SCRIPTS = "/home/elight-addons/wifilight/"
WIFILIGHT_SCRIPT = SCRIPTS + "wifilight.py"
HUE_SCRIPT = SCRIPTS + "philips_hue/hue.py"
LAMPS_SCRIPT = SCRIPTS + "lamps.py"
COMMON_SCRIPT = SCRIPTS + "elight_common.py"

# These have no strip and their devices are created by their own functions
LAMP_TYPES = ("Philips Hue", "Lamps")

# The place of a Hue lamp and the part of the picture it shows: position, hmin, hmax, vmin, vmax
HUE_AREAS = {
	"left": Light("left", 0, 30, 0, 100),
	"right": Light("right", 70, 100, 0, 100),
	"top": Light("top", 0, 100, 0, 30),
	"bottom": Light("bottom", 0, 100, 70, 100),
	"top-left": Light("left", 0, 40, 0, 50),
	"top-right": Light("right", 60, 100, 0, 50),
	"bottom-left": Light("left", 0, 40, 50, 100),
	"bottom-right": Light("right", 60, 100, 50, 100),
	"all": Light("top", 0, 100, 0, 100)
}


def _(text):
	"""Only marks the text, the editor translates it"""
	return text


class ConfigError(Exception):
	"""The settings can not be written to a working config file"""

	def __init__(self, text, *values):
		Exception.__init__(self, text % values if values else text)
		self.text = text
		self.values = values


def findScript(filename):
	"""Some images only keep the compiled file"""
	return filename + "c" if os.path.isfile(filename + "c") and not os.path.isfile(filename) else filename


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


def buildMatrix(s):
	"""Returns the lights of an area of LEDs, together they show the whole picture"""
	columns = _split(s["matrix_width"])
	rows = _split(s["matrix_height"])
	vertical, horizontal = s["matrix_begin"].split("-")
	if vertical == "bottom":
		rows.reverse()
	if horizontal == "right":
		columns.reverse()
	if s["matrix_lines"] == "rows":
		lines = [[Light("top", *column, *row) for column in columns] for row in rows]
	else:
		lines = [[Light("top", *column, *row) for row in rows] for column in columns]
	if s["matrix_zigzag"]:
		for line in lines[1::2]:
			line.reverse()
	return [light for line in lines for light in line]


def buildLights(s):
	"""
	Returns all lights in the order of the strip.

	The strip is laid out once clockwise around the TV, beginning in the lower left corner. The start point and the
	direction only decide where to enter that ring and which way to walk.
	"""
	if s["layout"] == "matrix":
		return buildMatrix(s)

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
		if s["wifilight_ip"] == "0.0.0.0":
			raise ConfigError(_("The IP address is missing"))
		command = "python3 %s %s %d" % (findScript(WIFILIGHT_SCRIPT), s["wifilight_ip"], s["wifilight_port"])
		return ["name wifilight", "output " + command, "type popen", "interval 100000", "channels 3"]

	device = SERIAL_TYPES.get(kind) or USB_TYPES.get(kind) or UDP_TYPES.get(kind)
	if device is None:
		raise ConfigError(_("Unknown device type: %s"), kind)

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
			raise ConfigError(_("The IP address is missing"))
		lines.append("output %s:%d" % (s["ip"], s["port"]))
		if kind == "UDP" and channels > UDP_CHANNELS:
			raise ConfigError(_("Too many lights: %d of %d channels"), channels, UDP_CHANNELS)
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
			raise ConfigError(_("Too many lights: %d of %d channels"), channels, SEDU_CHANNELS[start])
		channels = SEDU_CHANNELS[start]
		interval = 10000
		lines += ["prefix " + start, "postfix A5", "delayafteropen 1000000"]

	if kind in ("Atmolight", "Karatelight", "Oktolight") and channels > 255:
		raise ConfigError(_("Too many lights: %d of %d channels"), channels, 255)

	return lines + ["interval %d" % interval, "channels %d" % channels]


def hueChannelLight(channel):
	"""The entertainment area knows the place in the room: x from left to right, z from bottom to top, both -1 to 1"""
	left = round(min(70, max(0, (channel["x"] + 1) * 50 - 15)))
	top = round(min(50, max(0, (1 - channel["z"]) * 50 - 25)))
	return Light("left" if channel["x"] < 0 else "right", left, left + 30, top, top + 50)


def buildHueLights(hue):
	"""Returns the lights and the names the script needs, in the same order"""
	if hue["area"]:
		return [hueChannelLight(x) for x in hue["channels"]], [str(x["id"]) for x in hue["channels"]]
	return [HUE_AREAS[place] for lamp, place in hue["lamps"]], [lamp for lamp, place in hue["lamps"]]


def _hueLines(hue):
	if not hue["connected"]:
		raise ConfigError(_("The Hue bridge is not connected"))
	lights, targets = buildHueLights(hue)
	if not lights:
		raise ConfigError(_("The Hue area has no lamps") if hue["area"] else _("No Hue lamp has a place"))
	command = ["python3", findScript(HUE_SCRIPT)]
	if hue["restore"]:
		command.append("--restore")
	if hue["area"]:
		command += ["--area", hue["area"]]
	lines = ["name hue", "output " + " ".join(shlex.quote(x) for x in command + targets), "type popen"]
	return lines + ["interval %d" % (25000 if hue["area"] else 100000), "channels %d" % (len(lights) * 3)], lights


def panelLight(area, panel):
	"""The panels of a lamp divide its part of the picture. x and y are the middle of a panel in the lamp, 0 to 1"""
	size = 0.3  # part of the area one panel shows
	left = area.hmin + (area.hmax - area.hmin) * (1 - size) * panel["x"]
	top = area.vmin + (area.vmax - area.vmin) * (1 - size) * panel["y"]
	return Light(area.position, round(left, 2), round(left + (area.hmax - area.hmin) * size, 2), round(top, 2), round(top + (area.vmax - area.vmin) * size, 2))


def buildLampLights(lamps):
	"""Returns the lights and the names with the number of lights the script needs, in the same order"""
	lights, targets = [], []
	for lamp, place, panels in lamps["lamps"]:
		area = HUE_AREAS[place]
		lights += [panelLight(area, x) for x in panels] or [area]
		targets.append("%s:%d" % (lamp, len(panels) or 1))
	return lights, targets


def _lampLines(lamps):
	lights, targets = buildLampLights(lamps)
	if not lights:
		raise ConfigError(_("No lamp has a place"))
	command = ["python3", findScript(LAMPS_SCRIPT)] + (["--restore"] if lamps["restore"] else []) + targets
	lines = ["name lamps", "output " + " ".join(shlex.quote(x) for x in command), "type popen"]
	return lines + ["interval 50000", "channels %d" % (len(lights) * 3)], lights


def distribute(count):
	"""Returns the LEDs left, top, right and bottom of a strip around a 16:9 TV"""
	top = round(count * 16 / 50)
	side = max(0, (count - 2 * top) // 2)
	return side, top, side, count - top - 2 * side


def buildConfig(s):
	"""Returns the whole file as text. Raises ConfigError if the settings can not work."""
	hue = s.get("hue")  # alone or additional to another device
	lamps = s.get("lamps")
	if s["type"] in LAMP_TYPES:
		lights = []
	elif s["type"] in ("WifiLight", "Ambioder"):
		# one lamp shows the average color of the whole picture
		lights = [Light("top", 0, 100, 0, 100)]
	else:
		lights = buildLights(s)
	if not lights and s["type"] not in LAMP_TYPES:
		raise ConfigError(_("No lights are configured"))
	if len(lights) > MAX_LIGHTS:
		raise ConfigError(_("Too many lights: %d, up to %d are possible"), len(lights), MAX_LIGHTS)

	order = COLOR_ORDERS[s["color_order"]]
	# device, its lights, the order of the colors and the first channel
	devices = []
	if lights:
		devices.append((_deviceLines(s, lights), lights, order, ATMO_FIRST_CHANNEL if s["type"] == "Atmolight" else 1))
	if hue:
		device, hueLights = _hueLines(hue)
		devices.append((device, hueLights, "rgb", 1))
	if lamps:
		device, lampLights = _lampLines(lamps)
		devices.append((device, lampLights, "rgb", 1))

	out = ["[global]", "interface 127.0.0.1", "port 19333", ""]
	for device, lights, colors, channel in devices:
		out += ["[device]"] + device + ["debug off", ""]
	for color in order:
		label, rgb = COLORS[color]
		gamma, blacklevel = s["colors"][color]
		out += [
			"[color]",
			"name " + label,
			"rgb " + rgb,
			"gamma " + formatFloat(gamma),
			"blacklevel " + formatFloat(min(blacklevel, [1, 0])),
			""
		]

	number = 0
	for device, lights, colors, channel in devices:
		name = device[0].split()[1]
		for light in lights:
			number += 1
			out += ["[light]", "position " + light.position, "name " + lightName(number)]
			for color in colors:
				out.append("color %s %s %d" % (COLORS[color][0], name, channel))
				channel += 1
			out += ["hscan %s %s" % (light.hmin, light.hmax), "vscan %s %s" % (light.vmin, light.vmax), ""]

	return "\n".join(out)
