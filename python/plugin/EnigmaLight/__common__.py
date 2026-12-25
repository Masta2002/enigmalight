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
import socket
import sys
from time import strftime
from traceback import format_exc

from Components.config import config

from . import _, CRASH_FILE, PLUGIN_PATH, TMP_PATH

skinLoaded = False


def EnigmaLight_log(level="", parent=None, string=""):
	"""Debug output, off by default. It can go to the console or also to a file."""
	target = config.plugins.enigmalight.EnableEventLog.value
	if target == "0":
		return
	function = sys._getframe(1).f_code.co_name
	place = "%s::%s" % (parent.__class__.__name__, function) if parent is not None else function
	line = "[%s] %s%s" % (level or "D", place, " > " + string if string else "")
	print("[EnigmaLight] " + line)
	if target == "2":
		try:
			os.makedirs(TMP_PATH, exist_ok=True)
			with open(TMP_PATH + "/enigmalight_gui.log", "a", encoding="utf-8") as logfile:
				logfile.write("%s %s\n" % (strftime("%H:%M:%S"), line))
		except OSError as err:
			print("[EnigmaLight] can't write the log: %s" % err)


def logException(session=None):
	"""To be called in an except block: saves the traceback and shows it, if the user wants to see errors"""
	error = format_exc()
	print("[EnigmaLight] " + error)
	try:
		os.makedirs(TMP_PATH, exist_ok=True)
		with open(CRASH_FILE, "w", encoding="utf-8") as crashfile:
			crashfile.write(error)
	except OSError as err:
		print("[EnigmaLight] can't write the crash file: %s" % err)
	if session is not None and config.plugins.enigmalight.message_error_onoff.value:
		showError(session, error)


def rmFile(filename):
	try:
		os.remove(filename)
	except FileNotFoundError:
		pass
	except OSError as err:
		print("[EnigmaLight] can't remove %s: %s" % (filename, err))


def testDaemonConnectivity(ip, port):
	"""Returns True if a boblight server answers on this address"""
	try:
		socket.create_connection((ip, port), timeout=5).close()
		return True
	except OSError:
		return False


def loadEnigmalightSkin():
	"""Loads the font and the screens when the plugin is opened for the first time"""
	global skinLoaded
	if skinLoaded:
		return
	from enigma import addFont, getDesktop
	from skin import loadSkin

	path = PLUGIN_PATH + "/skins/default/"
	addFont(path + "OpenSans.ttf", "OpenSans", 100, False)
	width = getDesktop(0).size().width()
	loadSkin(path + ("skin-wqhd.xml" if width > 1920 else "skin-fullhd.xml" if width > 1280 else "skin-hd.xml"))
	skinLoaded = True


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
