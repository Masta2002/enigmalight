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
from Components.Label import Label

from . import _, VERSION
from .__common__ import getBoxInformation
from .EL_ScreenBase import EL_ScreenBase


class EL_Screen_About(EL_ScreenBase):

	def __init__(self, session, controller):
		EL_ScreenBase.__init__(self, session, controller)
		self["content"] = Label("\n".join((
			"EnigmaLight - Ambilight for Enigma2",
			"",
			"Version: \t" + VERSION,
			"",
			"Authors: \tSpeedy1985 and Oktay Oeztueter",
			"Translations: \tHolyMoly/Speedy1985/Dimitrij",
			"Some GUI Code: \tDonDavici (c) 2012",
			"",
			"https://github.com/oe-mirrors/enigmalight"
		)))
		self["content2"] = Label("Model:\n %s\nChipset:\n %s\nArch:\n %s" % getBoxInformation())
		self["setupActions"] = ActionMap(["SetupActions", "ColorActions"], {
			"cancel": self.close,
			"ok": self.close
		}, -2)
		self.setTitle(_("About EnigmaLight / Box information"))
