# -*- coding: utf-8 -*-
"""
EnigmaLight: the Philips Hue part of the config editor

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import importlib.util
import os
import sys
from threading import Event, Thread

from Components.config import config, ConfigSelection

from . import _
from .__common__ import logException
from .EL_ConfigBuilder import COMMON_SCRIPT, findScript, HUE_AREAS, HUE_SCRIPT
from .EL_ScreenBase import entry, section
from .EL_ThreadHelper import callOnMainThread

POSITIONS = [
	("off", _("not used")),
	("left", _("left")),
	("right", _("right")),
	("top", _("top")),
	("bottom", _("bottom")),
	("top-left", _("top left")),
	("top-right", _("top right")),
	("bottom-left", _("bottom left")),
	("bottom-right", _("bottom right")),
	("all", _("whole picture"))
]


def loadScript(filename):
	"""The scripts that send the colors to the lamps also know how to find and connect them"""
	folder = os.path.dirname(COMMON_SCRIPT)
	if folder not in sys.path:
		sys.path.append(folder)  # they share a module
	filename = findScript(filename)
	spec = importlib.util.spec_from_file_location("enigmalight_" + os.path.basename(filename).split(".")[0], filename)
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	return module


class Hue:
	"""
	The connection to the bridge and the places of the lamps.

	Keys, lamps and places are in the settings file of the script, the rest is in the settings of Enigma2.
	show is called with a text while the bridge is connected, changed after that.
	"""

	def __init__(self, show, changed):
		self.show = show
		self.changed = changed
		self.script = None
		self.stopped = None
		self.settings = {}
		self.positions = {}
		self.area = ConfigSelection(choices=[("", " ")])
		self.connection = ConfigSelection(choices=[("", " ")])

	def load(self):
		"""Only when the lamps are used"""
		if self.script is None:
			self.script = loadScript(HUE_SCRIPT)
			self.settings = self.script.loadSettings()
			self.createElements()

	def createElements(self):
		settings = self.settings
		places = settings.get("positions", {})
		valid = [x[0] for x in POSITIONS]
		self.positions = {}
		for lamp in settings.get("lamps", []):
			place = places.get(lamp["id"], "off")
			self.positions[lamp["id"]] = ConfigSelection(default=place if place in valid else "off", choices=POSITIONS)
		areas = [(x["id"], x["name"]) for x in settings.get("areas", [])]
		area = settings.get("area")
		if area not in [x[0] for x in areas]:
			area = areas[0][0] if areas else ""
		self.area = ConfigSelection(default=area, choices=areas or [("", _("none, create it in the Hue app"))])
		text = "%s (%s)" % (settings.get("name") or "Philips Hue", settings.get("address")) if settings.get("key") else _("press OK")
		self.connection = ConfigSelection(choices=[("", text)])

	def isEntertainment(self):
		return config.plugins.enigmalight.hue_mode.value == "entertainment"

	def getEntries(self):
		settings = config.plugins.enigmalight
		entries = [
			section(_("[ Philips Hue ]")),
			entry(_("- IP address (0.0.0.0 = search):"), settings.hue_ip),
			entry(_("- Connect the bridge:"), self.connection)
		]
		if self.settings.get("key"):
			entries.append(entry(_("- Mode:"), settings.hue_mode))
			if self.isEntertainment():
				entries.append(entry(_("- Entertainment area:"), self.area))
			else:
				entries += [entry("- %s:" % x["name"], self.positions[x["id"]]) for x in self.settings.get("lamps", [])]
			entries.append(entry(_("- When the lights go off:"), settings.hue_restore))
		return entries

	def getBuilderSettings(self):
		lamps, channels = [], []
		if self.isEntertainment():
			channels = [x["channels"] for x in self.settings.get("areas", []) if x["id"] == self.area.value]
			channels = channels[0] if channels else []
		else:
			lamps = [(x["id"], self.positions[x["id"]].value) for x in self.settings.get("lamps", [])]
			lamps = [x for x in lamps if x[1] in HUE_AREAS]
		return {
			"connected": bool(self.settings.get("key")),
			"area": self.area.value if self.isEntertainment() else "",
			"lamps": lamps,
			"channels": channels,
			"restore": config.plugins.enigmalight.hue_restore.value == "restore"
		}

	def save(self):
		if self.settings.get("key"):
			self.settings["positions"] = {name: element.value for name, element in self.positions.items()}
			self.settings["area"] = self.area.value
			self.script.saveSettings(self.settings)

	#===============================================================================
	# Connect the bridge
	#===============================================================================
	def connect(self):
		if self.stopped is not None:
			return  # already running
		self.save()
		self.stopped = Event()
		address = config.plugins.enigmalight.hue_ip.getText()
		self.show(_("Looking for the Hue bridge..."))
		Thread(target=self.connectThread, args=("" if address == "0.0.0.0" else address, dict(self.settings), self.stopped), daemon=True).start()

	def connectThread(self, address, settings, stopped):
		def progress(seconds):
			callOnMainThread(self.showProgress, stopped, seconds)

		text = None
		result = None
		try:
			result = self.script.connect(address, settings, progress, stopped.is_set)
		except self.script.ButtonNotPressed:
			text = _("The button on the Hue bridge was not pressed")
		except (self.script.HueError, OSError) as err:
			text = _("The Hue bridge can't be connected:\n%s") % err
		except Exception:
			logException()
			text = _("The Hue bridge can't be connected:\n%s") % "-"
		callOnMainThread(self.connectFinished, stopped, result, text)

	def showProgress(self, stopped, seconds):
		if not stopped.is_set():
			self.show(_("Press the button on the Hue bridge now (%d s)") % seconds)

	def connectFinished(self, stopped, result, text):
		if stopped.is_set():
			return  # the screen was closed
		self.stopped = None
		if result:
			self.settings = result
			self.createElements()
			try:
				self.save()
				text = _("Connected: %d lamps, %d entertainment areas") % (len(result.get("lamps", [])), len(result.get("areas", [])))
			except OSError as err:
				text = str(err)
		self.show(text)
		self.changed()

	def close(self):
		if self.stopped is not None:
			self.stopped.set()
			self.stopped = None
