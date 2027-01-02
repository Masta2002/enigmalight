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
from threading import Thread

from Components.ActionMap import ActionMap
from Components.config import config
from Components.Label import Label
from Components.Pixmap import Pixmap
from Screens.MessageBox import MessageBox

from . import _, CONFIG_FILE, CONFIG_PATH, SAMPLES_PATH
from .__common__ import EnigmaLight_log as log, logException, showMessage, testDaemonConnectivity
from .EL_ScreenBase import EL_GroupScreenBase, entry, section
from .EL_ThreadHelper import callLater, callOnMainThread


class EL_Screen_Settings(EL_GroupScreenBase):

	def __init__(self, session, controller):
		EL_GroupScreenBase.__init__(self, session, controller)
		self.networkChanged = False
		self.testing = False
		self.isClosed = []
		self["txt_red"] = Label(_("Close"))
		self["btn_red"] = Pixmap()
		self["txt_green"] = Label(_("Save"))
		self["btn_green"] = Pixmap()
		self["setupActions"] = ActionMap(["SetupActions", "ColorActions", "EL_Settings"], {
			"green": self.keySave,
			"red": self.keyCancel,
			"cancel": self.keyCancel,
			"ok": self.ok,
			"bouquet_up": self.keyBouquetUp,
			"bouquet_down": self.keyBouquetDown,
			"jumpNextMark": self.nextGroup,
			"jumpPreviousMark": self.previousGroup
		}, -2)
		self.groupTitle = _("Settings")
		self.refreshList()
		self.onClose.append(self.updateWebRemote)

	def getEntries(self):
		settings = config.plugins.enigmalight
		entries = [
			section(_("[ General Settings ]")),
			entry(_("- Configuration File"), settings.configfilepath, _("OK selects another file. The samples of the package are also there.")),
			entry(_("- Run EnigmaLight as server when lights are off:"), settings.server, _("Run EnigmaLight as Server for Boblight or other clients ")),
			entry(_("- Show message when turn on/off lights:"), settings.message_onoff, _("Show a messagebox when you turn on/off the lights ")),
			entry(_("- Enable lights on boot:"), settings.autostart, _("Automatically turn on the lights on boot")),
			entry(_("- Cluster Leds:"), settings.cluster, _("Cluster [X] LEDs as one LED.\nBy default each LED has its own color, with this option 2 to 10 LEDs get the same color.")),
			entry(_("- Delay:"), settings.delay, _("Some TVs are slower than the lights. With this option the output is 1 to 20 frames later.")),
			entry(_("- Interval:"), settings.interval, _("How fast EnigmaLight will run.\n0.01 = 15 to 40 fps | 0.10 = 10 fps | 0.20 = 5 fps")),
			entry(_("- 3D Mode:"), settings.m_3dmode, _("Turn on/off 3D Mode, SBS or TAB")),
			entry(_("- Default lightmode:"), settings.mode),
			entry(_("- Standby Mode:"), settings.standbymode, _("Turn off lights or use moodlamp in standby ")),
			entry(_("- Radio channels:"), settings.radio, _("What the lights do on a radio channel. With the next TV channel they are as before.")),
			entry(_("- Fade in and out:"), settings.fade, _("How long it takes until the lights are bright or dark")),
			entry(_("- When the lights go off:"), settings.wled_end, _("Only for WLED. It can show its own effect or one of its presets when the lights are off."))
		]
		if settings.wled_end.value == "preset":
			entries.append(entry(_("- Number of the WLED preset:"), settings.wled_preset, _("The number is in the list of presets of WLED")))
		entries += [
			section(_("[ HDR ]")),
			entry(_("- Correct the colors of HDR videos:"), settings.hdr, _("Without this the colors of UHD channels with HDR are pale. The format is detected automatically."))
		]
		if settings.hdr.value:
			entries.append(entry(_("- UHD video with unknown format:"), settings.hdr_unknown, _("The format of streams from the internet can't be detected. This is used for them, but only if the video is HEVC.")))
		entries += [
			section(_("[ Picture ]")),
			entry(_("- Picture from:"), settings.picture_source, _("Automatic: directly from the video device if the receiver has one, that is faster than the grab program.\nIf the video stops for short moments, try the other one or a longer interval.")),
			entry(_("- Width of the picture:"), settings.picture_width, _("The picture is made smaller to this width. More pixels are only useful with many LEDs and need more CPU time.")),
			section(_("[ Blackbars ]")),
			entry(_("- Remove Blackbars top and bottom:"), settings.blackbar_h, _("Remove horizontal blackbars from lights.")),
			entry(_("- Remove Blackbars left and right:"), settings.blackbar_v, _("Remove vertical blackbars from lights.")),
			entry(_("- Delay before remove:"), settings.blackbar_f, _("Count from 0 to the given number,\nif the black bars are still there then remove them.\nIf EnigmaLight runs with 10 fps and you want to wait 10 seconds, set it to 100")),
			section(_("[ Network Settings ]")),
			entry(_("- Enable network mode (connect with other daemon):"), settings.network_onoff, _("Use enigmalight as client and connect with other daemon over network (not for local use)"))
		]
		if settings.network_onoff.value:
			entries += [
				entry(_("- Host ipaddress:"), settings.address),
				entry(_("- Daemon port:"), settings.port)
			]
		entries += [
			section(_("[ Timer Settings ]")),
			entry(_("- Use Timer:"), settings.timer_onoff, _("Turn the lights on and off at the given time"))
		]
		if settings.timer_onoff.value:
			entries += [
				entry(_("- Don't turn lights off/on in standby:"), settings.timer_standby_onoff, _("Disable timer function in standbymode ")),
				entry(_("- Enable lights:"), settings.time_start, _("Time when lights go on ")),
				entry(_("- Disable lights:"), settings.time_end, _("Time when lights go off "))
			]
		entries += [
			section(_("[ Night ]")),
			entry(_("- Other brightness at night:"), settings.night, _("Darker lights or another profile between two times"))
		]
		if settings.night.value:
			entries += [
				entry(_("- Start of the night:"), settings.night_start),
				entry(_("- End of the night:"), settings.night_end),
				entry(_("- Lights at night:"), settings.night_mode, _("Darker or one of the profiles of Tuning. A profile only works in the dynamic mode."))
			]
			if settings.night_mode.value == "dark":
				entries.append(entry(_("- Brightness at night:"), settings.night_brightness))
		entries += [
			section(_("[ Remote ]")),
			entry(_("- Use remoteserver:"), settings.remote_server, _("Control EnigmaLight from browser. Everybody in your network can use it, there is no password."))
		]
		if settings.remote_server.value:
			entries.append(entry(_("- Remoteserver Port:"), settings.remote_port, _("Open http://<address of the receiver>:<port> in the browser")))
		entries += [
			section(_("[ Misc ]")),
			entry(_("- Show statusbar on bottom of screen:"), settings.showstatusbar, _("Show status at bottomscreen fps, currentmode and other info"))
		]
		if settings.showstatusbar.value:
			entries.append(entry(_("- Remove statusbar from tuningscreen:"), settings.showstatusbar_tuning, _("Remove the statusbar from colortuning screen")))
		entries += [
			section(_("[ Logs ]")),
			entry(_("- Show error messages:"), settings.message_error_onoff, _("Turn on if you want to see error information")),
			entry(_("- Debug logs:"), settings.EnableEventLog, _("File: all logs are written into the folder below.\nThe lights have to be started again after a change.")),
			entry(_("- Folder for logs:"), settings.log_path, _("OK selects the folder for the debug logs and the file for support.\nThe logs in /tmp are lost after a restart of the receiver.")),
			entry(_("- Save logs for support:"), settings.save_logs, _("OK writes all logs, the settings and the configuration into one file, without the keys of the Hue bridge"))
		]
		return entries

	def valueChanged(self):
		settings = config.plugins.enigmalight
		selected = self.getSelected()
		if any(selected is x for x in (settings.address, settings.port, settings.network_onoff)):
			self.networkChanged = True
		EL_GroupScreenBase.valueChanged(self)
		self.updateStatusBar()

	def updateWebRemote(self):
		"""Runs when the screen closes: after Cancel the old values are back. A message is only possible after that"""
		self.isClosed.append(True)
		callLater(0, self.controller.updateServer)

	def keyCancel(self):
		if not self.closeGroup():
			EL_GroupScreenBase.keyCancel(self)

	def ok(self):
		element = config.plugins.enigmalight.configfilepath
		if self.openGroup():
			return
		if self.getSelected() is config.plugins.enigmalight.save_logs:
			self.saveLogs()
			return
		if self.getSelected() is config.plugins.enigmalight.log_path:
			self.openLogPath()
			return
		if self.getSelected() is not element:
			return 0  # Enigma2 opens the list of values
		from .EL_PathSelector import EL_Screen_PathSelector
		self.session.openWithCallback(self.savePathConfig, EL_Screen_PathSelector, self.controller, element.value, _("Select configfile"), SAMPLES_PATH)

	def openLogPath(self):
		from .EL_PathSelector import EL_Screen_PathSelector
		self.session.openWithCallback(self.setLogPath, EL_Screen_PathSelector, self.controller, config.plugins.enigmalight.log_path.value, _("Select the folder for the logs"), folders=True)

	def setLogPath(self, path):
		if path:
			config.plugins.enigmalight.log_path.value = path
			self["config"].invalidateCurrent()

	def saveLogs(self):
		from .EL_Support import saveSupportFile
		try:
			showMessage(self.session, _("The logs were saved:\n%s") % saveSupportFile(), timeout=10)
		except OSError as err:
			showMessage(self.session, _("The logs can't be saved:\n%s") % err, "W", 10)

	def savePathConfig(self, path):
		if path and os.path.dirname(path) == SAMPLES_PATH:
			if os.path.isfile(CONFIG_FILE):
				self.session.openWithCallback(lambda answer: self.copySample(answer, path), MessageBox, _("The sample replaces your configfile, the old one is kept as %s.\nContinue?") % (CONFIG_FILE + ".bak"), MessageBox.TYPE_YESNO)
			else:
				self.copySample(True, path)
		else:
			self.setConfigFile(path)

	def copySample(self, answer, path):
		"""An update of the package replaces the samples, so only a copy is used"""
		if answer:
			log("", self, "sample: %s" % path)
			try:
				os.makedirs(CONFIG_PATH, exist_ok=True)
				if os.path.isfile(CONFIG_FILE):
					shutil.copyfile(CONFIG_FILE, CONFIG_FILE + ".bak")
				shutil.copyfile(path, CONFIG_FILE)
			except OSError as err:
				logException()
				showMessage(self.session, _("The configfile can't be created:\n%s") % err, "W", 10)
			else:
				self.setConfigFile(CONFIG_FILE)

	def setConfigFile(self, path):
		if path:
			log("", self, "configuration file: %s" % path)
			config.plugins.enigmalight.configfilepath.value = path
			config.plugins.enigmalight.configfilepath.save()
			self.valuesBefore = [(x, path if x is config.plugins.enigmalight.configfilepath else value) for x, value in self.valuesBefore]
			self["config"].invalidateCurrent()
			self.session.openWithCallback(self.restartEnigmaLight, MessageBox, _("To reload the configfile EnigmaLight needs a restart, restart now ?"), MessageBox.TYPE_YESNO)

	def restartEnigmaLight(self, answer):
		if answer:
			self.controller.killEnigmalight("start")

	def getAddress(self):
		settings = config.plugins.enigmalight
		return settings.address.getText(), settings.port.value

	def keySave(self):
		if self.testing:
			return
		if not config.plugins.enigmalight.network_onoff.value:
			self.saveAndClose()
			return
		self.testing = True
		self["help"].text = _("Connecting to %s:%s...") % self.getAddress()
		Thread(target=self.testThread, args=(self.getAddress(), self.isClosed), daemon=True).start()

	def testThread(self, address, isClosed):
		"""An address that does not answer needs some seconds"""
		connected = testDaemonConnectivity(*address)

		def finished():
			if not isClosed:  # nothing of a closed screen can be used
				self.testFinished(address, connected)

		callOnMainThread(finished)

	def testFinished(self, address, connected):
		self.testing = False
		self.updateHelp()
		if address != self.getAddress():
			return  # changed in the meantime, so it has to be saved again
		if connected:
			self.saveAndClose()
		else:
			showMessage(self.session, _("Enigmalight can't connect with %s,\ncheck your input and try again.") % ("%s:%s" % address), "W")

	def saveAndClose(self):
		settings = config.plugins.enigmalight
		self.saveSettings()
		if self.networkChanged:
			if settings.network_onoff.value:
				question = _("Do you want to (re)start the client and connect with %s ?") % ("%s:%s" % self.getAddress())
			else:
				question = _("Do you want to (re)start the client ?")
			self.session.openWithCallback(self.networkConfirmed, MessageBox, question, MessageBox.TYPE_YESNO)
		else:
			self.close()

	def networkConfirmed(self, answer):
		self.restartEnigmaLight(answer)
		self.close()
