# -*- coding: utf-8 -*-
"""
The own color profiles

EnigmaLight Plugin by Speedy1985, 2014

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import os

from . import PLUGIN_PATH

# Order of the values in the profile files
PROFILE = ("saturation", "value", "speed", "valuemax", "valuemin", "saturationmin", "saturationmax", "gamma", "threshold", "autospeed")

PROFILE_PATH = "/etc/enigma2/enigmalight"


def getProfileFile(name):
	"""The own profile, or the one of the package. An update of the package replaces everything in its folders"""
	filename = "custom_%s.profile" % name
	own = os.path.join(PROFILE_PATH, filename)
	return own if os.path.isfile(own) else os.path.join(PLUGIN_PATH, "profiles", filename)


def readProfile(name):
	"""Returns name of the setting: value as text. Raises OSError"""
	with open(getProfileFile(name), encoding="utf-8") as handle:
		return dict(zip(PROFILE, handle.read().strip().split("|")))


def writeProfile(name, values):
	"""values in the order of PROFILE. Raises OSError"""
	os.makedirs(PROFILE_PATH, exist_ok=True)
	with open(os.path.join(PROFILE_PATH, "custom_%s.profile" % name), "w", encoding="utf-8") as handle:
		handle.write("|".join(values))
