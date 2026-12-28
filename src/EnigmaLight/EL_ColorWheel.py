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
from colorsys import hsv_to_rgb, rgb_to_hsv
from math import atan2, cos, hypot, pi, sin

from Components.ActionMap import ActionMap
from Components.config import config
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.ProgressBar import ProgressBar
from Components.Sources.CanvasSource import CanvasSource
from Components.Sources.StaticText import StaticText

from . import _
from .__common__ import Clamp, getRGB
from .EL_ScreenBase import EL_ScreenBase

STEP = 0.05  # of the radius, for one key press


class EL_Screen_ColorWheel(EL_ScreenBase):
	"""The static color of the moodlamp. The angle is the hue, white is in the middle. The lights show every change at once"""

	def __init__(self, session, controller):
		EL_ScreenBase.__init__(self, session, controller)
		settings = config.plugins.enigmalight
		self.elements = (settings.moodlamp_static_color_r, settings.moodlamp_static_color_g, settings.moodlamp_static_color_b, settings.moodlamp_static_brightness)
		self.oldValues = [x.value for x in self.elements]
		hue, saturation, value = rgb_to_hsv(*[x / 255 for x in self.oldValues[:3]])
		self.x = saturation * cos(hue * 2 * pi)
		self.y = saturation * sin(hue * 2 * pi)
		# a dark color is a bright color with less brightness
		self.brightness = Clamp(round(self.oldValues[3] * value), 1, 100)
		self["wheel"] = Pixmap()
		self["marker"] = Pixmap()
		self["Canvas"] = CanvasSource()
		self["txt_color"] = Label()
		self["txt_brightness"] = Label()
		self["brightness"] = ProgressBar()
		self["help"] = StaticText(_("Arrow keys: choose the color, white is in the middle\nChannel +/- or < >: brightness\nThe lights show the color at once if the moodlamp is on."))
		self["btn_red"] = Pixmap()
		self["txt_red"] = Label(_("Cancel"))
		self["btn_green"] = Pixmap()
		self["txt_green"] = Label(_("Ok"))
		self["actions"] = ActionMap(["OkCancelActions", "DirectionActions", "ColorActions", "EL_Settings"], {
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"ok": self.close,
			"green": self.close,
			"left": lambda: self.moveMarker(-STEP, 0),
			"right": lambda: self.moveMarker(STEP, 0),
			"up": lambda: self.moveMarker(0, STEP),
			"down": lambda: self.moveMarker(0, -STEP),
			"bouquet_up": lambda: self.changeBrightness(5),
			"bouquet_down": lambda: self.changeBrightness(-5),
			"jumpNextMark": lambda: self.changeBrightness(5),
			"jumpPreviousMark": lambda: self.changeBrightness(-5)
		}, -1)
		self.setTitle(_("Color wheel"))
		self.onLayoutFinish.append(self.showColor)

	def moveMarker(self, x, y):
		self.x += x
		self.y += y
		radius = max(hypot(self.x, self.y), 1)  # not out of the wheel, at the edge it moves along
		self.x /= radius
		self.y /= radius
		self.setColor()

	def changeBrightness(self, step):
		self.brightness = Clamp((self.brightness + step) // 5 * 5, 1, 100)
		self.setColor()

	def getColor(self):
		saturation = hypot(self.x, self.y)
		if saturation < STEP / 2:
			saturation = 0
		return [round(x * 255) for x in hsv_to_rgb(atan2(self.y, self.x) / (2 * pi) % 1, min(saturation, 1), 1)]

	def setColor(self):
		self.setValues(self.getColor() + [self.brightness])
		self.showColor()

	def setValues(self, values):
		for element, value in zip(self.elements, values):
			element.value = value
		self.controller.changeValue(self.elements[0])

	def showColor(self):
		color = self.getColor()
		wheel = self["wheel"]
		marker = self["marker"].instance.size()
		left, top = wheel.getPosition()
		size = wheel.instance.size()
		self["marker"].setPosition(left + (1 + self.x) * size.width() / 2 - marker.width() / 2, top + (1 - self.y) * size.height() / 2 - marker.height() / 2)
		# larger than the field in every skin, the rest is cut off
		self["Canvas"].fill(0, 0, 2000, 1000, getRGB(*[round(x * self.brightness / 100) for x in color]))
		self["Canvas"].flush()
		self["txt_color"].setText("RGB %d, %d, %d" % tuple(color))
		self["txt_brightness"].setText(_("- Fader brightness : %s\t").strip("- \t") % f"{self.brightness} %")
		self["brightness"].setValue(self.brightness)

	def keyCancel(self):
		self.setValues(self.oldValues)
		self.close()
