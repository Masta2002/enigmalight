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
from Components.ActionMap import ActionMap
from Components.config import config
from Components.Label import Label
from Components.Pixmap import Pixmap

from . import _, PLUGIN_PATH
from .__common__ import logException, setClosest, showMessage
from .EL_Profiles import PROFILE, readProfile, writeProfile
from .EL_ScreenBase import EL_ConfigScreenBase, entry, section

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
		self["txt_red"] = Label(_("Close"))
		self["btn_red"] = Pixmap()
		self["txt_green"] = Label(_("Save"))
		self["btn_green"] = Pixmap()
		self["txt_arrows"] = Label(_("< > steps of 10"))
		self["setupActions"] = ActionMap(["SetupActions", "ColorActions", "EL_Settings"], {
			"green": self.keySave,
			"red": self.keyCancel,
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
		self.onClose.append(self.endTuning)
		self.controller.setTuning(True)
		if settings.sampleBackground.value:
			self.showSample()

	def isStatusBarVisible(self):
		return config.plugins.enigmalight.showstatusbar.value and not config.plugins.enigmalight.showstatusbar_tuning.value

	def getEntries(self):
		settings = config.plugins.enigmalight
		entries = [
			section(_("[ Color Tuning ]")),
			entry(_("- Profile:"), settings.presets, _("Profile: \nCreate your own profiles.")),
			entry(_("- Led speed:"), settings.speed, _("How fast the lights follow the picture. 100 = at once, a low value is calmer.")),
			entry(_("- Auto speed:"), settings.autospeed, _("Big changes of the picture are shown faster than small ones. 0 = off, a high value is faster.")),
			entry(_("- Brightness:"), settings.value, _("Makes all colors brighter or darker. 1.0 = like the picture, 2.0 = twice as bright.")),
			entry(_("- Minimal Brightness:"), settings.valuemin, _("The lights are never darker than this, not even in dark scenes. Default 0.00")),
			entry(_("- Maximal Brightness:"), settings.valuemax, _("The lights are never brighter than this. Default 1.0")),
			entry(_("- Saturation 0-20:"), settings.saturation, _("How strong the colors are. 0 = only white and gray, 1.0 = like the picture, more = stronger colors.")),
			entry(_("- Minimal Saturation 0.00-1.00:"), settings.saturationmin, _("The colors are never paler than this. With a high value even gray gets a color. Default 0.00")),
			entry(_("- Maximal Saturation 0.00-1.00:"), settings.saturationmax, _("The colors are never stronger than this, a low value gives soft colors. Default 1.0")),
			entry(_("- Gamma correction 1-10:"), settings.gamma, _("Gamma correction:\n Set this to 2.2 for default, since this is a default value for movies.")),
			entry(_("- Threshold:"), settings.threshold, _("Threshold:\nFilter/Remove the almost dark pixels, 15 is a nice value.")),
			section(_("[ Color Adjustment, only local ]")),
			entry(_("- Use ColorAdjust Settings:"), settings.use_live_adjust, _("Manual: set red, green and blue yourself if white does not look white. Only for the lights of this receiver."))
		]
		if settings.use_live_adjust.value == "true":
			entries += [
				entry(_("- Adjust RED\t%s") % settings.adjustr.value, settings.adjustr, _("255 = full, less takes this color back. Example: white looks blue, then lower blue.")),
				entry(_("- Adjust GREEN\t%s") % settings.adjustg.value, settings.adjustg, _("255 = full, less takes this color back. Example: white looks blue, then lower blue.")),
				entry(_("- Adjust BLUE\t%s") % settings.adjustb.value, settings.adjustb, _("255 = full, less takes this color back. Example: white looks blue, then lower blue."))
			]
		entries.append(entry(_("- Show sample pictures:"), settings.sampleBackground, _("Shows a test picture instead of the TV picture, to see the effect of the settings.")))
		if settings.sampleBackground.value:
			entries.append(entry(_("- Sample picture:"), settings.sampleBackground_mvi, _("The test picture that is shown.")))
		entries += [
			section(_("[ Blackbar detection]")),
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
	def getProfileValues(self):
		return [x.value for x in self.profileElements]

	def loadProfile(self):
		self.profile = config.plugins.enigmalight.presets.value
		try:
			values = self.profiles.get(self.profile)
			if values is None:
				values = list(readProfile(self.profile).values())
		except OSError:
			logException()
			showMessage(self.session, _("Can't get settings from profile..."), "W", 10)
			return
		for element, value in zip(self.profileElements, values):
			if not setClosest(element, value):
				element.value = element.default
		self["config"].list = self.getRows()
		if self.controller.lightsEnabled:
			self.controller.writeSettings()

	def saveProfiles(self):
		try:
			for name, values in self.profiles.items():
				writeProfile(name, values)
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

	def endTuning(self):
		self.controller.setTuning(False)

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
