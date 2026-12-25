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
from Components.Sources.CanvasSource import CanvasSource
from Components.Sources.StaticText import StaticText

from . import _
from .__common__ import getRGB
from .EL_ScreenBase import EL_ConfigScreenBase, entry


class EL_Screen_Moodlamp(EL_ConfigScreenBase):

	def __init__(self, session, controller):
		EL_ConfigScreenBase.__init__(self, session, controller)
		settings = config.plugins.enigmalight
		self.sliders = (settings.moodlamp_static_color_r, settings.moodlamp_static_color_g, settings.moodlamp_static_color_b)
		self["txt_green"] = Label(_("Save"))
		self["btn_green"] = Pixmap()
		self["canvas_text"] = StaticText(_("Static color:"))
		self["Canvas"] = CanvasSource()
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
		self.setTitle(_("Moodlamp configuration"))
		self.refreshList()
		self.onLayoutFinish.append(self.drawColor)
		if self.controller.lightsEnabled:
			self.controller.writeMoodlamp()

	def getEntries(self):
		settings = config.plugins.enigmalight
		entries = [
			entry(_("- Standby mode:"), settings.standbymode, _(" Use moodlamp or lights off in standby.")),
			entry(_("- Moodlamp Mode:"), settings.moodlamp_mode)
		]
		if settings.moodlamp_mode.value == "1":
			entries += [
				entry(_("- Color RED\t: %s") % settings.moodlamp_static_color_r.value, settings.moodlamp_static_color_r),
				entry(_("- Color GREEN\t: %s") % settings.moodlamp_static_color_g.value, settings.moodlamp_static_color_g),
				entry(_("- Color BLUE\t: %s") % settings.moodlamp_static_color_b.value, settings.moodlamp_static_color_b)
			]
		elif settings.moodlamp_mode.value == "4":
			entries.append(entry(_("- Fader brightness : %s\t") % settings.moodlamp_fader_brightness.value, settings.moodlamp_fader_brightness))
		return entries

	def valueChanged(self):
		EL_ConfigScreenBase.valueChanged(self)
		self.drawColor()

	def drawColor(self):
		static = config.plugins.enigmalight.moodlamp_mode.value == "1"
		self["canvas_text"].text = _("Static color:") if static else ""
		# larger than the field in every skin, the rest is cut off. 0x212121 is the background of the skin
		self["Canvas"].fill(0, 0, 2000, 60, getRGB(*[x.value for x in self.sliders]) if static else 0x212121)
		self["Canvas"].flush()

	def keySave(self):
		self.saveSettings()
		self.close()

	def keyNext(self):
		self.jump(self.sliders, 10)

	def keyPrev(self):
		self.jump(self.sliders, -10)
