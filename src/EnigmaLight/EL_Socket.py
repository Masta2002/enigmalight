# -*- coding: utf-8 -*-
"""
Connection to the enigmalight daemon on this receiver

EnigmaLight Plugin by Speedy1985, 2014

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import socket
from threading import RLock

from .__common__ import EnigmaLight_log as log

HOST = "127.0.0.1"
PORT = 6767


class EL_Socket:
	"""
	The controller thread asks for the state, the screens send commands from the main thread.
	The lock keeps a question and its answer together.
	"""

	def __init__(self):
		self.sock = None
		self.failed = False
		self.lock = RLock()

	@property
	def connected(self):
		return self.sock is not None

	def connect(self):
		with self.lock:
			if self.sock is None:
				try:
					self.sock = socket.create_connection((HOST, PORT), timeout=2)
					self.failed = False
				except OSError as err:
					if not self.failed:  # only once, the state is asked all the time
						log("", self, "no connection: %s" % err)
					self.failed = True
			return self.connected

	def close(self):
		with self.lock:
			if self.sock is not None:
				self.sock.close()
				self.sock = None

	def getCommand(self, command):
		"""Send a question and return the answer, None without a connection"""
		with self.lock:
			if not self.connect():
				return None
			try:
				self.sock.sendall((command + "\n").encode("utf-8"))
				answer = self.sock.recv(1024).decode("utf-8", "replace")
				if answer:
					return answer
				log("", self, "the daemon closed the connection")
			except OSError as err:
				log("", self, "%s: %s" % (command, err))
			# A late answer would be taken for the answer of the next question
			self.close()
			return None

	def setCommand(self, data):
		"""Send one or more lines, there is no answer. Returns 1 or None"""
		if not self.connect():
			return None
		try:
			self.sock.sendall(data.lower().encode("utf-8"))
			return 1
		except (AttributeError, OSError) as err:  # AttributeError: closed by the other thread in this moment
			log("", self, str(err))
			self.close()
			return None

	def ping(self):
		return self.getCommand("ping") == "ping"

	def getMode(self):
		return self.getCommand("get mode")

	def getError(self):
		"""The names of the devices that do not work, - if there is no error"""
		return self.getCommand("get error")

	def getFPS(self):
		return self.getCommand("get fps")

	def getRes(self):
		return self.getCommand("get res")

	def getConnectedAddress(self):
		return self.getCommand("get connectedaddress")

	def getServerState(self):
		return self.getCommand("get clientconnected") == "1"
