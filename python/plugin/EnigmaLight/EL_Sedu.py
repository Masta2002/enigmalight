# -*- coding: utf-8 -*-
"""
EnigmaLight: the settings that are stored in a SEDU controller

The controller shows an effect while it gets no colors. The effect is changed at once, it is only kept without power
if it is saved in the controller.

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import os
from queue import Queue
from threading import Event, Thread

from Components.config import config, ConfigSelection

from . import _
from .EL_ScreenBase import entry, section
from .EL_ThreadHelper import callLater, callOnMainThread

# text, number of the effect, its color
EFFECTS = {
	"none": (_("none"), 0x00, "FF0000"),
	"redwave": (_("Red wave"), 0x05, "FF0000"),
	"randomfader": (_("Random fader"), 0x03, "FF0000"),
	"colorwave": (_("Color wave"), 0x06, "0000FF"),
	"diyfader": (_("DIY fader"), 0x04, "FF0000"),
	"blob": (_("Blob"), 0x07, "FF0000"),
	"blobpastel": (_("Blob pastel"), 0x08, "FF0000"),
	"glitterwhite": (_("Glitter bright"), 0x09, "FF0000"),
	"glitterdark": (_("Glitter dark"), 0x0A, "FF0000"),
	"fire": (_("Fire"), 0x0B, "FF0000"),
	"spark": (_("Sparks"), 0x0C, "FF0000")
}
SAVE_COMMAND = bytes.fromhex("A55AFFC2A50D")

OPEN_DELAY = 1  # seconds, the controller starts when the port is opened


def effectCommand(name):
	text, number, color = EFFECTS[name]
	return bytes.fromhex("A55AFFC0%02X%sFF0A02010D" % (number, color))


def openPort(path):
	"""500000 baud, 8N1, no flow control"""
	import termios
	handle = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
	try:
		attributes = termios.tcgetattr(handle)
		attributes[0] = attributes[1] = attributes[3] = 0
		attributes[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
		attributes[4] = attributes[5] = termios.B500000
		termios.tcsetattr(handle, termios.TCSANOW, attributes)
		os.set_blocking(handle, True)
	except Exception as err:
		os.close(handle)
		raise OSError("%s: %s" % (path, err)) from err
	return handle


class Sender(Thread):
	"""Keeps the port open, otherwise the controller starts again and forgets an effect that is not saved"""

	def __init__(self, path):
		Thread.__init__(self, daemon=True)
		self.path = path
		self.commands = Queue()
		self.stopped = Event()

	def run(self):
		handle = None
		while True:
			data, finished = self.commands.get()
			if data is None or self.stopped.is_set():
				break
			error = None
			try:
				if handle is None:
					handle = openPort(self.path)
					if self.stopped.wait(OPEN_DELAY):
						break
				while data:
					data = data[os.write(handle, data):]
			except OSError as err:
				error = str(err)
				if handle is not None:
					os.close(handle)
					handle = None
			callOnMainThread(finished, error)
		if handle is not None:
			os.close(handle)

	def send(self, data, finished):
		self.commands.put((data, finished))

	def stop(self):
		self.stopped.set()
		self.commands.put((None, None))


class Sedu:
	"""show is called with a text for the user"""

	def __init__(self, controller, show):
		self.controller = controller
		self.show = show
		self.effect = ConfigSelection(default="", choices=[("", _("not changed"))] + [(name, x[0]) for name, x in EFFECTS.items()])
		self.storage = ConfigSelection(choices=[("", _("press OK"))])
		self.sender = None
		self.waiting = None  # command and text while the daemon ends
		self.restart = None
		self.closed = False

	def getEntries(self):
		return [
			section(_("[ SEDU controller ]")),
			entry(_("- Effect without a signal:"), self.effect),
			entry(_("- Save the effect in the controller:"), self.storage)
		]

	def changeEffect(self):
		if self.effect.value:
			self.send(effectCommand(self.effect.value), _("Sent to the controller: %s") % self.effect.getText())

	def store(self):
		if not self.effect.value:
			self.show(_("Choose an effect first"))
			return
		# the effect again, it is lost if the port was closed in the meantime
		self.send(effectCommand(self.effect.value) + SAVE_COMMAND, _("Sent to the controller to be saved: %s") % self.effect.getText())

	def send(self, data, text):
		"""The daemon uses the port itself, so it has to end first"""
		waits = self.waiting is not None
		self.waiting = (data, text)
		if waits:
			return
		if self.controller.sockClass.getMode() is not None:
			self.restart = "wakeup" if self.controller.lightsEnabled else "server"
			self.controller.killEnigmalight()
		self.sendWaiting()

	def sendWaiting(self):
		if self.closed or self.waiting is None:
			return
		if self.controller.killing:
			callLater(0.3, self.sendWaiting)
			return
		data, text = self.waiting
		self.waiting = None
		path = config.plugins.enigmalight.output.value
		if self.sender is not None and self.sender.path != path:
			self.release()
		if self.sender is None:
			self.sender = Sender(path)
			self.sender.start()
		self.sender.send(data, lambda error: self.finished(error, text))

	def finished(self, error, text):
		if not self.closed:
			self.show(_("The controller can't be reached:\n%s") % error if error else text)

	def release(self):
		"""Closes the port, the daemon needs it"""
		self.waiting = None
		if self.sender is not None:
			self.sender.stop()
			self.sender = None

	def close(self):
		self.closed = True
		self.release()
		if self.restart is not None:
			# also waits a moment, so the port is closed until then
			self.controller.killEnigmalight(self.restart)
