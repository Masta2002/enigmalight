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
from .__common__ import getRGB, getStaticColor
from .EL_ScreenBase import EL_ConfigScreenBase, entry


class EL_Screen_Moodlamp(EL_ConfigScreenBase):

	def __init__(self, session, controller):
		EL_ConfigScreenBase.__init__(self, session, controller)
		settings = config.plugins.enigmalight
		self.sliders = (settings.moodlamp_static_color_r, settings.moodlamp_static_color_g, settings.moodlamp_static_color_b)
		self["txt_green"] = Label(_("Save"))
		self["btn_green"] = Pixmap()
		self["txt_red"] = Label(_("Cancel"))
		self["btn_red"] = Pixmap()
		self["txt_yellow"] = Label(_("Color wheel"))
		self["btn_yellow"] = Pixmap()
		self["canvas_text"] = StaticText(_("Static color:"))
		self["Canvas"] = CanvasSource()
		self["setupActions"] = ActionMap(["SetupActions", "ColorActions", "EL_Settings"], {
			"green": self.keySave,
			"red": self.keyCancel,
			"yellow": self.openWheel,
			"cancel": self.keyCancel,
			"ok": self.keyOk,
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
			entry(_("- Moodlamp Mode:"), settings.moodlamp_mode, _("Static color: all lights have the color you set.\nColor fader: all lights change slowly from color to color.\nRainbow: every light has another color.\nRGBTest: red, green and blue in turn."))
		]
		if settings.moodlamp_mode.value == "1":
			info = _("OK or the yellow key opens the color wheel.")
			entries += [
				entry(_("- Fader brightness : %s\t") % f"{settings.moodlamp_static_brightness.value} %", settings.moodlamp_static_brightness),
				entry(_("- Color RED\t: %s") % settings.moodlamp_static_color_r.value, settings.moodlamp_static_color_r, info),
				entry(_("- Color GREEN\t: %s") % settings.moodlamp_static_color_g.value, settings.moodlamp_static_color_g, info),
				entry(_("- Color BLUE\t: %s") % settings.moodlamp_static_color_b.value, settings.moodlamp_static_color_b, info)
			]
		elif settings.moodlamp_mode.value == "4":
			entries += [
				entry(_("- Fader brightness : %s\t") % f"{settings.moodlamp_fader_brightness.value} %", settings.moodlamp_fader_brightness),
				entry(_("- Speed:"), settings.moodlamp_fader_speed, _("How fast the colors change. With normal a new color takes about 10 to 25 seconds."))
			]
		elif settings.moodlamp_mode.value == "5":
			entries += [
				entry(_("- Fader brightness : %s\t") % f"{settings.moodlamp_rainbow_brightness.value} %", settings.moodlamp_rainbow_brightness),
				entry(_("- Speed:"), settings.moodlamp_rainbow_speed, _("The colors of the rainbow are spread over all lights. They stand still or move, with normal one round takes a minute."))
			]
		return entries

	def valueChanged(self):
		EL_ConfigScreenBase.valueChanged(self)
		self.drawColor()

	def drawColor(self):
		static = config.plugins.enigmalight.moodlamp_mode.value == "1"
		self["canvas_text"].text = _("Static color:") if static else ""
		self["btn_yellow"].setVisible(static)
		self["txt_yellow"].setVisible(static)
		for renderer in self["Canvas"].downstream_elements:
			renderer.setVisible(static)
		# larger than the field in every skin, the rest is cut off
		self["Canvas"].fill(0, 0, 2000, 60, getRGB(*getStaticColor()))
		self["Canvas"].flush()

	def keyOk(self):
		if any(self.getSelected() is x for x in self.sliders):
			return self.openWheel()
		return self.passKey()

	def openWheel(self):
		if config.plugins.enigmalight.moodlamp_mode.value == "1":
			from .EL_ColorWheel import EL_Screen_ColorWheel  # only loaded if it is used
			self.session.openWithCallback(self.wheelClosed, EL_Screen_ColorWheel, self.controller)

	def wheelClosed(self, *args):
		self.refreshList()
		self.drawColor()

	def keySave(self):
		self.saveSettings()
		self.close()

	def keyNext(self):
		self.jump(self.sliders, 10)

	def keyPrev(self):
		self.jump(self.sliders, -10)
