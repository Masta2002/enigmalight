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
from Components.Label import MultiColorLabel
from skin import parseColor


class EL_Helper_HorizontalMenu:
	"""The entry in the middle is the selected one, the others move past it. The labels are named -2, -1, 0, +1, +2"""

	def setHorMenuElements(self, depth):
		self.labels = {i: "%+d" % i if i else "0" for i in range(-depth, depth + 1)}
		for name in self.labels.values():
			self[name] = MultiColorLabel()
			self[name].foreColors = [parseColor("#e17e76"), parseColor("#ffffff")]

	def refreshOrientationHorMenu(self, step=0):
		menu = self["menu"]
		count = len(menu.list)
		menu.index = (menu.index + step) % count
		for offset, name in self.labels.items():
			self[name].setText(menu.list[(menu.index + offset) % count][0])
		self["0"].setForegroundColorNum(0)
