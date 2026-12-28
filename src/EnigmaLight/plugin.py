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
from Components.config import config
from Plugins.Plugin import PluginDescriptor

from . import _

GUI_RESTART = (3, 5, 6, 15, 17)  # restart, after an error, debug, Kodi and RetroGaming. The receiver stays on

controller = None


def getController(session=None):
	"""The controller and its thread are only started if they are needed"""
	global controller
	if controller is None:
		from .EL_Control import Controller
		controller = Controller()
		controller.start()
	if session is not None:
		controller.setGlobalSession(session)
	return controller


def isDaemonRunning():
	"""The lights stay on when Enigma2 restarts"""
	import socket
	try:
		socket.create_connection(("127.0.0.1", 6767), timeout=0.5).close()
		return True
	except OSError:
		return False


def sessionstart(reason, session=None, **kwargs):
	if reason != 0 or session is None:
		return
	settings = config.plugins.enigmalight
	autostart = {"1": "server", "2": "dynamic", "3": "moodlamp"}.get(settings.autostart.value)
	if autostart or settings.timer_onoff.value or settings.remote_server.value or isDaemonRunning():
		instance = getController(session)
		if autostart:
			instance.Control("start", autostart)
		if settings.remote_server.value:
			instance.updateServer()


def getQuitCode():
	"""Why Enigma2 ends. OpenViX has no quitMainloopCode, there only the open dialog knows it"""
	from Screens import Standby
	if hasattr(Standby, "quitMainloopCode"):
		return Standby.quitMainloopCode
	from Screens.InfoBar import InfoBar
	session = getattr(InfoBar.instance, "session", None)
	return getattr(getattr(session, "current_dialog", None), "retval", None)


def autostart(reason, **kwargs):
	"""The lights go off with the receiver. Later it is too late, the network ends before the programs"""
	if reason == 1:
		if getQuitCode() not in GUI_RESTART and isDaemonRunning():
			from .EL_Control import Controller
			(controller or Controller()).shutdown()


def main(session, **kwargs):
	from .__common__ import loadEnigmalightSkin
	from .EL_MainMenu import EL_Screen_MainMenu
	loadEnigmalightSkin()
	session.open(EL_Screen_MainMenu, getController(session))


def toggle(session, **kwargs):
	getController(session).Toggle()


def nextProfile(session, **kwargs):
	getController(session).nextProfile()


def switchMode(session, **kwargs):
	getController(session).switchLightMode()


def Plugins(**kwargs):
	# Only for the keys. Enigma2 saves the place in the sorted list, so new names have to come after the others
	keys = getattr(PluginDescriptor, "WHERE_BUTTONSETUP", PluginDescriptor.WHERE_EXTENSIONSMENU)
	return [
		PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, needsRestart=False, fnc=sessionstart),
		PluginDescriptor(name=_("EnigmaLight"), description=_("TV backlight"), where=PluginDescriptor.WHERE_PLUGINMENU, icon="button.png", needsRestart=False, fnc=main),
		PluginDescriptor(name=_("EnigmaLight | on/off"), description=_("TV backlight"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, needsRestart=False, fnc=toggle),
		PluginDescriptor(name=_("EnigmaLight | Settings"), description=_("Enigmalight GUI"), where=PluginDescriptor.WHERE_EXTENSIONSMENU, needsRestart=False, fnc=main),
		PluginDescriptor(name=_("EnigmaLight | profile: next"), description=_("TV backlight"), where=keys, needsRestart=False, fnc=nextProfile),
		PluginDescriptor(name=_("EnigmaLight | switch dynamic/moodlamp"), description=_("TV backlight"), where=keys, needsRestart=False, fnc=switchMode),
		PluginDescriptor(where=PluginDescriptor.WHERE_AUTOSTART, needsRestart=False, fnc=autostart)
	]
