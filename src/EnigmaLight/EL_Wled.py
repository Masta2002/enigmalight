# -*- coding: utf-8 -*-
"""
Finds WLED controllers and switches them off

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.

EnigmaLight is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
"""
import json
import threading
import urllib.request


def getControllers(configfile):
	"""Returns the addresses of all devices with the type wled in a config file"""
	devices = []
	try:
		with open(configfile, encoding="utf-8", errors="replace") as handle:
			for line in handle:
				words = line.split(None, 1)
				if not words or words[0].startswith("#"):
					continue
				if words[0].startswith("["):
					device = {}
					if words[0] == "[device]":
						devices.append(device)
				elif len(words) == 2 and devices:
					device[words[0]] = words[1].strip()
	except OSError as err:
		print("[EnigmaLight] can't read %s: %s" % (configfile, err))
	# the port in the config file is the one for the colors
	addresses = [x.get("output", "").split(":")[0].strip() for x in devices if x.get("type") == "wled"]
	return [x for x in dict.fromkeys(addresses) if x]


def findControllers():
	"""Returns name, address, number of LEDs and the size of a matrix (0 without one) of all controllers"""
	from .EL_ConfigBuilder import COMMON_SCRIPT
	from .EL_Hue import loadScript
	found = []
	for address in loadScript(COMMON_SCRIPT).findServices("_wled"):
		try:
			with urllib.request.urlopen("http://%s/json/info" % address, timeout=3) as answer:  # NOSONAR WLED has no HTTPS
				info = json.loads(answer.read(100000))
			leds = info["leds"]
			matrix = leds.get("matrix") or {}
			found.append({
				"name": str(info.get("name") or "WLED"),
				"address": address,
				"leds": int(leds["count"]),
				"width": int(matrix.get("w", 0)),
				"height": int(matrix.get("h", 0))
			})
		except (AttributeError, KeyError, OSError, TypeError, ValueError) as err:
			print("[EnigmaLight] no information from WLED %s: %s" % (address, err))
	return sorted(found, key=lambda x: x["name"].lower())


def sendOff(address, preset):
	state = {"on": True, "live": False, "ps": preset} if preset else {"on": False}
	try:
		request = urllib.request.Request("http://%s/json/state" % address, json.dumps(state).encode(), {"Content-Type": "application/json"})  # NOSONAR WLED has no HTTPS
		urllib.request.urlopen(request, timeout=3).close()
	except (OSError, ValueError) as err:
		print("[EnigmaLight] can't switch off WLED %s: %s" % (address, err))


def switchOff(configfile, preset=0):
	"""Starts a preset if there is a number. Does not wait for the controllers, returns the threads"""
	threads = [threading.Thread(target=sendOff, args=(x, preset), daemon=True) for x in getControllers(configfile)]
	for thread in threads:
		thread.start()
	return threads
