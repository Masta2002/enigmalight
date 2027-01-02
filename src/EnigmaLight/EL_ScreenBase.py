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
from Components.config import config, ConfigElement, configfile, getConfigListEntry
from Components.ConfigList import ConfigListScreen
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.Sources.StaticText import StaticText
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen

from . import _
from .__common__ import Clamp, EnigmaLight_log as log

try:
	from Components.ListHeader import ListHeader  # OpenViX only draws the colors of a heading for this class
except ImportError:
	def ListHeader(text):
		return (text,)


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
		self.valuesBefore = [(x, x.value) for x in config.plugins.enigmalight.dict().values() if isinstance(x, ConfigElement)]
		self["help"] = StaticText()
		self["config"].onSelectionChanged.append(self.updateHelp)

	def getEntries(self):
		return []

	def getRows(self):
		"""The entries that are shown at the moment. Enigma2 skips a row that is only a text and draws it as a heading"""
		return [ListHeader(cleanText(x[0])) if isSection(x) else (cleanText(x[0]), *x[1:]) for x in self.getEntries()]

	def refreshList(self):
		"""The list is only replaced if it has other entries, so typing a number is not disturbed"""
		entries = self.getRows()
		if [x[:2] for x in entries] != [x[:2] for x in self["config"].list]:
			self["config"].list = entries

	def getSelected(self):
		current = self["config"].getCurrent()
		return current[1] if current and len(current) > 1 else None

	def valueChanged(self):
		self.controller.changeValue(self.getSelected())
		self.refreshList()

	def updateHelp(self):
		current = self["config"].getCurrent()
		self["help"].text = current[2] if current and len(current) > 2 else ""

	def saveSettings(self):
		"""Also saves the settings that are hidden at the moment"""
		for name, element in config.plugins.enigmalight.dict().items():
			if isinstance(element, ConfigElement) and element.isChanged():
				before = element.saved_value
				log("", self, "%s: %s -> %s" % (name, "default" if before is None else before, element.value))
		config.plugins.enigmalight.save()
		configfile.save()

	def getChanged(self):
		"""Also the settings that are hidden now, Enigma2 only knows the entries that are shown"""
		return [(element, value) for element, value in self.valuesBefore if element.value != value]

	def keyCancel(self):
		if self.getChanged():
			self.session.openWithCallback(self.cancelAnswered, MessageBox, _("Really close without saving settings?"), MessageBox.TYPE_YESNO, default=False)
		else:
			self.close()

	def cancelAnswered(self, answer):
		if answer:
			for element, value in self.getChanged():
				element.value = value
				self.controller.changeValue(element)
			self.close()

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


class EL_GroupScreenBase(EL_ConfigScreenBase):
	"""
	Settings in groups: the first page lists the groups, OK opens one, EXIT goes back, < and > change the group.

	getEntries returns all entries as one long list, every group starts with a section.
	"""

	group = None  # the text of the section, None is the list of the groups
	groupTitle = ""

	def getGroups(self):
		"""The sections with their entries"""
		groups = []
		for row in self.getEntries():
			cleaned = (cleanText(row[0]),) + tuple(row[1:])
			if isSection(row):
				groups.append((cleaned, []))
			else:
				groups[-1][1].append(cleaned)
		return groups

	def getRows(self):
		groups = self.getGroups()
		names = [x[0][0] for x in groups]
		if self.group not in names:
			self.group = None
			self.setTitle(self.groupTitle)
			return [x[0] for x in groups]
		place = names.index(self.group)
		self.setTitle("%s   < %d/%d >" % (self.group, place + 1, len(groups)))
		return groups[place][1]

	def showGroup(self, group, index=0):
		self.group = group
		self.refreshList()
		self["config"].setCurrentIndex(index)
		self.updateHelp()

	def openGroup(self):
		"""OK on a group. False on any other entry"""
		current = self["config"].getCurrent()
		isGroup = bool(current) and isSection(current)
		if isGroup:
			self.showGroup(current[0])
		return isGroup

	def closeGroup(self):
		"""EXIT in a group. False if none is open"""
		isOpen = self.group is not None
		if isOpen:
			names = [x[0][0] for x in self.getGroups()]
			self.showGroup(None, names.index(self.group) if self.group in names else 0)
		return isOpen

	def moveGroup(self, step):
		if self.group is not None:
			names = [x[0][0] for x in self.getGroups()]
			self.showGroup(names[(names.index(self.group) + step) % len(names)])

	def nextGroup(self):
		self.moveGroup(1)

	def previousGroup(self):
		self.moveGroup(-1)

	# there is nothing to change in the list of the groups
	def keyLeft(self):
		if self.group is not None:
			EL_ConfigScreenBase.keyLeft(self)

	def keyRight(self):
		if self.group is not None:
			EL_ConfigScreenBase.keyRight(self)

	def keyMenu(self):
		if self.group is not None:
			EL_ConfigScreenBase.keyMenu(self)


def entry(text, element, info=" "):
	return getConfigListEntry(text, element, info)


def cleanText(text):
	"""The brackets, dashes and colons of the texts are from the time when everything was one long list"""
	text = text.strip()
	if text.startswith("["):
		return text.strip("[] ")
	return ("    " if text.startswith("--") else "") + text.lstrip("- ").rstrip(": ")


def isSection(row):
	return row[1] is config.plugins.enigmalight.about


def section(text):
	return getConfigListEntry(text, config.plugins.enigmalight.about, " ")
