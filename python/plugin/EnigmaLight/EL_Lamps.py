# -*- coding: utf-8 -*-
"""
EnigmaLight: the part of the config editor for LIFX, Yeelight, Govee and Nanoleaf

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
from threading import Event, Thread

from Components.config import config, ConfigSelection

from . import _
from .__common__ import logException
from .EL_ConfigBuilder import HUE_AREAS, LAMPS_SCRIPT
from .EL_Hue import loadScript, POSITIONS
from .EL_ScreenBase import entry, section
from .EL_ThreadHelper import callOnMainThread


class Lamps:
	"""
	The lamps in the network and their places.

	Lamps and places are in the settings file of the script, the rest is in the settings of Enigma2.
	show is called with a text during the search, changed after that.
	"""

	def __init__(self, show, changed):
		self.show = show
		self.changed = changed
		self.script = None
		self.stopped = None
		self.settings = {}
		self.positions = {}
		self.connection = ConfigSelection(choices=[("", " ")])

	def load(self):
		"""Only when the lamps are used"""
		if self.script is None:
			self.script = loadScript(LAMPS_SCRIPT)
			self.settings = self.script.loadSettings()
			self.createElements()

	def getLamps(self):
		return self.settings.get("lamps", [])

	def createElements(self):
		places = self.settings.get("positions", {})
		valid = [x[0] for x in POSITIONS]
		self.positions = {}
		for lamp in self.getLamps():
			place = places.get(lamp["id"], "off")
			self.positions[lamp["id"]] = ConfigSelection(default=place if place in valid else "off", choices=POSITIONS)
		text = _("%d found") % len(self.getLamps()) if self.getLamps() else _("press OK")
		self.connection = ConfigSelection(choices=[("", text)])

	def getEntries(self):
		settings = config.plugins.enigmalight
		entries = [
			section("[ LIFX, Yeelight, Govee, Nanoleaf ]"),
			entry(_("- IP address (0.0.0.0 = search):"), settings.lamps_ip),
			entry(_("- Search the lamps:"), self.connection)
		]
		if self.getLamps():
			entries += [entry("- %s:" % x["name"], self.positions[x["id"]]) for x in self.getLamps()]
			entries.append(entry(_("- When the lights go off:"), settings.lamps_restore))
		return entries

	def getBuilderSettings(self):
		lamps = []
		for lamp in self.getLamps():
			place = self.positions[lamp["id"]].value
			if place in HUE_AREAS and (lamp["kind"] != "nanoleaf" or lamp.get("panels")):
				lamps.append((lamp["id"], place, lamp.get("panels", [])))
		return {"lamps": lamps, "restore": config.plugins.enigmalight.lamps_restore.value == "restore"}

	def save(self):
		if self.getLamps():
			self.settings["positions"] = {name: element.value for name, element in self.positions.items()}
			self.script.saveSettings(self.settings)

	#===============================================================================
	# Search
	#===============================================================================
	def connect(self):
		if self.stopped is not None:
			return  # already running
		self.save()
		self.stopped = Event()
		address = config.plugins.enigmalight.lamps_ip.getText()
		self.show(_("Searching the lamps..."))
		Thread(target=self.searchThread, args=("" if address == "0.0.0.0" else address, dict(self.settings), self.stopped), daemon=True).start()

	def searchThread(self, address, settings, stopped):
		def progress(seconds):
			callOnMainThread(self.showProgress, stopped, seconds)

		result = None
		text = "-"
		try:
			result = self.script.search(address, settings, progress, stopped.is_set)
		except (self.script.LampError, OSError) as err:
			text = str(err)
		except Exception:
			logException()
		callOnMainThread(self.searchFinished, stopped, result, text)

	def showProgress(self, stopped, seconds):
		if not stopped.is_set():
			self.show(_("Hold the power button of the Nanoleaf for 7 seconds now (%d s)") % seconds)

	def searchFinished(self, stopped, result, text):
		if stopped.is_set():
			return  # the screen was closed
		self.stopped = None
		if result:
			found = result.pop("found", 0)
			unpaired = result.pop("unpaired", 0)
			self.settings = result
			self.createElements()
			try:
				self.save()
				text = _("%d lamps found") % found
				if unpaired:
					text += "\n" + _("The button of the Nanoleaf was not pressed")
				elif not found:
					text += "\n" + _("Yeelight and Govee: switch on LAN Control in the app")
			except OSError as err:
				text = str(err)
		self.show(text)
		self.changed()

	def close(self):
		if self.stopped is not None:
			self.stopped.set()
			self.stopped = None
