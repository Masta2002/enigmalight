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
import glob
import os
import socket
import sys
from datetime import datetime
from time import strftime
from traceback import format_exc

from Components.config import config

from . import __version__, _, PLUGIN_PATH, TMP_PATH

skinLoaded = None
logDay = None
logFile = None  # this start of Enigma2 writes into it

MAX_LOG_SIZE = 1000000
KEEP_LOGS = 5  # of every kind


def isDisk(path):
	"""False if the folder would be created in the flash because no disk is mounted"""
	path = os.path.realpath(path)
	while not os.path.isdir(path) and path != os.path.dirname(path):
		path = os.path.dirname(path)
	try:
		return os.stat(path).st_dev not in [os.stat(x).st_dev for x in ("/", "/media")]  # /media can be a tmpfs of its own
	except OSError:
		return False


def getLogFolder():
	"""The folder of the settings, empty if its disk is missing"""
	path = config.plugins.enigmalight.log_path.value.rstrip("/")
	return "" if (path + "/").startswith(("/hdd/", "/media/")) and not isDisk(path) else path


def getLogPath():
	"""The folder for the logs of the plugin, the program and the scripts. /tmp without debug logs, that spares the flash"""
	return config.plugins.enigmalight.EnableEventLog.value == "file" and getLogFolder() or TMP_PATH


def getNewLog(name, extension):
	"""Name with version and time for a new log, the oldest ones are deleted. Raises OSError"""
	path = getLogPath()
	os.makedirs(path, exist_ok=True)
	files = sorted(glob.glob(os.path.join(glob.escape(path), name + "_[0-9]*")), key=os.path.getmtime)
	for filename in files[:max(0, len(files) - KEEP_LOGS + 1)]:
		os.remove(filename)
	return os.path.join(path, "%s_%s_%s%s" % (name, __version__, strftime("%Y%m%d_%H%M%S"), extension))


def getLogHeader():
	"""The first lines of a new log: what runs on which receiver"""
	image = readLine("/etc/issue").replace("\\n", "").replace("\\l", "").replace("Welcome to ", "").strip() or "unknown"
	return "EnigmaLight %s, box: %s, %s, %s, image: %s, Python %s\n" % ((__version__,) + getBoxInformation() + (image, sys.version.split()[0]))


def logTime():
	"""Hour:minutes:seconds.milliseconds for a line, the first line of a day or file also gets a line with the date"""
	global logDay
	now = datetime.now()
	day = now.strftime("%Y-%m-%d")
	clock = "%s.%03d" % (now.strftime("%H:%M:%S"), now.microsecond // 1000)
	header = "" if day == logDay else "%s === %s ===\n" % (clock, day)
	logDay = day
	return header + clock


def EnigmaLight_log(level="", parent=None, string=""):
	"""Debug output, off by default. It goes to the console or also to a file in the chosen folder."""
	global logDay, logFile
	target = config.plugins.enigmalight.EnableEventLog.value
	if target == "0":
		return
	function = sys._getframe(1).f_code.co_name
	place = "%s::%s" % (parent.__class__.__name__, function) if parent is not None else function
	line = "[%s] %s%s" % (level or "D", place, " > " + string if string else "")
	print("[EnigmaLight] " + line)
	if target == "file":
		try:
			if logFile is None or os.path.dirname(logFile) != getLogPath() or os.path.isfile(logFile) and os.path.getsize(logFile) > MAX_LOG_SIZE:
				logFile = getNewLog("enigmalight_gui", ".log")
				logDay = None
				header = getLogHeader()
			else:
				header = ""
			with open(logFile, "a", encoding="utf-8") as logfile:
				logfile.write("%s%s %s\n" % (header, logTime(), line))
		except OSError as err:
			print("[EnigmaLight] can't write the log: %s" % err)


def logException(session=None):
	"""To be called in an except block: saves the traceback and shows it, if the user wants to see errors"""
	error = format_exc()
	print("[EnigmaLight] " + error)
	try:
		with open(getNewLog("enigmalight_crash", ".txt"), "w", encoding="utf-8") as crashfile:
			crashfile.write(strftime("%Y-%m-%d %H:%M:%S\n") + error)
	except OSError as err:
		print("[EnigmaLight] can't write the crash file: %s" % err)
	if session is not None and config.plugins.enigmalight.message_error_onoff.value:
		showError(session, error)


def testDaemonConnectivity(ip, port):
	"""Returns True if a boblight server answers on this address"""
	try:
		socket.create_connection((ip, port), timeout=5).close()
		return True
	except OSError:
		return False


def loadEnigmalightSkin():
	"""Loads the font and the screens. Enigma2 forgets both when the skin is changed without a restart"""
	global skinLoaded
	from enigma import addFont, getDesktop
	from skin import AttributeParser, domScreens, loadSkin

	path = PLUGIN_PATH + "/skins/default/"
	width = getDesktop(0).size().width()
	pictures = "wqhd" if width > 1920 else "fullhd" if width > 1280 else "hd"
	if skinLoaded != pictures or "EL_Screen_MainMenu" not in domScreens:
		addFont(path + "OpenSans.ttf", "OpenSans", 100, False)
		loadSkin(path + "skin.xml")
		screens = [x[0] for name, x in domScreens.items() if name.startswith("EL_Screen_")]
		if pictures != "fullhd":
			usePictures(pictures, screens)
		if not hasattr(AttributeParser, "valueFont"):
			renameAttribute("valueFont", "secondfont", screens)  # the name in OpenViX
		skinLoaded = pictures


def renameAttribute(old, new, screens):
	for screen in screens:
		for element in screen.iter():
			if old in element.attrib:
				element.set(new, element.attrib.pop(old))


def usePictures(folder, screens):
	"""The skin names the pictures for 1920x1080. Takes those of the other folder, where there are some"""
	for screen in screens:
		for element in screen.iter():
			for attribute in ("pixmap", "selectionPixmap", "backgroundPixmap"):
				filename = element.get(attribute, "").replace("/fullhd/", f"/{folder}/")
				if filename and os.path.isfile(filename):
					element.set(attribute, filename)


def readLine(filename):
	try:
		with open(filename, encoding="utf-8", errors="replace") as handle:
			return handle.readline().strip()
	except OSError:
		return ""


def getBoxInformation():
	"""Returns model, chipset and architecture"""
	model = ""
	for name in ("vumodel", "gbmodel", "hwmodel", "boxtype", "model"):
		model = readLine("/proc/stb/info/" + name)
		if model:
			break
	return model or "unknown", readLine("/proc/stb/info/chipset") or "unknown", os.uname().machine


def setClosest(element, value):
	"""
	Sets a ConfigSelection that holds numbers. The profiles and the web remote may write 0.0 where the list has 0.00.
	Returns False and changes nothing if there is no such number.
	"""
	choices = [str(x) for x in element.choices]
	if value in choices:
		element.value = value
		return True
	try:
		number = float(value)
	except ValueError:
		return False
	for choice in choices:
		if float(choice) == number:
			element.value = choice
			return True
	return False


def getRGB(r, g, b):
	return (r << 16) | (g << 8) | b


def getStaticColor():
	"""Red, green and blue of the moodlamp with its brightness"""
	settings = config.plugins.enigmalight
	return [round(x.value * settings.moodlamp_static_brightness.value / 100) for x in (settings.moodlamp_static_color_r, settings.moodlamp_static_color_g, settings.moodlamp_static_color_b)]


def Clamp(value, minv, maxv):
	return max(minv, min(maxv, value))


def rgbToHex(r, g, b):
	return "%02X%02X%02X" % (r, g, b)


def showMessage(session, message, msg_type="I", timeout=3):
	"""msg_type: I = info, W = warning, E = error"""
	if session is None:
		return
	from Screens.MessageBox import MessageBox
	types = {"W": MessageBox.TYPE_WARNING, "E": MessageBox.TYPE_ERROR}
	session.open(MessageBox, message, types.get(msg_type, MessageBox.TYPE_INFO), timeout=timeout)


def showError(session, error, timeout=10):
	showMessage(session, _("UNEXPECTED ERROR: \n\n") + error, "E", timeout)
