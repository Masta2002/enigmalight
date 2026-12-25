# -*- coding: utf-8 -*-
"""
EnigmaLight Plugin by Speedy1985, 2014

https://github.com/speedy1985

Parts of the code is from DonDavici (c) 2012 and other plugins:
all credits to the coders :-)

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
import os

from Components.ActionMap import ActionMap
from Components.config import config
from Components.Label import Label
from Components.Pixmap import Pixmap

from . import _, PLUGIN_PATH
from .__common__ import logException, setClosest, showMessage
from .EL_ScreenBase import EL_ConfigScreenBase, entry, section

# Order of the values in the profile files
PROFILE = ("saturation", "value", "speed", "valuemax", "valuemin", "saturationmin", "saturationmax", "gamma", "threshold", "autospeed")

PROFILE_PATH = "/etc/enigma2/enigmalight"
ALPHA = "/proc/stb/video/alpha"


def writeProc(filename, value):
	try:
		with open(filename, "w") as handle:
			handle.write(value)
	except OSError as err:
		print("[EnigmaLight] can't write %s: %s" % (filename, err))


class EL_Screen_Tuning(EL_ConfigScreenBase):

	def __init__(self, session, controller):
		EL_ConfigScreenBase.__init__(self, session, controller)
		settings = config.plugins.enigmalight
		self.sliders = (settings.adjustr, settings.adjustg, settings.adjustb)
		self.profileElements = [getattr(settings, name) for name in PROFILE]
		self.profile = settings.presets.value
		self.profiles = {}  # changed ones, name: values. They are written with the other settings
		self.oldService = None
		self.sampleShown = False
		self["txt_green"] = Label(_("Save"))
		self["btn_green"] = Pixmap()
		self["txt_arrows"] = Label(_("Use < > to jump with 10 in slider"))
		self["setupActions"] = ActionMap(["SetupActions", "ColorActions", "EL_Settings"], {
			"green": self.keySave,
			"cancel": self.keyCancel,
			"ok": self.passKey,
			"bouquet_up": self.keyBouquetUp,
			"bouquet_down": self.keyBouquetDown,
			"jumpNextMark": self.keyNext,
			"jumpPreviousMark": self.keyPrev
		}, -2)
		self.setTitle(_("Tuning"))
		self.refreshList()
		self.onClose.append(self.hideSample)
		if settings.sampleBackground.value:
			self.showSample()

	def isStatusBarVisible(self):
		return config.plugins.enigmalight.showstatusbar.value and not config.plugins.enigmalight.showstatusbar_tuning.value

	def getEntries(self):
		settings = config.plugins.enigmalight
		separator = "_" * 120
		entries = [
			section(_("[ Color Tuning ]") + separator),
			entry(_("- Profile:"), settings.presets, _("Profile: \nCreate your own profiles.")),
			entry(_("- Led speed:"), settings.speed),
			entry(_("- Auto speed:"), settings.autospeed),
			entry(_("- Brightness:"), settings.value),
			entry(_("- Minimal Brightness:"), settings.valuemin, _(" Min 0.00 | Max 1.00 | Default 0.00")),
			entry(_("- Maximal Brightness:"), settings.valuemax, _(" Min 0.00 | Max 1.00 | Default 1.00")),
			entry(_("- Saturation 0-20:"), settings.saturation),
			entry(_("- Minimal Saturation 0.00-1.00:"), settings.saturationmin),
			entry(_("- Maximal Saturation 0.00-1.00:"), settings.saturationmax),
			entry(_("- Gamma correction 1-10:"), settings.gamma, _("Gamma correction:\n Set this to 2.2 for default, since this is a default value for movies.")),
			entry(_("- Threshold:"), settings.threshold, _("Threshold:\nFilter/Remove the almost dark pixels, 15 is a nice value.")),
			section(_("[ Color Adjustment, only local ]") + separator),
			entry(_("- Use ColorAdjust Settings:"), settings.use_live_adjust)
		]
		if settings.use_live_adjust.value == "true":
			entries += [
				entry(_("- Adjust RED\t%s") % settings.adjustr.value, settings.adjustr),
				entry(_("- Adjust GREEN\t%s") % settings.adjustg.value, settings.adjustg),
				entry(_("- Adjust BLUE\t%s") % settings.adjustb.value, settings.adjustb)
			]
		entries.append(entry(_("- Show sample pictures:"), settings.sampleBackground))
		if settings.sampleBackground.value:
			entries.append(entry(_("- Sample picture:"), settings.sampleBackground_mvi))
		entries += [
			section(_("[ Blackbar detection]") + separator),
			entry(_("- Remove Blackbars top and bottom:"), settings.blackbar_h, _("Remove horizontal blackbars from lights.")),
			entry(_("- Remove Blackbars left and right:"), settings.blackbar_v, _("Remove vertical blackbars from lights.")),
			entry(_("- Delay before remove:"), settings.blackbar_f, _("Count from 0 to the given number,\nif the black bars are still there then remove them."))
		]
		return entries

	def valueChanged(self):
		settings = config.plugins.enigmalight
		selected = self.getSelected()
		if selected is settings.presets:
			self.loadProfile()
		elif any(selected is x for x in self.profileElements):
			self.profiles[self.profile] = self.getProfileValues()
		elif selected is settings.sampleBackground or selected is settings.sampleBackground_mvi:
			if settings.sampleBackground.value:
				self.showSample()
			else:
				self.hideSample()
		EL_ConfigScreenBase.valueChanged(self)

	#===============================================================================
	# Profiles
	#===============================================================================
	@staticmethod
	def getProfileFile(name):
		"""The own profile, or the one of the package. An update of the package replaces everything in its folders"""
		filename = "custom_%s.profile" % name
		own = os.path.join(PROFILE_PATH, filename)
		return own if os.path.isfile(own) else os.path.join(PLUGIN_PATH, "profiles", filename)

	def getProfileValues(self):
		return [x.value for x in self.profileElements]

	def loadProfile(self):
		self.profile = config.plugins.enigmalight.presets.value
		try:
			values = self.profiles.get(self.profile)
			if values is None:
				with open(self.getProfileFile(self.profile), encoding="utf-8") as handle:
					values = handle.read().strip().split("|")
		except OSError:
			logException()
			showMessage(self.session, _("Can't get settings from profile..."), "W", 10)
			return
		for element, value in zip(self.profileElements, values):
			if not setClosest(element, value):
				element.value = element.default
		self["config"].list = self.getEntries()
		if self.controller.lightsEnabled:
			self.controller.writeSettings()

	def saveProfiles(self):
		try:
			for name, values in self.profiles.items():
				os.makedirs(PROFILE_PATH, exist_ok=True)
				with open(os.path.join(PROFILE_PATH, "custom_%s.profile" % name), "w", encoding="utf-8") as handle:
					handle.write("|".join(values))
		except OSError:
			logException()
			showMessage(self.session, _("Can't write settings to profile..."), "W", 10)

	#===============================================================================
	# Sample pictures
	#===============================================================================
	def showSample(self):
		if not self.sampleShown:
			self.oldService = self.session.nav.getCurrentlyPlayingServiceReference()
			self.session.nav.stopService()
			writeProc(ALPHA, "255")
			self.sampleShown = True
		picture = "%s/mvi/%s.mvi" % (PLUGIN_PATH, config.plugins.enigmalight.sampleBackground_mvi.value)
		# without a function for the end Enigma2 waits for the program
		self.controller.console.ePopen("/usr/bin/showiframe '%s'" % picture, lambda *args: None)

	def hideSample(self):
		if not self.sampleShown:
			return
		self.sampleShown = False
		if self.oldService:
			self.session.nav.playService(self.oldService)
		# The picture may have changed the size of the video window
		for name, value in (("top", "0"), ("left", "0"), ("width", "2d0"), ("height", "240")):
			writeProc("/proc/stb/vmpeg/0/dst_" + name, value)
		try:
			writeProc(ALPHA, str(config.av.osd_alpha.value))
		except (AttributeError, KeyError):
			pass  # not on every receiver

	#===============================================================================
	# Keys
	#===============================================================================
	def keySave(self):
		self.saveProfiles()
		self.saveSettings()
		self.close()

	def keyNext(self):
		self.jump(self.sliders, 10)

	def keyPrev(self):
		self.jump(self.sliders, -10)
