# -*- coding: utf-8 -*-
"""
EnigmaLight: one file with everything that is needed to help somebody

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import glob
import json
import os
import sys
from time import strftime

from Components.config import config

from . import __version__, TMP_PATH
from .__common__ import getBoxInformation, getLogPath

HUE_SETTINGS = "/etc/enigma2/enigmalight_hue.json"
LAMP_SETTINGS = "/etc/enigma2/enigmalight_lamps.json"
SUPPORT_PATH = "/home/root/logs"  # if no folder is chosen for the logs, /tmp is lost after a restart
MAX_SIZE = 200000
SECRETS = ("key", "clientkey", "fingerprint", "token")


def readEnd(filename):
	try:
		with open(filename, "rb") as handle:
			handle.seek(max(0, os.path.getsize(filename) - MAX_SIZE))
			return handle.read().decode("utf-8", "replace").strip()
	except OSError as err:
		return str(err)


def readLampSettings(filename):
	"""Returns the settings without the keys, and the keys"""
	try:
		with open(filename, encoding="utf-8") as handle:
			settings = json.load(handle)
		secrets = [x.pop(name) for x in [settings] + settings.get("lamps", []) for name in SECRETS if x.get(name)]
		return json.dumps(settings, indent=1, ensure_ascii=False), secrets
	except FileNotFoundError:
		return "", []
	except (OSError, ValueError, AttributeError) as err:
		return str(err), []


def getLogFiles():
	"""The logs of the chosen folder and the ones from before in /tmp"""
	files = []
	for folder in dict.fromkeys((getLogPath(), TMP_PATH)):
		for name in ("enigmalight_gui_crash.txt", "enigmalight_gui.log.old.1", "enigmalight_gui.log", "enigmalight_hue.log.old.1", "enigmalight_hue.log", "enigmalight_lamps.log.old.1", "enigmalight_lamps.log", "enigmalight.log", "enigmalight.log.old.1", "enigmalight.log.old.2"):
			if os.path.isfile(os.path.join(folder, name)):
				files.append(os.path.join(folder, name))
	return files


def getSupportText():
	settings = config.plugins.enigmalight
	hue, secrets = readLampSettings(HUE_SETTINGS)
	lamps, tokens = readLampSettings(LAMP_SETTINGS)
	parts = [("EnigmaLight " + __version__, "\n".join((
		strftime("%Y-%m-%d %H:%M:%S"),
		"Box: %s, %s, %s" % getBoxInformation(),
		"Python: " + sys.version.split()[0],
		"Serial ports: " + (", ".join(sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*"))) or "-")
	)))]
	parts.append(("Image", readEnd("/etc/image-version") if os.path.isfile("/etc/image-version") else readEnd("/etc/issue")))
	parts.append(("Settings", "\n".join("%s = %s" % (name, element.value) for name, element in sorted(settings.dict().items()))))
	if hue:
		parts.append(("Philips Hue", hue))
	if lamps:
		parts.append(("LIFX, Yeelight, Govee, Nanoleaf", lamps))
	for filename in [settings.configfilepath.value] + getLogFiles():
		parts.append((filename, readEnd(filename)))
	text = "\n\n".join("===== %s =====\n%s" % x for x in parts) + "\n"
	for secret in secrets + tokens:
		text = text.replace(str(secret), "***")
	return text


def saveSupportFile():
	"""Returns the name of the new file"""
	folder = getLogPath()
	if folder == TMP_PATH:
		folder = SUPPORT_PATH
	os.makedirs(folder, exist_ok=True)
	filename = os.path.join(folder, strftime("enigmalight_support_%Y%m%d_%H%M%S.txt"))
	with open(filename, "w", encoding="utf-8") as handle:
		handle.write(getSupportText())
	return filename
