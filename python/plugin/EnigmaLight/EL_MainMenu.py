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
from importlib import import_module

from Components.ActionMap import HelpableActionMap
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.Sources.List import List

from . import _
from .__common__ import showMessage
from .EL_Helper_MovingLabel import EL_Helper_HorizontalMenu
from .EL_ScreenBase import EL_ScreenBase

BUTTONS = ("green", "red", "blue", "yellow")


class EL_List(List):

	def selectPrevious(self):
		self.index = (self.index or self.count()) - 1

	def selectNext(self):
		self.index = (self.index + 1) % self.count()


class EL_Screen_MainMenu(EL_ScreenBase, EL_Helper_HorizontalMenu):

	def __init__(self, session, controller):
		EL_ScreenBase.__init__(self, session, controller)
		self.setHorMenuElements(depth=2)
		self.translateNames()
		# text, module, screen: the module is loaded when the screen is opened
		self["menu"] = EL_List([
			(_("Settings"), "EL_Settings", "EL_Screen_Settings"),
			(_("Tuning"), "EL_Tuning", "EL_Screen_Tuning"),
			(_("Moodlamp"), "EL_Moodlamp", "EL_Screen_Moodlamp"),
			(_("Config Editor"), "EL_ConfigEditor", "EL_Screen_ConfigEditor"),
			(_("Box Info & About"), "EL_About", "EL_Screen_About"),
			(_("Help"), "EL_Help", "EL_Screen_Help")
		])
		for color, text in zip(BUTTONS, (_("Turn lights on"), _("Lights off"), _("Switch to dynamic mode"), _("Switch to moodlamp mode"))):
			self["btn_" + color] = Pixmap()
			self["txt_" + color] = Label(text)
		self["txt_check"] = Label(_("Busy...."))
		self["actions"] = HelpableActionMap(self, "EL_MainMenuActions", {
			"ok": (self.openScreen, _("Open the selected screen")),
			"left": (self.left, _("Previous entry")),
			"up": (self.left, _("Previous entry")),
			"right": (self.right, _("Next entry")),
			"down": (self.right, _("Next entry")),
			"cancel": (self.exit, _("Close EnigmaLight, the lights stay as they are")),
			"green": (self.keyGreen, _("Turn lights on")),
			"red": (self.keyRed, _("Lights off")),
			"blue": (self.keyBlue, _("Switch to dynamic mode")),
			"yellow": (self.keyYellow, _("Switch to moodlamp mode")),
			"key_0": (self.key0, _("Stop EnigmaLight, if it hangs"))
		}, -2)
		self.setTitle("EnigmaLight")
		self.onLayoutFinish.append(self.layoutFinished)

	def activate(self):
		EL_ScreenBase.activate(self)
		self.controller.setMainScreen(True)

	def layoutFinished(self):
		self.refreshOrientationHorMenu(0)
		self.showButtons()

	def openScreen(self):
		current = self["menu"].getCurrent()
		if current:
			self.controller.setMainScreen(False)
			module = import_module("." + current[1], __package__)
			self.session.openWithCallback(self.screenClosed, getattr(module, current[2]), self.controller)

	def screenClosed(self, *args):
		self.updateStatusBar()
		self.controller.sendAll()

	def showButtons(self):
		"""Only shows the keys that do something at the moment"""
		if self.controller.lightsEnabled:
			visible = ("red", "yellow" if self.controller.current_mode == "2" else "blue")
		else:
			visible = ("green",)
		self.setButtons(visible)

	def setButtons(self, visible):
		self["txt_check"].setVisible(not visible)
		for color in BUTTONS:
			self["btn_" + color].setVisible(color in visible)
			self["txt_" + color].setVisible(color in visible)

	def left(self):
		self.refreshOrientationHorMenu(-1)

	def right(self):
		self.refreshOrientationHorMenu(+1)

	def exit(self):
		self.controller.setScreen(None)
		self.controller.setMainScreen(False)
		self.controller.setSession(None)
		self.close()

	def keyGreen(self):
		self.setButtons(())
		self.controller.Control("start", "dynamic")

	def keyRed(self):
		self.controller.Control("grabber", "stop")

	def keyBlue(self):
		self.switchLightMode("2")

	def keyYellow(self):
		self.switchLightMode("1")

	def switchLightMode(self, mode):
		if self.controller.lightsEnabled:
			self.controller.setLightMode(mode)
		else:
			showMessage(self.session, _("Can't switch mode, Lights are disabled."))

	def key0(self):
		self.setButtons(())
		self.controller.killEnigmalight()
