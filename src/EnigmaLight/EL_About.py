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

from . import __version__, _
from .__common__ import getBoxInformation
from .EL_ScreenBase import EL_ScreenBase


class EL_Screen_About(EL_ScreenBase):

	def __init__(self, session, controller):
		EL_ScreenBase.__init__(self, session, controller)
		self["content"] = Label("\n".join((
			"EnigmaLight - Ambilight for Enigma2",
			"",
			_("Version: %s") % __version__,
			"",
			_("Authors: %s") % "Speedy1985, Oktay Oeztueter, NickerSK, AbuBaniaz",
			_("Translations: %s") % "HolyMoly, Speedy1985, Dimitrij",
			_("Parts of the GUI: %s") % "DonDavici (c) 2012",
			"",
			"https://github.com/oe-alliance-plugins/EnigmaLight"
		)))
		settings = config.plugins.enigmalight
		device = settings.type.getText()
		if settings.type.value != "Philips Hue" and settings.hue_also.value:
			device += " + Philips Hue"
		if settings.type.value != "Lamps" and settings.lamps_also.value:
			device += " + LIFX, Yeelight, Govee, Nanoleaf"
		self["content2"] = Label("\n".join("%s\n %s" % x for x in zip(
			(_("Model:"), _("Chipset:"), _("Architecture:"), _("Device type:"), _("Configuration File:")),
			getBoxInformation() + (device, settings.configfilepath.value)
		)))
		self["setupActions"] = ActionMap(["SetupActions", "ColorActions"], {
			"cancel": self.close,
			"ok": self.close
		}, -2)
		self.setTitle(_("About EnigmaLight / Box information"))
