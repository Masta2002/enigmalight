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
from Components.config import config, configfile, getConfigListEntry
from Components.ConfigList import ConfigListScreen
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.Sources.StaticText import StaticText
from Screens.Screen import Screen

from .__common__ import Clamp


class EL_ScreenBase(Screen):
	"""A screen with the status line at the bottom, the controller writes into it"""

	def __init__(self, session, controller):
		Screen.__init__(self, session)
		self.controller = controller
		self.controller.setSession(session)
		self["statusbar"] = Pixmap()
		self["txt_statusbar"] = Label()
		self["txt_statusbar_info"] = Label()
		self.onLayoutFinish.append(self.updateStatusBar)
		self.onShow.append(self.activate)

	def activate(self):
		self.controller.setScreen(self)

	def isStatusBarVisible(self):
		return config.plugins.enigmalight.showstatusbar.value

	def updateStatusBar(self):
		visible = self.isStatusBarVisible()
		for name in ("statusbar", "txt_statusbar", "txt_statusbar_info"):
			self[name].setVisible(visible)

	def setStatusBarInfo(self, text):
		self["txt_statusbar_info"].setText(text)

	def setStatusBarTxt(self, text):
		self["txt_statusbar"].setText(text)


class EL_ConfigScreenBase(EL_ScreenBase, ConfigListScreen):
	"""A list of settings that shows every change on the lights at once"""

	def __init__(self, session, controller):
		EL_ScreenBase.__init__(self, session, controller)
		ConfigListScreen.__init__(self, [], session, on_change=self.valueChanged)
		self["help"] = StaticText()
		self["config"].onSelectionChanged.append(self.updateHelp)

	def getEntries(self):
		return []

	def refreshList(self):
		"""The list is only replaced if it has other entries, so typing a number is not disturbed"""
		entries = self.getEntries()
		if [(x[0], x[1]) for x in entries] != [(x[0], x[1]) for x in self["config"].list]:
			self["config"].list = entries

	def getSelected(self):
		current = self["config"].getCurrent()
		return current[1] if current else None

	def valueChanged(self):
		self.controller.changeValue(self.getSelected())
		self.refreshList()

	def updateHelp(self):
		current = self["config"].getCurrent()
		self["help"].text = current[2] if current and len(current) > 2 else ""

	def saveSettings(self):
		"""Also saves the settings that are hidden at the moment"""
		config.plugins.enigmalight.save()
		configfile.save()

	def passKey(self):
		"""OK opens the list of values or the keyboard, Enigma2 does that itself"""
		return 0

	def keyBouquetUp(self):
		self["config"].instance.moveSelection(self["config"].instance.pageUp)

	def keyBouquetDown(self):
		self["config"].instance.moveSelection(self["config"].instance.pageDown)

	def jump(self, elements, step):
		"""The keys < and > move a slider faster"""
		element = self.getSelected()
		if any(element is x for x in elements):
			element.value = Clamp(element.value + step, 0, 255)
			self["config"].invalidateCurrent()
			self.valueChanged()


def entry(text, element, info=" "):
	return getConfigListEntry(text, element, info)


def section(text):
	return getConfigListEntry(text, config.plugins.enigmalight.about, " ")
