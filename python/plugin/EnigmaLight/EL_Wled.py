# -*- coding: utf-8 -*-
"""
Switches WLED controllers off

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


def sendOff(address):
	try:
		request = urllib.request.Request("http://%s/json/state" % address, json.dumps({"on": False}).encode(), {"Content-Type": "application/json"})  # NOSONAR WLED has no HTTPS
		urllib.request.urlopen(request, timeout=3).close()
	except (OSError, ValueError) as err:
		print("[EnigmaLight] can't switch off WLED %s: %s" % (address, err))


def switchOff(configfile):
	"""Does not wait for the controllers"""
	for address in getControllers(configfile):
		threading.Thread(target=sendOff, args=(address,), daemon=True).start()
