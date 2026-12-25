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
import threading
import time

from Components.config import config
from Components.Console import Console
from Screens import Standby

from . import _, TMP_PATH
from .__common__ import EnigmaLight_log as log, getLogPath, logException, rgbToHex, setClosest, showMessage
from .EL_Socket import EL_Socket
from .EL_ThreadHelper import callLater, callOnMainThread
from .EL_Timer import ELightTimer

START_COMMAND = "/usr/bin/enigmalight -m 0 -f"
TEST_CONFIG = TMP_PATH + "/enigmalight.conf.new"

MOODLAMP_NAMES = {"1": _("Static color"), "3": _("RGBTest"), "4": _("Color fader"), "5": _("Rainbow")}

# Settings the daemon can change while it is running: name in the plugin -> name in the daemon
OPTIONS = {
	"saturation": "saturation",
	"saturationmin": "saturationmin",
	"saturationmax": "saturationmax",
	"value": "value",
	"valuemin": "valuemin",
	"valuemax": "valuemax",
	"speed": "speed",
	"autospeed": "autospeed",
	"gamma": "gamma",
	"threshold": "threshold",
	"interval": "interval",
	"blackbar_h": "blackbar_h",
	"blackbar_v": "blackbar_v",
	"blackbar_f": "blackbar_f",
	"m_3dmode": "3dmode",
	"cluster": "cluster",
	"delay": "delay",
}

# Names in the web remote -> name in the plugin
REMOTE_OPTIONS = {
	"brightness": "value",
	"brightnessmin": "valuemin",
	"brightnessmax": "valuemax",
	"saturation": "saturation",
	"saturationmin": "saturationmin",
	"saturationmax": "saturationmax",
	"speed": "speed",
	"gamma": "gamma",
}


class Controller(threading.Thread):
	"""
	Starts, stops and controls the enigmalight daemon.

	The thread only asks the daemon for its state. Everything that touches the screens or starts programs runs in the
	main thread.
	"""

	def __init__(self):
		threading.Thread.__init__(self, name="EnigmaLight", daemon=True)
		self.sockClass = EL_Socket()
		self.timer = ELightTimer()

		self.session = None
		self.global_session = None
		self.currentScreen = None
		self.mainScreen = None
		self.infoTime = 0

		self.console = Console()
		self.httpServer = None
		self.configfile = None  # the one the daemon was started with

		self.isStandby = False
		self.lightsEnabled = False
		self.current_mode = "Off"
		self.current_resolution = "0x0"
		self.current_fps = "0"
		self.connectedAddres = None
		self.serverstate = False

		config.misc.standbyCounter.addNotifier(self.enterStandby, initial_call=False)

		# The daemon may still run from before a restart of the GUI
		self.readInfo()

	#===============================================================================
	# Thread
	#===============================================================================
	def run(self):
		while True:
			try:
				self.readInfo()
				callOnMainThread(self.showState, self.getStatusText())
				action = self.timer.check(self.isStandby or Standby.inStandby is not None)
				if action:
					callOnMainThread(self.timerAction, action)
			except Exception:
				logException()
			time.sleep(0.5)

	def readInfo(self):
		"""Asks the daemon for its state"""
		mode = self.sockClass.getMode()
		if mode is None:
			self.current_mode = "Off"
			self.current_fps = "0"
			self.current_resolution = "0x0"
			self.connectedAddres = None
			self.serverstate = False
		else:
			self.serverstate = self.sockClass.getServerState()
			self.current_fps = str(self.sockClass.getFPS())
			self.current_resolution = str(self.sockClass.getRes())
			self.connectedAddres = self.sockClass.getConnectedAddress() if mode == "0" and self.serverstate else None
			self.current_mode = mode
		self.lightsEnabled = self.current_mode in ("1", "2", "3", "4", "5")

	def getStatusText(self):
		settings = config.plugins.enigmalight
		if settings.network_onoff.value:
			place = _("Daemon %s:%s") % (settings.address.getText(), settings.port.value)
		elif settings.type.value == "WifiLight":
			place = _("Local [Wifilight] %s:%s") % (settings.wifilight_ip.getText(), settings.wifilight_port.value)
		elif settings.type.value in ("WLED", "UDP"):
			place = "%s %s" % (settings.type.value, settings.udp_ip.getText())
		elif settings.type.value == "Philips Hue":
			place = "Philips Hue"
		else:
			place = _("Local")

		if self.current_mode == "0":
			mode = _("[Server] Client connected (%s)") % self.connectedAddres if self.serverstate else _("[Server] Idle")
		elif self.current_mode == "2":
			mode = _("[Dynamic] %s | %s") % (place, self.current_resolution)
		elif self.lightsEnabled:
			mode = "[%s] %s | %s" % (_("Moodlamp"), place, MOODLAMP_NAMES[self.current_mode])
		else:
			mode = _("Off")

		if self.lightsEnabled:
			status = _("LightsOn")
		elif self.sockClass.connected:
			status = _("LightsOff")
		else:
			status = _("Not Running")
		return _("Status: %s | Current mode: %s | FPS: %s") % (status, mode, self.current_fps)

	#===============================================================================
	# Screens
	#===============================================================================
	def setSession(self, session=None):
		self.session = session or self.global_session

	def setGlobalSession(self, session):
		self.global_session = session
		if self.session is None:
			self.session = session

	def setScreen(self, screenInstance):
		self.currentScreen = screenInstance

	def setMainScreen(self, value):
		self.mainScreen = value

	def showState(self, text):
		if self.currentScreen is None:
			return
		self.currentScreen.setStatusBarTxt(text)
		if self.mainScreen:
			self.currentScreen.showButtons()
		if self.infoTime and time.monotonic() > self.infoTime:
			self.infoTime = 0
			self.currentScreen.setStatusBarInfo("")

	def setStatusBarInfo(self, info):
		log("", self, info)
		if self.currentScreen is not None:
			self.currentScreen.setStatusBarInfo(_("Info: [%s]") % info)
			self.infoTime = time.monotonic() + 2

	def showInfo(self, text):
		"""Messages the user can switch on in the settings"""
		if config.plugins.enigmalight.message_onoff.value:
			showMessage(self.session, text)

	#===============================================================================
	# Standby and timer
	#===============================================================================
	def enterStandby(self, configElement):
		if not self.isStandby and self.lightsEnabled and Standby.inStandby:
			Standby.inStandby.onClose.append(self.leaveStandby)
			self.isStandby = True
			self.Control("grabber", "sleep")

	def leaveStandby(self):
		if self.isStandby:
			self.isStandby = False
			self.Control("grabber", "wakeup")

	def timerAction(self, action):
		if self.connectedAddres is None:
			self.Control("timer", "dynamic" if action == "on" else "stop")

	#===============================================================================
	# Start and stop
	#===============================================================================
	def Toggle(self):
		self.Control("mode", "stop" if self.lightsEnabled else "dynamic")

	def Control(self, command, value):
		"""
		value: dynamic, moodlamp, server, configtest, sleep, wakeup, start or stop
		Starts the daemon if it is not running and switches it to the wanted mode.
		"""
		log("", self, "%s %s" % (command, value))
		if self.sockClass.getPid() is not None:
			self.switchMode(value)
			return
		if value in ("stop", "sleep"):
			return

		settings = config.plugins.enigmalight
		if settings.network_onoff.value and value != "configtest":
			# no config file, the other daemon has the lights
			startcommand = "%s -s %s:%s" % (START_COMMAND, settings.address.getText(), settings.port.value)
		else:
			configfile = TEST_CONFIG if value == "configtest" else settings.configfilepath.value
			if not os.path.isfile(configfile):
				showMessage(self.session, _("File %s not found.") % configfile, "W")
				self.setStatusBarInfo(_("Configfile not found!"))
				return
			self.configfile = configfile
			startcommand = "%s -c '%s'" % (START_COMMAND, configfile)
		# the program and its scripts write their logs into the same folder
		startcommand = "ELIGHT_LOGPATH='%s' %s" % (getLogPath(), startcommand)
		self.console.ePopen(startcommand, self.daemonStarted, [value])

	def daemonStarted(self, result, retval, extra_args):
		result = str(result)
		if "ERROR:" in result:
			showMessage(self.session, _("Error while starting EnigmaLight:\n\n%s") % result, "E", 15)
		else:
			# The daemon needs a moment to open its socket
			callLater(1, self.switchMode, extra_args[0])

	def switchMode(self, value):
		try:
			settings = config.plugins.enigmalight
			if value == "stop" or value == "sleep" and settings.standbymode.value == "0":
				self.setStatusBarInfo(_("Stop lights.."))
				server = settings.server.value and not settings.network_onoff.value
				self.sockClass.setCommand("set mode 0\n" if server else "set mode stop\n")
				self.switchWledOff()
				if value == "stop":
					self.showInfo(_("Control: Lights disabled."))
				return

			self.setStatusBarInfo(_("Start lights.."))
			if value == "sleep":
				self.writeMoodlamp()
				return
			if value == "configtest":
				self.sockClass.setCommand("set mode 3\n")
				self.showInfo(_("Control: Lights enabled, mode[test]"))
			elif value == "server":
				self.sockClass.setCommand("set mode 0\n")
			elif value == "moodlamp" or value != "dynamic" and settings.mode.value == "1":
				self.writeMoodlamp()
				self.showInfo(_("Control: Lights enabled, mode[%s]") % settings.moodlamp_mode.getText())
			else:
				self.writeMode()
				self.showInfo(_("Control: Lights enabled."))
			self.writeSettings()
		except Exception:
			logException(self.session)

	def switchWledOff(self):
		"""Without this WLED shows its own effect again when no more colors arrive"""
		settings = config.plugins.enigmalight
		if settings.wled_off.value and not settings.network_onoff.value:
			from .EL_Wled import switchOff
			switchOff(self.configfile or settings.configfilepath.value)

	def killEnigmalight(self, callback=None):
		"""First ask the daemon to switch the lights off, then make sure that it is gone"""
		self.setStatusBarInfo(_("killEnigmalight.."))
		self.sockClass.setCommand("set mode stop\n")
		callLater(1, self.console.ePopen, "killall -9 enigmalight", self.killFinished, [callback])

	def killFinished(self, result, retval, extra_args):
		self.switchWledOff()
		self.sockClass.close()
		self.setStatusBarInfo(_("Enigmalight killed."))
		self.showInfo(_("Enigmalight killed."))
		if extra_args[0] is not None:
			extra_args[0]()

	def updateServer(self):
		"""Starts or stops the web remote as it is set"""
		settings = config.plugins.enigmalight
		port = settings.remote_port.value if settings.remote_server.value else None
		if self.httpServer is None:
			if port is None:
				return
			from .EL_HttpServer import HttpServer
			self.httpServer = HttpServer(self)
		if self.httpServer.port == port:
			return
		self.httpServer.stop()
		if port is not None and not self.httpServer.start(port):
			showMessage(self.session, _("The web remote can't use port %d.") % port, "W", 10)

	#===============================================================================
	# Send settings to the daemon
	#===============================================================================
	def writeMode(self):
		"""The mode from the settings"""
		if config.plugins.enigmalight.mode.value == "1":
			self.writeMoodlamp()
		else:
			self.writeDynamic()

	def writeMoodlamp(self):
		settings = config.plugins.enigmalight
		mode = settings.moodlamp_mode.value
		data = "set threshold 0\nset mode %s\n" % mode
		if mode == "1":
			data += self.getStaticColor()
		elif mode == "4":
			data += self.getFaderBrightness()
		self.sockClass.setCommand(data)

	def writeDynamic(self):
		self.sockClass.setCommand("set threshold %s\nset mode 2\n" % config.plugins.enigmalight.threshold.value)

	def getStaticColor(self):
		settings = config.plugins.enigmalight
		return "set static_color %s\n" % rgbToHex(settings.moodlamp_static_color_r.value, settings.moodlamp_static_color_g.value, settings.moodlamp_static_color_b.value)

	def getFaderBrightness(self):
		return "set moodlamp_brightness %s\n" % config.plugins.enigmalight.moodlamp_fader_brightness.value

	def getAdjust(self):
		settings = config.plugins.enigmalight
		if settings.network_onoff.value:  # only for the lights of this receiver
			return ""
		if settings.use_live_adjust.value == "true":
			return "set adjust %s %s %s true\n" % (settings.adjustr.value, settings.adjustg.value, settings.adjustb.value)
		return "set adjust 0 0 0 false\n"

	def getOption(self, name):
		value = getattr(config.plugins.enigmalight, name).value
		return "set %s %s\n" % (OPTIONS[name], value)

	def writeSettings(self):
		"""Send all values"""
		moodlamp = config.plugins.enigmalight.mode.value == "1"
		options = [self.getOption(name) for name in OPTIONS if not (moodlamp and name == "threshold")]
		self.sockClass.setCommand(self.getAdjust() + "".join(options))

	def sendAll(self):
		if self.lightsEnabled and self.sockClass.ping():
			self.setStatusBarInfo(_("Set all values.."))
			self.writeMode()
			self.writeSettings()

	def setLightMode(self, mode):
		"""1 = moodlamp, 2 = dynamic"""
		config.plugins.enigmalight.mode.value = mode
		config.plugins.enigmalight.mode.save()
		self.Control("mode", "start")

	def changeValue(self, element):
		"""A setting was changed in a screen, show the effect at once"""
		if not self.lightsEnabled:
			return
		settings = config.plugins.enigmalight
		moodlamp = self.current_mode != "2"
		if element is settings.mode:
			if moodlamp != (element.value == "1"):
				self.writeMode()
		elif element is settings.moodlamp_mode:
			if moodlamp:
				self.writeMoodlamp()
		elif element in (settings.adjustr, settings.adjustg, settings.adjustb, settings.use_live_adjust):
			self.sockClass.setCommand(self.getAdjust())
		elif element in (settings.moodlamp_static_color_r, settings.moodlamp_static_color_g, settings.moodlamp_static_color_b):
			if moodlamp:
				self.sockClass.setCommand(self.getStaticColor())
		elif element is settings.moodlamp_fader_brightness:
			if moodlamp:
				self.sockClass.setCommand(self.getFaderBrightness())
		else:
			for name in OPTIONS:
				if element is getattr(settings, name):
					self.sockClass.setCommand(self.getOption(name))
					break

	#===============================================================================
	# Web remote
	#===============================================================================
	def handleWebRemote(self, option, value):
		"""Returns False for an unknown option or a value that is not possible"""
		name = REMOTE_OPTIONS.get(option)
		if name is None:
			return False
		element = getattr(config.plugins.enigmalight, name)
		if not setClosest(element, value):
			return False
		element.save()
		self.sockClass.setCommand(self.getOption(name))
		return True

	def setRemoteLights(self, value):
		if value in ("dynamic", "moodlamp"):
			self.setLightMode("2" if value == "dynamic" else "1")
		elif value in ("on", "off"):
			self.Control("remote", "start" if value == "on" else "stop")
		else:
			return False
		return True

	def getRemoteState(self):
		settings = config.plugins.enigmalight
		return {
			"lights": self.lightsEnabled,
			"mode": "dynamic" if settings.mode.value == "2" else "moodlamp",
			"status": self.getStatusText(),
			"options": {option: getattr(settings, name).value for option, name in REMOTE_OPTIONS.items()}
		}
