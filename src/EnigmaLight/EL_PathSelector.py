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
	"""
	Selects a file, closes with its path or None. samples: a folder for the yellow key

	folders: selects the folder that is open in the list
	"""

	def __init__(self, session, controller, path, title, samples=None, folders=False):
		EL_ScreenBase.__init__(self, session, controller)
		self.folders = folders
		if folders:
			folder, name = path, ""
			while not os.path.isdir(folder) and folder != os.path.dirname(folder):
				folder = os.path.dirname(folder)
		else:
			folder, name = os.path.split(path)
			if not os.path.isdir(folder):
				folder, name = "/etc", ""
		self["filelist"] = FileList(None, showDirectories=True, showFiles=not folders, showMountpoints=True, isTop=False)
		self["filelist"].changeDir(folder.rstrip("/") + "/", select=name or None)
		self["help"] = StaticText()
		self["btn_red"] = Pixmap()
		self["btn_redText"] = Label(_("Cancel"))
		self["btn_green"] = Pixmap()
		self["btn_greenText"] = Label(_("Ok"))
		self.samples = samples
		self["btn_yellow"] = Pixmap()
		self["btn_yellowText"] = Label(_("Samples"))
		self["actions"] = ActionMap(["OkCancelActions", "DirectionActions", "ColorActions"], {
			"cancel": self.cancel,
			"red": self.cancel,
			"ok": self.ok,
			"green": self.green,
			"yellow": self.openSamples,
			"left": self.left,
			"right": self.right,
			"up": self.up,
			"down": self.down
		}, -1)
		self.setTitle(title)
		self.updateTarget()
		self.onLayoutFinish.append(self.showSamplesButton)

	def getPath(self):
		"""Full path of the selected file, None for a folder. With folders the one that is open"""
		filelist = self["filelist"]
		if self.folders:
			folder = filelist.getCurrentDirectory()
			return folder and (folder.rstrip("/") or "/")
		if filelist.canDescent() or not filelist.getFilename():
			return None
		return os.path.join(filelist.getCurrentDirectory() or "/", filelist.getFilename())

	def updateTarget(self):
		text = _("Selected folder: %s") if self.folders else _("Selected file: %s")
		self["help"].text = text % (self.getPath() or "-")

	def showSamplesButton(self):
		for name in ("btn_yellow", "btn_yellowText"):
			self[name].setVisible(self.samples is not None)

	def openSamples(self):
		if self.samples is not None:
			self["filelist"].changeDir(self.samples + "/")
			self.updateTarget()

	def cancel(self):
		self.close(None)

	def green(self):
		path = self.getPath()
		if path:
			self.close(path)

	def ok(self):
		if self["filelist"].canDescent():
			self["filelist"].descent()
			self.updateTarget()
		elif not self.folders:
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
