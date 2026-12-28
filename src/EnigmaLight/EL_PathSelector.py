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
from Components.FileList import FileList
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.Sources.StaticText import StaticText

from . import _
from .EL_ScreenBase import EL_ScreenBase


class EL_Screen_PathSelector(EL_ScreenBase):
	"""Selects a file, closes with its path or None"""

	def __init__(self, session, controller, path, title):
		EL_ScreenBase.__init__(self, session, controller)
		folder, name = os.path.split(path)
		if not os.path.isdir(folder):
			folder, name = "/etc", ""
		self["filelist"] = FileList(None, showDirectories=True, showFiles=True, showMountpoints=True, isTop=False)
		self["filelist"].changeDir(folder.rstrip("/") + "/", select=name or None)
		self["help"] = StaticText(_("Selected file: %s") % path)
		self["btn_red"] = Pixmap()
		self["btn_redText"] = Label(_("Cancel"))
		self["btn_green"] = Pixmap()
		self["btn_greenText"] = Label(_("Ok"))
		self["actions"] = ActionMap(["OkCancelActions", "DirectionActions", "ColorActions"], {
			"cancel": self.cancel,
			"red": self.cancel,
			"ok": self.ok,
			"green": self.green,
			"left": self.left,
			"right": self.right,
			"up": self.up,
			"down": self.down
		}, -1)
		self.setTitle(title)

	def getFile(self):
		"""Full path of the selected file, None for a folder"""
		filelist = self["filelist"]
		if filelist.canDescent() or not filelist.getFilename():
			return None
		return os.path.join(filelist.getCurrentDirectory() or "/", filelist.getFilename())

	def updateTarget(self):
		self["help"].text = _("Selected file: %s") % (self.getFile() or "-")

	def cancel(self):
		self.close(None)

	def green(self):
		path = self.getFile()
		if path:
			self.close(path)

	def ok(self):
		if self["filelist"].canDescent():
			self["filelist"].descent()
			self.updateTarget()
		else:
			self.green()

	def up(self):
		self["filelist"].up()
		self.updateTarget()

	def down(self):
		self["filelist"].down()
		self.updateTarget()

	def left(self):
		self["filelist"].pageUp()
		self.updateTarget()

	def right(self):
		self["filelist"].pageDown()
		self.updateTarget()
