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
import shutil

from Components.ActionMap import ActionMap
from Components.config import config
from Components.Label import Label
from Components.Pixmap import Pixmap
from Screens.MessageBox import MessageBox

from . import _, CONFIG_FILE, TMP_PATH
from .__common__ import showMessage
from .EL_ConfigBuilder import buildConfig, buildHueLights, buildLights, ConfigError
from .EL_Control import TEST_CONFIG
from .EL_Hue import Hue
from .EL_ScreenBase import EL_ConfigScreenBase, entry, section
from .EL_Sedu import Sedu
from .EL_ThreadHelper import callLater

# start point -> widget with the picture
PICTURES = {
	"left-bottom": "pic_leftb",
	"left-top": "pic_leftt",
	"top-left": "pic_topl",
	"top-right": "pic_topr",
	"right-top": "pic_rightt",
	"right-bottom": "pic_rightb",
	"bottom-left": "pic_botl",
	"bottom-right": "pic_botr",
	"bottom-middle-left": "pic_botml",
	"bottom-middle-right": "pic_botmr"
}

# device type -> rate, color order, True if the device may also be a ttyACM0
DEFAULTS = {
	"Oktolight": (57600, "1", False),
	"Karatelight": (57600, "2", True),
	"Atmolight": (38400, "0", False),
	"Adalight/Momo": (115200, "0", True),
	"Sedulight 5A A0 A5": (500000, None, False),
	"Sedulight 5A A1 A5": (500000, None, False),
	"Sedulight 5A A2 A5": (500000, None, False),
	"Sedulight 5A B0 A5": (500000, None, False),
	"Ambioder": (None, None, False)
}

# The controller knows the color order of its LEDs itself
UDP_PORTS = {"WLED": 21324, "UDP": 19446}

# These do not have a strip around the TV
ONE_LAMP = ("Ambioder", "WifiLight")
NO_STRIP = ONE_LAMP + ("Philips Hue",)


class EL_Screen_ConfigEditor(EL_ConfigScreenBase):

	def __init__(self, session, controller):
		EL_ConfigScreenBase.__init__(self, session, controller)
		self.hue = Hue(self.showText, self.hueChanged)
		self.onClose.append(self.hue.close)
		self.sedu = Sedu(controller, self.showText)
		self.onClose.append(self.sedu.close)
		self["infoblock"] = Label()
		self["btn_green"] = Pixmap()
		self["btn_greenText"] = Label(_("Create configfile"))
		self["btn_yellow"] = Pixmap()
		self["btn_yellowText"] = Label(_("Create and test"))
		self["pic_floor"] = Pixmap()
		for name in PICTURES.values():
			self[name] = Pixmap()
		self["setupActions"] = ActionMap(["SetupActions", "ColorActions"], {
			"cancel": self.keyCancel,
			"green": self.keyGreen,
			"yellow": self.keyYellow,
			"ok": self.ok
		}, -2)
		self.setTitle(_("EnigmaLight ConfigEditor"))
		self.refreshList()
		self.onLayoutFinish.append(self.drawTv)

	def isStatusBarVisible(self):
		return False  # there is no place for it

	def getEntries(self):
		settings = config.plugins.enigmalight
		kind = settings.type.value
		entries = [
			section(_("[ Device ]")),
			entry(_("- Device type:"), settings.type)
		]
		if kind == "WifiLight":
			entries += [
				entry(_("- WifiLight IP:"), settings.wifilight_ip),
				entry(_("- WifiLight PORT:"), settings.wifilight_port)
			]
		elif kind in UDP_PORTS:
			entries += [
				entry(_("- IP address:"), settings.udp_ip),
				entry(_("- Port:"), settings.udp_port)
			]
		elif kind == "Lightpack1":
			entries += [
				entry(_("- Bus:"), settings.bus),
				entry(_("- Address:"), settings.laddress)
			]
		elif kind == "Lightpack2":
			entries.append(entry(_("- Serial:"), settings.serial))
		elif kind not in ("iBelight", "Philips Hue"):
			entries += [
				entry(_("- Device output:"), settings.output),
				entry(_("- Device rate:"), settings.rate)
			]
		if kind == "Ambioder":
			entries.append(entry(_("- Ambioder precision:"), settings.precision))
		if kind.startswith("Sedulight"):
			entries += self.sedu.getEntries()
		if kind not in NO_STRIP:
			entries += [
				section(_("[ Lights ]")),
				entry(_("- Arrangement:"), settings.layout)
			]
		if self.isMatrix():
			entries += [
				entry(_("- LEDs per row:"), settings.matrix_width),
				entry(_("- LEDs per column:"), settings.matrix_height),
				entry(_("- Where is the first LED:"), settings.matrix_begin),
				entry(_("- The LEDs are connected in:"), settings.matrix_lines),
				entry(_("- Every second line backwards:"), settings.matrix_zigzag)
			]
		elif kind not in NO_STRIP:
			entries += [
				entry(_("- With (floor) stand:"), settings.floorstand)
			]
			if settings.floorstand.value == "2":
				entries += [
					entry(_("-- How many lights Bottom-left:"), settings.lights_bottom_left),
					entry(_("-- Bottom center (how many places are empty):"), settings.lights_bottom_center),
					entry(_("-- How many lights Bottom-right:"), settings.lights_bottom_right)
				]
			else:
				entries.append(entry(_("- How many lights Bottom:"), settings.lights_bottom))
			entries += [
				entry(_("- How many lights Top:"), settings.lights_top),
				entry(_("- How many lights Left:"), settings.lights_left),
				entry(_("- How many lights Right:"), settings.lights_right),
				entry(_("- Where is the first LED:"), self.getBeginElement()),
				entry(_("- Clockwise or Backwards:"), settings.clockwise),
				entry(_("- Scan depth Left:"), settings.scanl),
				entry(_("- Scan depth Right:"), settings.scanr),
				entry(_("- Scan depth Top:"), settings.scant),
				entry(_("- Scan depth Bottom:"), settings.scanb)
			]
		if kind != "Philips Hue":
			entries += [
				section(_("[ Additional lamps ]")),
				entry(_("- Also use Philips Hue lamps:"), settings.hue_also)
			]
		if self.usesHue():
			entries += self.hue.getEntries()
		entries.append(section(_("[ Color ]")))
		if kind != "Philips Hue":
			entries.append(entry(_("- Color order:"), settings.color_order))
		entries += [
			entry(_("- Red Gamma:"), settings.config_r_gamma),
			entry(_("- Red Blacklevel:"), settings.config_r_blacklevel),
			entry(_("- Green Gamma:"), settings.config_g_gamma),
			entry(_("- Green Blacklevel:"), settings.config_g_blacklevel),
			entry(_("- Blue Gamma:"), settings.config_b_gamma),
			entry(_("- Blue Blacklevel:"), settings.config_b_blacklevel)
		]
		return entries

	def isMatrix(self):
		settings = config.plugins.enigmalight
		return settings.layout.value == "matrix" and settings.type.value not in NO_STRIP

	def usesHue(self):
		settings = config.plugins.enigmalight
		used = settings.type.value == "Philips Hue" or settings.hue_also.value
		if used:
			try:
				self.hue.load()
			except (OSError, ImportError) as err:
				settings.hue_also.value = False
				if settings.type.value == "Philips Hue":
					settings.type.value = settings.type.default
				# no message can be opened while this screen opens
				callLater(0, showMessage, self.session, _("The program for Philips Hue is missing:\n%s") % err, "W", 10)
				return False
		return used

	def showText(self, text):
		self["infoblock"].setText(text)

	def hueChanged(self):
		self.refreshList()

	def getBeginElement(self):
		settings = config.plugins.enigmalight
		return settings.begincount_cw if settings.clockwise.value == "1" else settings.begincount_bw

	def getBuilderSettings(self):
		settings = config.plugins.enigmalight
		return {
			"type": settings.type.value,
			"color_order": settings.color_order.value,
			"clockwise": settings.clockwise.value == "1",
			"floorstand": settings.floorstand.value == "2",
			"begin": self.getBeginElement().value,
			"left": settings.lights_left.value,
			"top": settings.lights_top.value,
			"right": settings.lights_right.value,
			"bottom": settings.lights_bottom.value,
			"bottom_left": settings.lights_bottom_left.value,
			"bottom_center": settings.lights_bottom_center.value,
			"bottom_right": settings.lights_bottom_right.value,
			"layout": settings.layout.value,
			"matrix_width": settings.matrix_width.value,
			"matrix_height": settings.matrix_height.value,
			"matrix_begin": settings.matrix_begin.value,
			"matrix_lines": settings.matrix_lines.value,
			"matrix_zigzag": settings.matrix_zigzag.value,
			"scanl": settings.scanl.value,
			"scanr": settings.scanr.value,
			"scant": settings.scant.value,
			"scanb": settings.scanb.value,
			"output": settings.output.value,
			"rate": settings.rate.value,
			"hue": self.hue.getBuilderSettings() if self.usesHue() else None,
			"wifilight_ip": settings.wifilight_ip.getText(),
			"wifilight_port": settings.wifilight_port.value,
			"ip": settings.udp_ip.getText(),
			"port": settings.udp_port.value,
			"serial": settings.serial.value.strip(),
			"bus": settings.bus.value,
			"address": settings.laddress.value,
			"precision": settings.precision.value,
			"colors": {
				"r": (settings.config_r_gamma.value, settings.config_r_blacklevel.value),
				"g": (settings.config_g_gamma.value, settings.config_g_blacklevel.value),
				"b": (settings.config_b_gamma.value, settings.config_b_blacklevel.value)
			}
		}

	def drawTv(self):
		settings = config.plugins.enigmalight
		strip = settings.type.value not in NO_STRIP
		pictures = strip and not self.isMatrix()
		begin = self.getBeginElement().value
		for name, picture in PICTURES.items():
			self[picture].setVisible(name == begin and pictures)
		self["pic_floor"].setVisible(settings.floorstand.value == "2" and pictures)
		values = self.getBuilderSettings()
		leds = len(buildLights(values)) if strip else int(settings.type.value in ONE_LAMP)
		if values["hue"]:
			leds += len(buildHueLights(values["hue"])[0])
		self["infoblock"].setText(_("LEDs: %d | Channels: %d") % (leds, leds * 3))

	def valueChanged(self):
		settings = config.plugins.enigmalight
		if self.getSelected() is settings.type and settings.type.value in DEFAULTS:
			rate, colorOrder, acm = DEFAULTS[settings.type.value]
			if rate:
				settings.rate.value = rate
			if colorOrder:
				settings.color_order.value = colorOrder
			settings.output.value = "/dev/ttyACM0" if acm and os.path.exists("/dev/ttyACM0") else "/dev/ttyUSB0"
		elif self.getSelected() is settings.type and settings.type.value in UDP_PORTS:
			settings.udp_port.value = UDP_PORTS[settings.type.value]
			settings.color_order.value = "0"
		self.refreshList()
		self.drawTv()
		if self.getSelected() is self.sedu.effect:
			self.sedu.changeEffect()

	def ok(self):
		element = config.plugins.enigmalight.output
		if self.getSelected() is self.hue.connection:
			self.hue.connect()
			return
		if self.getSelected() is self.sedu.storage:
			self.sedu.store()
			return
		if self.getSelected() is not element:
			return 0  # Enigma2 opens the list of values
		from .EL_PathSelector import EL_Screen_PathSelector
		self.session.openWithCallback(self.savePath, EL_Screen_PathSelector, self.controller, element.value, _("Select devicepath"))

	def savePath(self, path):
		if path:
			config.plugins.enigmalight.output.value = path
			self["config"].invalidateCurrent()

	def keyCancel(self):
		self.saveSettings()
		self.close()

	def keyGreen(self):
		if self.createFile():
			self.saveFile(True)

	def keyYellow(self):
		if self.createFile():
			self.sedu.release()
			self.controller.killEnigmalight("configtest")
			self.session.openWithCallback(self.testConfirmed, MessageBox, _("The red, green, blue test is running.\nAre the lights on and is the color order OK?"), MessageBox.TYPE_YESNO, timeout=25, default=False)

	#===============================================================================
	# Write and test the file
	#===============================================================================
	def saveSettings(self):
		EL_ConfigScreenBase.saveSettings(self)
		try:
			self.hue.save()
		except OSError as err:
			showMessage(self.session, str(err), "W", 10)

	def createFile(self):
		"""Writes the file for the test. Returns False and shows a message if that is not possible"""
		self.saveSettings()
		try:
			text = buildConfig(self.getBuilderSettings())
			os.makedirs(TMP_PATH, exist_ok=True)
			with open(TEST_CONFIG, "w", encoding="utf-8") as handle:
				handle.write(text)
		except ConfigError as err:
			text = _(err.text) % err.values if err.values else _(err.text)
			showMessage(self.session, _("The configfile can't be created:\n%s") % text, "W", 10)
			return False
		except OSError as err:
			showMessage(self.session, _("The configfile can't be created:\n%s") % err, "W", 10)
			return False
		return True

	def testConfirmed(self, confirmed):
		# This daemon runs with the test file, the next start has to read the real one
		self.controller.killEnigmalight()
		if confirmed:
			self.session.openWithCallback(self.saveFile, MessageBox, _("Save this configfile to /etc/ ?"), MessageBox.TYPE_YESNO)

	def saveFile(self, confirmed):
		if not confirmed:
			return
		try:
			if os.path.isfile(CONFIG_FILE):
				shutil.copyfile(CONFIG_FILE, CONFIG_FILE + ".bak")
			shutil.move(TEST_CONFIG, CONFIG_FILE)
		except OSError as err:
			showMessage(self.session, _("The configfile can't be created:\n%s") % err, "W", 10)
			return
		config.plugins.enigmalight.configfilepath.value = CONFIG_FILE
		self.saveSettings()
		showMessage(self.session, _("enigmalight.conf successfully saved in /etc/"), timeout=4)
		if self.controller.sockClass.connected:
			# read the new file, but only switch the lights on if they were on
			self.controller.killEnigmalight("wakeup" if self.controller.lightsEnabled else None)
