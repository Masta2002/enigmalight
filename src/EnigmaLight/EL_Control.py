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
import shlex
import shutil
import threading
import time

from Components.config import config, configfile
from Components.Console import Console
from Screens import Standby

from . import __version__, _, CONFIG_FILE, CONFIG_PATH, OLD_CONFIG_FILE, PROFILES, TMP_PATH
from .__common__ import EnigmaLight_log as log, getLogPath, getStaticColor, logException, rgbToHex, setClosest, showMessage
from .EL_Profiles import readProfile
from .EL_Service import ServiceWatch
from .EL_Socket import EL_Socket
from .EL_ThreadHelper import callLater, callOnMainThread
from .EL_Timer import ELightTimer

START_COMMAND = "/usr/bin/enigmalight -m 0 -f"
START_TIME = 15  # seconds until the daemon has to answer, also if the one before still ends
KILL_TIME = 5
SHUTDOWN_TIME = 6  # seconds the lights have to go off with the receiver
MODE_ENDING = "100"  # the daemon switches its lamps off and ends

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
	"picture_width": "size",
	"picture_source": "source",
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

# Moodlamps in the web remote -> number in the plugin
REMOTE_MOODLAMPS = {"static": "1", "test": "3", "fader": "4", "rainbow": "5"}


# These do not start the daemon
OFF = ("stop", "sleep", "radio")


def moveConfigFile():
	"""Until version 1.42 the file was in /etc, where no settings backup has it"""
	settings = config.plugins.enigmalight
	if settings.configfilepath.value not in (CONFIG_FILE, OLD_CONFIG_FILE) or not os.path.isfile(OLD_CONFIG_FILE):
		return
	if not os.path.isfile(CONFIG_FILE):
		try:
			os.makedirs(CONFIG_PATH, exist_ok=True)
			shutil.copyfile(OLD_CONFIG_FILE, CONFIG_FILE + ".new")
			os.replace(CONFIG_FILE + ".new", CONFIG_FILE)
			os.replace(OLD_CONFIG_FILE, OLD_CONFIG_FILE + ".moved")
		except OSError:
			logException()
			settings.configfilepath.value = CONFIG_FILE if os.path.isfile(CONFIG_FILE) else OLD_CONFIG_FILE
			return
		# the defaults were other ones, Enigma2 does not save a default
		for element, value in ((settings.type, "Atmolight"), (settings.rate, 38400)):
			if element.saved_value is None:
				element.value = value
				element.save()
	settings.configfilepath.value = CONFIG_FILE
	settings.configfilepath.save()
	configfile.save()


class Controller(threading.Thread):
	"""
	Starts, stops and controls the enigmalight daemon.

	The thread only asks the daemon for its state. Everything that touches the screens or starts programs runs in the
	main thread.
	"""

	def __init__(self):
		threading.Thread.__init__(self, name="EnigmaLight", daemon=True)
		moveConfigFile()
		self.sockClass = EL_Socket()
		self.timer = ELightTimer()
		self.service = ServiceWatch(self)
		self.hdr = 0  # format of the video, the numbers of Enigma2
		self.isRadioMode = False  # the lights only have another mode because of a radio channel
		self.isTuning = False  # the tuning screen shows the normal values, also at night
		self.night = self.timer.isNight()
		self.nightValues = {}

		self.session = None
		self.global_session = None
		self.currentScreen = None
		self.mainScreen = None
		self.infoTime = 0

		self.console = Console()
		self.httpServer = None
		self.configfile = None  # the one the daemon was started with

		self.startValue = None  # what to do as soon as the daemon runs
		self.startEnd = 0
		self.startNumber = 0
		self.killing = False
		self.wake = threading.Event()

		self.activeMode = None  # dynamic or moodlamp, the settings only have the mode for the next start
		self.isStandby = False
		self.lightsEnabled = False
		self.current_mode = "Off"
		self.current_resolution = "0x0"
		self.current_fps = "0"
		self.connectedAddres = None
		self.serverstate = False
		self.error = ""
		self.lastState = None  # in the log
		self.askError = True  # after an update the old daemon may still run, it has no answer

		config.misc.standbyCounter.addNotifier(self.enterStandby, initial_call=False)

		# The daemon may still run from before a restart of the GUI
		self.readInfo()
		self.wanted = {"0": "server", "2": "dynamic"}.get(self.current_mode, "moodlamp" if self.lightsEnabled else "off")
		self.wantedNumber = 0
		self.readNightValues()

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
				night = self.timer.isNight()
				if night != self.night:
					callOnMainThread(self.setNight, night)
			except Exception:
				logException()
			# nobody looks at the state without a screen
			self.wake.wait(5 if self.currentScreen is None else 0.5)
			self.wake.clear()

	def readInfo(self):
		"""Asks the daemon for its state"""
		mode = self.sockClass.getMode()
		if mode is None:
			self.current_mode = "Off"
			self.current_fps = "0"
			self.current_resolution = "0x0"
			self.connectedAddres = None
			self.serverstate = False
			self.error = ""
			self.askError = True
		else:
			error = self.sockClass.getError() if self.askError else None
			self.askError = error is not None
			self.error = "" if error in (None, "-") else error
			self.serverstate = self.sockClass.getServerState()
			self.current_fps = str(self.sockClass.getFPS())
			self.current_resolution = str(self.sockClass.getRes())
			self.connectedAddres = self.sockClass.getConnectedAddress() if mode == "0" and self.serverstate else None
			self.current_mode = mode
		self.lightsEnabled = self.current_mode in ("1", "2", "3", "4", "5")
		state = "mode %s, picture %s%s" % (self.current_mode, self.current_resolution, ", error: " + self.error if self.error else "")
		if state != self.lastState:
			self.lastState = state
			log("", self, state)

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
		elif settings.type.value == "Lamps":
			place = settings.type.getText()
		else:
			place = _("Local")

		current = self.current_mode  # the thread may change it
		if current == "0":
			mode = _("[Server] Client connected (%s)") % self.connectedAddres if self.serverstate else _("[Server] Idle")
		elif current == "2":
			mode = _("[Dynamic] %s | %s") % (place, self.current_resolution)
		elif current in MOODLAMP_NAMES:
			mode = "[%s] %s | %s" % (_("Moodlamp"), place, MOODLAMP_NAMES[current])
		else:
			mode = _("Off")

		if self.error:
			status = _("No connection: %s") % self.error
		elif self.lightsEnabled:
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
		self.service.setSession(session)
		if self.session is None:
			self.session = session

	def setScreen(self, screenInstance):
		self.currentScreen = screenInstance
		self.wake.set()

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
		self.readInfo()
		if not self.isStandby and self.lightsEnabled and Standby.inStandby:
			Standby.inStandby.onClose.append(self.leaveStandby)
			self.isStandby = True
			self.Control("grabber", "sleep")

	def leaveStandby(self):
		if self.isStandby:
			self.isStandby = False
			# no message can be opened while the standby screen closes
			callLater(0, self.Control, "grabber", "wakeup")

	def timerAction(self, action):
		if self.connectedAddres is None:
			if action == "off":
				self.isStandby = False  # they stay off after the standby
			self.Control("timer", "start" if action == "on" else "stop")

	#===============================================================================
	# Start and stop
	#===============================================================================
	def Toggle(self):
		self.readInfo()
		# while they are faded out the daemon still says that they are on
		self.Control("mode", "stop" if self.lightsEnabled and self.wanted != "off" else "start")

	def setCommand(self, data):
		self.sockClass.setCommand(data)
		self.wake.set()

	def Control(self, command, value):
		"""
		value: dynamic, moodlamp, server, configtest, sleep, wakeup, start (the mode of the settings), stop or radio
		(off because of a radio channel)
		Starts the daemon if it is not running and switches it to the wanted mode.
		"""
		log("", self, "%s %s" % (command, value))
		if value not in ("sleep", "radio"):
			self.isRadioMode = False
		if self.killing or self.startValue is not None:
			self.startValue = value  # only the last one counts
			return
		mode = self.sockClass.getMode()
		if mode is not None and mode != MODE_ENDING:
			self.switchMode(value)
		elif value not in OFF:
			self.startDaemon(value)

	def startDaemon(self, value):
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
			startcommand = "%s -c %s" % (START_COMMAND, shlex.quote(configfile))
		# the program and its scripts write their logs into the same folder
		startcommand = "ELIGHT_LOGPATH=%s ELIGHT_VERSION=%s %s" % (shlex.quote(getLogPath()), __version__, startcommand)
		log("", self, startcommand)
		self.startValue = value
		self.startEnd = time.monotonic() + START_TIME
		self.startNumber += 1
		self.runDaemon(self.startNumber, startcommand)

	def runDaemon(self, number, startcommand):
		if number != self.startNumber:
			return
		if self.sockClass.getMode() == MODE_ENDING and time.monotonic() < self.startEnd:
			callLater(0.5, self.runDaemon, number, startcommand)
		else:
			self.console.ePopen(startcommand, self.daemonStarted, [number, startcommand])

	def daemonStarted(self, result, retval, extra_args):
		number, startcommand = extra_args
		if number != self.startNumber:
			return
		result = str(result)
		if "already running" in result and time.monotonic() < self.startEnd:
			callLater(0.5, self.runDaemon, number, startcommand)
		elif "ERROR:" in result:
			log("", self, result)
			self.startValue = None
			showMessage(self.session, _("Error while starting EnigmaLight:\n\n%s") % result, "E", 15)
		else:
			callLater(0.3, self.waitForDaemon, number)

	def waitForDaemon(self, number):
		"""The daemon needs a moment to open its socket, longer while the receiver boots"""
		if number != self.startNumber:
			return
		if self.sockClass.ping():
			value = self.startValue
			self.startValue = None
			self.switchMode(value)
		elif time.monotonic() < self.startEnd:
			callLater(0.5, self.waitForDaemon, number)
		else:
			log("", self, "the program does not answer")
			self.startValue = None
			showMessage(self.session, _("Error while starting EnigmaLight:\n\n%s") % _("The program does not answer."), "E", 15)

	def getActiveMode(self):
		"""The daemon may run since before the start of the GUI"""
		if self.activeMode is None and self.lightsEnabled:
			self.activeMode = "dynamic" if self.current_mode == "2" else "moodlamp"
		return self.activeMode or self.getStartMode()

	def getStartMode(self):
		return "moodlamp" if config.plugins.enigmalight.mode.value == "1" else "dynamic"

	def switchMode(self, value):
		try:
			settings = config.plugins.enigmalight
			self.wantedNumber += 1
			if value in ("stop", "radio") or value == "sleep" and settings.standbymode.value == "0":
				self.wanted = "off"
				self.setStatusBarInfo(_("Stop lights.."))
				server = settings.server.value and not settings.network_onoff.value
				self.setCommand(self.getFade() + ("set mode 0\n" if server else "set mode stop\n"))
				# not before the lights are faded out
				callLater(int(settings.fade.value) / 1000 + 0.2, self.switchWledOff, self.wantedNumber)
				if value == "stop":
					self.showInfo(_("Control: Lights disabled."))
				return

			self.setStatusBarInfo(_("Start lights.."))
			if value == "sleep":
				self.wanted = "moodlamp"
				self.setCommand(self.getFade())
				self.writeMoodlamp()
				return
			if value == "configtest":
				self.wanted = self.activeMode = "moodlamp"
				self.setCommand("set threshold 0\nset mode 3\n")
				self.showInfo(_("Control: Lights enabled, mode[test]"))
				return
			if value == "server":
				self.wanted = "server"
				self.setCommand("set mode 0\n")
			else:
				if value == "wakeup":
					self.activeMode = self.getActiveMode()
				else:
					self.activeMode = value if value in ("dynamic", "moodlamp") else self.getStartMode()
				self.wanted = self.activeMode
				self.setCommand(self.getFade())
				self.writeMode()
				if self.wanted == "moodlamp":
					self.showInfo(_("Control: Lights enabled, mode[%s]") % settings.moodlamp_mode.getText())
				else:
					self.showInfo(_("Control: Lights enabled."))
			self.writeSettings()
			if self.wanted != "server":
				if value in ("start", "wakeup"):  # somebody who chooses a mode gets it, also with a radio channel
					self.setRadio(self.service.isRadio(), True)
				self.service.check()
		except Exception:
			logException(self.session)

	def switchWledOff(self, number=None):
		"""Without this WLED shows its own effect again when no more colors arrive"""
		settings = config.plugins.enigmalight
		if number is not None and (number != self.wantedNumber or self.startValue is not None):
			return  # the lights are or go on again
		self.wake.set()  # they are faded out now, show it
		if settings.wled_end.value != "effect" and not settings.network_onoff.value:
			from .EL_Wled import switchOff
			preset = settings.wled_preset.value if settings.wled_end.value == "preset" else 0
			# the file of a test becomes the real one
			configfile = self.configfile if self.configfile and os.path.isfile(self.configfile) else settings.configfilepath.value
			return switchOff(configfile, preset)

	#===============================================================================
	# Radio, HDR and night
	#===============================================================================
	def isDynamic(self):
		return self.wanted == "dynamic" and self.sockClass.connected

	def setRadio(self, radio, started=False):
		"""
		A radio channel begins or ends. started: the lights were just switched on, then they are not switched off
		again at once.
		"""
		wanted = config.plugins.enigmalight.radio.value
		if self.isStandby or Standby.inStandby is not None:
			return
		if radio and self.isDynamic() and wanted != "same":
			if wanted == "moodlamp":
				self.isRadioMode = True
				self.wanted = "moodlamp"
				self.writeMoodlamp()
			elif not started:
				self.isRadioMode = True
				self.Control("service", "radio")
		elif not radio and self.isRadioMode:
			self.isRadioMode = False
			self.Control("service", "wakeup")

	def setHdr(self, hdr):
		if hdr != self.hdr:
			self.hdr = hdr
			log("", self, "HDR format of the video: %d" % hdr)
			if self.isDynamic():
				self.setCommand("set hdr %d\n" % hdr)

	def setTuning(self, active):
		self.isTuning = active
		self.setNight(self.night)

	def readNightValues(self):
		"""The values of another profile, the settings are not changed"""
		self.nightValues = {}
		name = config.plugins.enigmalight.night_mode.value
		if self.night and not self.isTuning and name != "dark":
			try:
				self.nightValues = readProfile(name)
			except OSError as err:
				log("", self, str(err))

	def setNight(self, night):
		if night != self.night:
			log("", self, "the night %s" % ("begins" if night else "ends"))
		self.night = night
		had = bool(self.nightValues)
		self.readNightValues()
		if self.wanted in ("dynamic", "moodlamp") and self.sockClass.connected:
			self.setCommand(self.getFade())
			if had or self.nightValues:
				self.writeSettings()

	def getFade(self):
		"""The time to fade and the brightness of all lights together"""
		settings = config.plugins.enigmalight
		dark = self.night and not self.isTuning and settings.night_mode.value == "dark"
		return "set fade %s\nset dim %s\n" % (settings.fade.value, settings.night_brightness.value if dark else "100")

	def killEnigmalight(self, value=None):
		"""
		First ask the daemon to switch the lights off, then make sure that it is gone.
		value: how to start it again after that, see Control. A function of a screen can't be used here, the screen
		may be closed until then.
		"""
		self.startNumber += 1  # forget a start that is not finished
		self.startValue = value
		if self.killing:
			return
		self.killing = True
		self.setStatusBarInfo(_("killEnigmalight.."))
		self.wanted = "off"
		self.wantedNumber += 1
		self.setCommand("set fade 0\nset mode stop\n")
		callLater(0.5, self.waitForEnd, time.monotonic() + KILL_TIME)

	def waitForEnd(self, end):
		if self.sockClass.getMode() is not None and time.monotonic() < end:
			callLater(0.5, self.waitForEnd, end)
		else:
			self.console.ePopen("killall -9 enigmalight", self.killFinished, [None])

	def killFinished(self, result, retval, extra_args):
		self.killing = False
		if self.startValue is None or self.startValue in OFF:
			self.switchWledOff()
		self.sockClass.close()
		self.wake.set()
		self.setStatusBarInfo(_("Enigmalight killed."))
		self.showInfo(_("Enigmalight killed."))
		value = self.startValue
		self.startValue = None
		if value is not None and value not in OFF:
			self.startDaemon(value)

	def shutdown(self):
		"""The receiver goes off. There is no main loop any more, so this waits until the lights are off"""
		mode = self.sockClass.getMode()
		if mode is None:
			return
		self.wanted = "off"
		self.setCommand("set fade 0\nset mode stop\n")
		threads = self.switchWledOff() if mode != "0" else None
		end = time.monotonic() + SHUTDOWN_TIME
		while self.sockClass.getMode() is not None and time.monotonic() < end:
			time.sleep(0.1)
		for thread in threads or ():
			thread.join(max(0, end - time.monotonic()))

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
	def isMoodlamp(self):
		"""What the lights show at the moment, in standby or with a radio channel it is not the chosen mode"""
		mode = self.wanted if self.wanted in ("dynamic", "moodlamp") else self.getActiveMode()
		return mode == "moodlamp"

	def writeMode(self):
		"""The mode the lights have or get"""
		if self.isMoodlamp():
			self.writeMoodlamp()
		else:
			self.writeDynamic()

	def writeMoodlamp(self):
		settings = config.plugins.enigmalight
		mode = settings.moodlamp_mode.value
		data = "set threshold 0\n%sset mode %s\n" % (self.getEffect(), mode)
		if mode == "1":
			data += self.getStaticColor()
		self.setCommand(data)

	def writeDynamic(self):
		self.setCommand("set threshold %s\nset mode 2\n" % config.plugins.enigmalight.threshold.value)

	def getStaticColor(self):
		return "set static_color %s\n" % rgbToHex(*getStaticColor())

	def getEffect(self):
		"""Brightness and speed of the color fader or the rainbow"""
		settings = config.plugins.enigmalight
		values = {
			"4": (settings.moodlamp_fader_brightness, settings.moodlamp_fader_speed),
			"5": (settings.moodlamp_rainbow_brightness, settings.moodlamp_rainbow_speed)
		}.get(settings.moodlamp_mode.value)
		return "set moodlamp_brightness %s\nset moodlamp_speed %s\n" % (round(values[0].value * 2.55), values[1].value) if values else ""

	def getAdjust(self):
		settings = config.plugins.enigmalight
		if settings.network_onoff.value:  # only for the lights of this receiver
			return ""
		if settings.use_live_adjust.value == "true":
			return "set adjust %s %s %s true\n" % (settings.adjustr.value, settings.adjustg.value, settings.adjustb.value)
		return "set adjust 0 0 0 false\n"

	def getOption(self, name):
		value = self.nightValues.get(name) or getattr(config.plugins.enigmalight, name).value
		return "set %s %s\n" % (OPTIONS[name], value)

	def writeSettings(self):
		"""Send all values"""
		moodlamp = self.isMoodlamp()
		options = [self.getOption(name) for name in OPTIONS if not (moodlamp and name == "threshold")]
		self.setCommand(self.getFade() + self.getAdjust() + "".join(options) + "set hdr %d\n" % self.hdr)

	def sendAll(self):
		if self.lightsEnabled and self.sockClass.ping():
			self.setStatusBarInfo(_("Set all values.."))
			self.writeMode()
			self.writeSettings()

	def setLightMode(self, mode):
		"""1 = moodlamp, 2 = dynamic, also for the next start"""
		config.plugins.enigmalight.mode.value = mode
		config.plugins.enigmalight.mode.save()
		self.Control("mode", self.getStartMode())

	def switchLightMode(self):
		"""For a key of the remote control"""
		self.readInfo()
		if self.lightsEnabled:
			self.setLightMode("1" if self.current_mode == "2" else "2")
		else:
			showMessage(self.session, _("Can't switch mode, Lights are disabled."))

	def nextProfile(self):
		"""For a key of the remote control"""
		presets = config.plugins.enigmalight.presets
		names = [x[0] for x in PROFILES]
		if self.loadProfile(names[(names.index(presets.value) + 1) % len(names)]):
			showMessage(self.session, presets.getText(), timeout=2)

	def loadProfile(self, name):
		settings = config.plugins.enigmalight
		if name not in [x[0] for x in PROFILES]:
			return False
		try:
			values = readProfile(name)
		except OSError:
			logException()
			showMessage(self.session, _("Can't get settings from profile..."), "W", 10)
			return False
		log("", self, "color profile %s" % name)
		settings.presets.value = name
		settings.presets.save()
		for option, value in values.items():
			element = getattr(settings, option)
			if not setClosest(element, value):
				element.value = element.default
			element.save()
		configfile.save()
		self.nightValues = {}
		self.readInfo()
		if self.lightsEnabled:
			self.writeSettings()
		return True

	def changeValue(self, element):
		"""A setting was changed in a screen, show the effect at once"""
		settings = config.plugins.enigmalight
		if any(element is x for x in (settings.night, settings.night_start, settings.night_end, settings.night_mode, settings.night_brightness)):
			self.setNight(self.timer.isNight())
			return
		if any(element is x for x in (settings.hdr, settings.hdr_unknown)):
			self.service.check()
			return
		if not self.lightsEnabled:
			return
		moodlamp = self.current_mode != "2"
		if element is settings.mode:
			if self.activeMode != self.getStartMode():
				self.activeMode = self.wanted = self.getStartMode()
				self.isRadioMode = False
				self.writeMode()
				self.service.check()
		elif element is settings.moodlamp_mode:
			if moodlamp:
				self.writeMoodlamp()
		elif element in (settings.adjustr, settings.adjustg, settings.adjustb, settings.use_live_adjust):
			self.setCommand(self.getAdjust())
		elif any(element is x for x in (settings.moodlamp_static_color_r, settings.moodlamp_static_color_g, settings.moodlamp_static_color_b, settings.moodlamp_static_brightness)):
			if moodlamp:
				self.setCommand(self.getStaticColor())
		elif any(element is x for x in (settings.moodlamp_fader_brightness, settings.moodlamp_fader_speed, settings.moodlamp_rainbow_brightness, settings.moodlamp_rainbow_speed)):
			if moodlamp:
				self.setCommand(self.getEffect())
		elif not (moodlamp and element is settings.threshold):  # it would make dark colors black
			for name in OPTIONS:
				if element is getattr(settings, name):
					self.setCommand(self.getOption(name))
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
		self.nightValues.pop(name, None)
		self.setCommand(self.getOption(name))
		return True

	def setRemoteMoodlamp(self, mode, color=None):
		"""Switches the moodlamp on. color: RRGGBB"""
		settings = config.plugins.enigmalight
		if mode not in REMOTE_MOODLAMPS:
			return False
		if color is not None:
			value = bytes.fromhex(str(color).lstrip("#"))  # ValueError if it is no color
			if len(value) != 3:
				return False
			for element, number in zip((settings.moodlamp_static_color_r, settings.moodlamp_static_color_g, settings.moodlamp_static_color_b), value):
				element.value = number
				element.save()
		settings.moodlamp_mode.value = REMOTE_MOODLAMPS[mode]
		settings.moodlamp_mode.save()
		self.Control("remote", "moodlamp")
		return True

	def setRemote(self, data):
		"""The commands of the web interface, only the first known one is used. Returns False if it is not possible"""
		if "lights" in data:
			return self.setRemoteLights(data["lights"])
		if "color" in data:
			return self.setRemoteMoodlamp("static", data["color"])
		if "moodlamp" in data:
			return self.setRemoteMoodlamp(data["moodlamp"])
		if "profile" in data:
			return self.loadProfile(str(data["profile"]))
		return self.handleWebRemote(data["option"], str(data["value"]))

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
			"lights": self.lightsEnabled and self.wanted != "off",
			"mode": "moodlamp" if self.isMoodlamp() else "dynamic",
			"moodlamp": {value: name for name, value in REMOTE_MOODLAMPS.items()}.get(settings.moodlamp_mode.value),
			"color": rgbToHex(settings.moodlamp_static_color_r.value, settings.moodlamp_static_color_g.value, settings.moodlamp_static_color_b.value),
			"profile": settings.presets.value,
			"night": self.night,
			"status": self.getStatusText(),
			"options": {option: getattr(settings, name).value for option, name in REMOTE_OPTIONS.items()}
		}
