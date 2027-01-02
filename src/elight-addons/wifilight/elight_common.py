# -*- coding: utf-8 -*-
"""
Used by all scripts that send colors to lamps in the network.

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import glob
import json
import os
import socket
import struct
import threading
import time

try:
	import fcntl
except ImportError:  # not on Linux
	fcntl = None

TMP_PATH = "/tmp/enigmalight"  # NOSONAR only root writes there
MDNS = ("224.0.0.251", 5353)  # NOSONAR the address of mDNS


class Log:

	def __init__(self, name):
		self.path = os.environ.get("ELIGHT_LOGPATH") or TMP_PATH
		self.name = name
		self.filename = None
		self.day = None
		self.lock = threading.Lock()

	def newFile(self):
		"""name_version_date_time.log, the plugin sets the version. Only the last five are kept"""
		os.makedirs(self.path, exist_ok=True)
		files = sorted(glob.glob(os.path.join(glob.escape(self.path), self.name + "_[0-9]*")), key=os.path.getmtime)
		for filename in files[:max(0, len(files) - 4)]:
			os.remove(filename)
		version = os.environ.get("ELIGHT_VERSION")
		self.filename = os.path.join(self.path, "%s%s_%s.log" % (self.name, "_" + version if version else "", time.strftime("%Y%m%d_%H%M%S")))
		self.day = None

	def __call__(self, text):
		now = time.time()
		day = time.strftime("%Y-%m-%d", time.localtime(now))
		clock = "%s.%03d" % (time.strftime("%H:%M:%S", time.localtime(now)), now % 1 * 1000)
		line = "%s %s" % (clock, text)
		with self.lock:
			try:
				if self.filename is None or os.path.isfile(self.filename) and os.path.getsize(self.filename) > 100000:
					self.newFile()
				if day != self.day:
					line = "%s === %s ===\n%s" % (clock, day, line)
					self.day = day
				with open(self.filename, "a", encoding="utf-8") as handle:
					handle.write(line + "\n")
			except OSError:
				pass


def readSettings(filename):
	try:
		with open(filename, encoding="utf-8") as handle:
			settings = json.load(handle)
		return settings if isinstance(settings, dict) else {}
	except (OSError, ValueError):
		return {}


def writeSettings(settings, filename):
	"""The files have the keys of the devices, so only root can read them"""
	temporary = filename + ".new"
	with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as handle:
		json.dump(settings, handle, indent=1)
	os.replace(temporary, filename)


class StatesBefore:
	"""
	What the lamps showed before the lights were switched on, on the disk until they have it back.

	If the receiver loses its power, the lamps keep the last color of the picture. Without this file that color would be
	taken for the state before the next time, and the lamps would never go off again.
	"""

	def __init__(self, filename):
		self.filename = filename
		self.lock = threading.Lock()
		self.states = readSettings(filename)

	def add(self, name, state, isOff):
		"""Returns the state to go back to. A lamp that is off was switched off by somebody, that counts"""
		with self.lock:
			if name in self.states and not isOff:
				return self.states[name]
			self.states[name] = state
			self.write()
		return state

	def remove(self, names):
		"""These lamps are as before"""
		with self.lock:
			for name in names:
				self.states.pop(name, None)
			self.write()

	def write(self):
		try:
			if self.states:
				writeSettings(self.states, self.filename)
			elif os.path.isfile(self.filename):
				os.remove(self.filename)
		except OSError:
			pass


def findServices(service, timeout=3):
	"""Asks the network (mDNS) and returns the addresses of all devices with a service, for example _wled"""
	label = service.encode()
	name = b"".join(bytes((len(x),)) + x for x in (label, b"_tcp", b"local")) + b"\0"
	# type PTR, class IN, the highest bit asks for an answer directly to this socket
	query = struct.pack(">6H", 0, 0, 1, 0, 0, 0) + name + struct.pack(">2H", 12, 0x8001)
	wanted = bytes((len(label),)) + label + b"\x04_tcp"
	found = []
	with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
		sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
		sock.settimeout(0.3)
		end = time.monotonic() + timeout
		nextQuery = 0
		while time.monotonic() < end:
			if time.monotonic() >= nextQuery:
				nextQuery = time.monotonic() + 1
				sock.sendto(query, MDNS)
			try:
				data, address = sock.recvfrom(9000)
			except OSError:
				continue
			if wanted in data and len(data) > len(query) and address[0] not in found:
				found.append(address[0])
	return found


class Input(threading.Thread):
	"""Reads the lines of the daemon. Always has the newest picture, so a slow lamp does not block the daemon"""

	def __init__(self, stream):
		threading.Thread.__init__(self, daemon=True)
		self.stream = stream
		self.condition = threading.Condition()
		self.values = None
		self.number = 0
		self.closed = False

	def run(self):
		for line in self.stream:
			try:
				values = [min(1.0, max(0.0, float(x))) for x in line.split()]
			except ValueError:
				continue
			with self.condition:
				self.values = [values[i:i + 3] for i in range(0, len(values) - 2, 3)]
				self.number += 1
				self.condition.notify_all()
		with self.condition:
			self.closed = True
			self.condition.notify_all()

	def get(self, number, timeout=1):
		"""Waits for a picture that is newer than number"""
		with self.condition:
			self.condition.wait_for(lambda: self.closed or self.number > number, timeout)
			return self.number, self.values

	def sleep(self, seconds):
		with self.condition:
			self.condition.wait_for(lambda: self.closed, seconds)


def waitForOther(name, source):
	"""After a restart the script before still switches its lamps off. Returns the open lock file"""
	if fcntl is None:
		return None
	os.makedirs(TMP_PATH, exist_ok=True)
	handle = open(os.path.join(TMP_PATH, name), "w")
	end = time.monotonic() + 20
	while not source.closed and time.monotonic() < end:
		try:
			fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
			break
		except OSError:
			source.sleep(0.2)
	return handle
