# -*- coding: utf-8 -*-
"""
Sends the colors of the picture to Philips Hue lamps.

The enigmalight daemon starts this script and writes one line per picture: three values from 0 to 1 for every lamp.
The config editor of the plugin connects the bridge and writes the command into enigmalight.conf:

hue.py [--restore] LAMP LAMP ...
	normal: the lamps get their colors one after the other, the bridge accepts about 10 commands per second
hue.py [--restore] --area AREA CHANNEL CHANNEL ...
	entertainment: an encrypted stream (DTLS) for an area of the Hue app, fast enough for every picture

--restore gives the lamps their old color back at the end, otherwise they are switched off.

Without the editor:
hue.py --connect [ADDRESS]    connects a bridge, its button has to be pressed
hue.py --list                 shows all lamps and areas

Everything is done with the modules of Python and the OpenSSL library that Python itself uses.

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import argparse
import ctypes
import hashlib
import http.client
import json
import os
import re
import select
import socket
import ssl
import struct
import sys
import threading
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from elight_common import findServices, Input, Log, readSettings, StatesBefore, waitForOther, writeSettings  # noqa: E402

SETTINGS = "/etc/enigma2/enigmalight_hue.json"
BEFORE = "/etc/enigma2/enigmalight_hue_before.json"
log = Log("enigmalight_hue.log")

COMMANDS_PER_SECOND = 10
MINIMAL_SOFTWARE = 1948086000  # older bridges do not have the version 2 of the API

TEST_COLORS = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
TEST_TIME = 1.2  # seconds for each color
STREAM_PORT = 2100
STREAM_CHECK = 10  # seconds between two checks of the stream
STREAM_CHANNELS = 20  # more do not fit into one message
STREAM_CIPHER = b"PSK-AES128-GCM-SHA256"


class HueError(Exception):
	pass


def checkId(name):
	"""The ids become a part of the command in enigmalight.conf, so nothing else is accepted from a bridge"""
	if not re.fullmatch(r"[\w-]{1,64}", str(name)):
		raise HueError("The bridge sent a wrong id")
	return name


class ButtonNotPressed(HueError):
	pass


# ===============================================================================
# Settings
# ===============================================================================
def loadSettings(filename=SETTINGS):
	return readSettings(filename)


def saveSettings(settings, filename=SETTINGS):
	writeSettings(settings, filename)


# ===============================================================================
# Bridge
# ===============================================================================
class Bridge:
	"""
	The local API of a bridge.

	The certificate of a bridge is not signed by a public authority. The one seen while connecting the first time is
	remembered, after that only the same bridge gets the key.
	"""

	def __init__(self, address, key="", fingerprint="", port=443, timeout=5):
		self.address = address
		self.key = key
		self.fingerprint = fingerprint
		self.port = port
		self.timeout = timeout
		self.connection = None

	def close(self):
		if self.connection is not None:
			self.connection.close()
			self.connection = None

	def connect(self):
		context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # NOSONAR the fingerprint is checked below
		context.check_hostname = False
		context.verify_mode = ssl.CERT_NONE  # NOSONAR
		connection = http.client.HTTPSConnection(self.address, self.port, timeout=self.timeout, context=context)
		connection.connect()
		fingerprint = hashlib.sha256(connection.sock.getpeercert(True)).hexdigest()
		if self.fingerprint and self.fingerprint != fingerprint:
			connection.close()
			raise HueError("This is not the bridge that was connected, connect it again")
		self.fingerprint = fingerprint
		self.connection = connection

	def request(self, method, path, data=None):
		"""Returns status, headers and the decoded answer"""
		body = None if data is None else json.dumps(data)
		headers = {"Content-Type": "application/json"}
		if self.key:
			headers["hue-application-key"] = self.key
		for attempt in (1, 2):
			fresh = self.connection is None
			try:
				if fresh:
					self.connect()
				self.connection.request(method, path, body, headers)
				response = self.connection.getresponse()
				content = response.read()
				if response.will_close:
					self.close()
				break
			except (OSError, http.client.HTTPException) as err:
				self.close()
				# the bridge closes idle connections, then a second try is needed
				if fresh or attempt == 2:
					raise HueError("%s: %s" % (self.address, err or type(err).__name__)) from err
		try:
			answer = json.loads(content.decode("utf-8", "replace")) if content else None
		except ValueError:
			answer = None
		return response.status, response.headers, answer

	def getInfo(self):
		"""Works without a key. Raises HueError if there is no bridge"""
		status, headers, answer = self.request("GET", "/api/0/config")
		if status != 200 or not isinstance(answer, dict) or "bridgeid" not in answer:
			raise HueError("%s is not a Hue bridge" % self.address)
		software = str(answer.get("swversion", ""))
		if software.isdigit() and int(software) < MINIMAL_SOFTWARE:
			raise HueError("The software of the bridge is too old, update it with the Hue app")
		return answer

	def register(self):
		"""Only possible after the button of the bridge was pressed. Returns the key and the key for the stream"""
		answer = self.request("POST", "/api", {"devicetype": "enigmalight#receiver", "generateclientkey": True})[2]
		answer = answer[0] if isinstance(answer, list) and answer else {}
		if "success" in answer:
			self.key = answer["success"]["username"]
			return self.key, answer["success"].get("clientkey", "")
		error = answer.get("error", {})
		if error.get("type") == 101:
			raise ButtonNotPressed(error.get("description", "link button not pressed"))
		raise HueError(error.get("description") or "The bridge refused the connection")

	def resource(self, method, path, data=None):
		status, headers, answer = self.request(method, "/clip/v2/resource/" + path, data)
		answer = answer if isinstance(answer, dict) else {}
		if status not in (200, 207):
			errors = ", ".join(x.get("description", "") for x in answer.get("errors", []) if isinstance(x, dict))
			error = HueError("%s: %s %s" % (path.split("/")[0], status, errors))
			error.status = status
			raise error
		return answer.get("data", [])

	def getLamps(self):
		"""All lamps that can show colors: id, name"""
		lamps = [{"id": checkId(x["id"]), "name": x.get("metadata", {}).get("name", x["id"])} for x in self.resource("GET", "light") if x.get("color")]
		return sorted(lamps, key=lambda x: x["name"].lower())

	def getAreas(self):
		"""The entertainment areas of the Hue app: id, name, lamps, channels with the position in the room"""
		areas = []
		devices = {x["id"]: x.get("owner", {}).get("rid") for x in self.resource("GET", "entertainment")}
		lamps = {x.get("owner", {}).get("rid"): x["id"] for x in self.resource("GET", "light")}
		for area in self.resource("GET", "entertainment_configuration"):
			channels = [{
				"id": int(x["channel_id"]),
				"x": x.get("position", {}).get("x", 0),
				"y": x.get("position", {}).get("y", 0),
				"z": x.get("position", {}).get("z", 0)
			} for x in area.get("channels", [])]
			services = [y.get("service", {}).get("rid") for x in area.get("channels", []) for y in x.get("members", [])]
			used = [lamps[devices[x]] for x in services if devices.get(x) in lamps]
			areas.append({
				"id": checkId(area["id"]),
				"name": area.get("metadata", {}).get("name") or area.get("name", area["id"]),
				"lamps": list(dict.fromkeys(used)),
				"channels": channels[:STREAM_CHANNELS]
			})
		return sorted(areas, key=lambda x: x["name"].lower())

	def getApplicationId(self):
		return self.request("GET", "/auth/v1")[1].get("hue-application-id", "")


def findBridges(timeout=3):
	"""Asks the network and returns the addresses of all bridges"""
	try:
		return findServices("_hue", timeout)
	except OSError as err:
		raise HueError(str(err)) from err


def connect(address="", settings=None, progress=None, stopped=lambda: False, timeout=60):
	"""
	Connects a bridge and returns the new settings with all lamps and areas.

	The bridge that is already connected is only read again. For another one its button has to be pressed, progress is
	called with the remaining seconds. Returns None if stopped returns True. An empty address searches the bridges.
	"""
	settings = dict(settings or {})
	if settings.get("key") and address in ("", settings.get("address")):
		bridge = Bridge(settings["address"], settings["key"], settings.get("fingerprint", ""))
		try:
			settings.update(name=bridge.getInfo().get("name", ""), lamps=bridge.getLamps(), areas=bridge.getAreas())
			return settings
		except HueError as err:
			log(err)
		finally:
			bridge.close()

	bridges = []
	error = HueError("No Hue bridge was found")
	for found in [address] if address else findBridges():
		bridge = Bridge(found)
		try:
			bridges.append((bridge, bridge.getInfo().get("name", "")))
		except HueError as err:
			error = err
	if not bridges:
		raise error
	try:
		end = time.monotonic() + timeout
		while time.monotonic() < end:
			if stopped():
				return None
			if progress:
				progress(int(end - time.monotonic()))
			for bridge, name in bridges:
				try:
					key, clientkey = bridge.register()
				except ButtonNotPressed:
					continue
				settings.update(
					address=bridge.address, key=key, clientkey=clientkey, fingerprint=bridge.fingerprint, name=name,
					lamps=bridge.getLamps(), areas=bridge.getAreas()
				)
				return settings
			time.sleep(1)
		raise ButtonNotPressed("The button of the bridge was not pressed")
	finally:
		for bridge, name in bridges:
			bridge.close()


# ===============================================================================
# Colors
# ===============================================================================
def rgbToXy(r, g, b):
	"""sRGB from 0 to 1 -> CIE xy, the bridge moves colors the lamp can't show to the nearest one"""
	r, g, b = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in (r, g, b)]
	x = r * 0.4124 + g * 0.3576 + b * 0.1805
	y = r * 0.2126 + g * 0.7152 + b * 0.0722
	z = r * 0.0193 + g * 0.1192 + b * 0.9505
	total = x + y + z
	if total <= 0:
		return 0.3127, 0.3290
	return round(x / total, 4), round(y / total, 4)


def lampState(r, g, b, duration):
	brightness = max(r, g, b)
	if brightness < 0.01:
		return {"on": {"on": False}, "dynamics": {"duration": duration}}
	x, y = rgbToXy(r, g, b)
	return {
		"on": {"on": True},
		"dimming": {"brightness": round(max(1.0, brightness * 100), 1)},
		"color": {"xy": {"x": x, "y": y}},
		"dynamics": {"duration": duration}
	}


# ===============================================================================
# Stream
# ===============================================================================
def findLibssl():
	"""The library the ssl module has loaded"""
	names = []
	try:
		with open("/proc/self/maps") as handle:
			names = [x.split()[-1] for x in handle if "/libssl" in x]
	except OSError:
		pass
	for name in names + ["libssl.so.4", "libssl.so.3", "libssl.so.1.1", os.environ.get("ELIGHT_LIBSSL", "")]:
		if name:
			try:
				return ctypes.CDLL(name)
			except OSError:
				continue
	raise HueError("The OpenSSL library was not found")


PSK_CALLBACK = ctypes.CFUNCTYPE(ctypes.c_uint, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint)


class DtlsStream:
	"""A DTLS 1.2 connection with a pre-shared key. The ssl module of Python only has TLS"""

	def __init__(self, address, identity, key, port=STREAM_PORT, timeout=5):
		self.sock = self.context = self.connection = None
		self.buffer = ctypes.create_string_buffer(2048)
		self.identity = identity.encode()
		self.key = bytes.fromhex(key)
		self.lib = lib = findLibssl()
		pointer, integer, long = ctypes.c_void_p, ctypes.c_int, ctypes.c_long
		for name, result, arguments in (
			("DTLS_client_method", pointer, []),
			("SSL_CTX_new", pointer, [pointer]),
			("SSL_CTX_free", None, [pointer]),
			("SSL_CTX_ctrl", long, [pointer, integer, long, pointer]),
			("SSL_CTX_set_cipher_list", integer, [pointer, ctypes.c_char_p]),
			("SSL_CTX_set_psk_client_callback", None, [pointer, PSK_CALLBACK]),
			("SSL_new", pointer, [pointer]),
			("SSL_free", None, [pointer]),
			("SSL_ctrl", long, [pointer, integer, long, pointer]),
			("SSL_set_bio", None, [pointer, pointer, pointer]),
			("SSL_connect", integer, [pointer]),
			("SSL_get_error", integer, [pointer, integer]),
			("SSL_write", integer, [pointer, ctypes.c_char_p, integer]),
			("SSL_read", integer, [pointer, ctypes.c_char_p, integer]),
			("SSL_shutdown", integer, [pointer]),
			# these are in libcrypto, which libssl has loaded
			("ERR_clear_error", None, []),
			("BIO_new_dgram", pointer, [integer, integer]),
			("BIO_ctrl", long, [pointer, integer, long, pointer]),
			("BIO_ADDR_new", pointer, []),
			("BIO_ADDR_free", None, [pointer]),
			("BIO_ADDR_rawmake", integer, [pointer, integer, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_ushort]),
		):
			try:
				function = getattr(lib, name)
			except AttributeError:
				function = getattr(self.findLibcrypto(), name)
			function.restype = result
			function.argtypes = arguments
			setattr(self, name, function)
		self.callback = PSK_CALLBACK(self.getKey)
		try:
			self.open(address, port, timeout)
		except Exception:
			self.close()
			raise

	@staticmethod
	def findLibcrypto():
		names = []
		try:
			with open("/proc/self/maps") as handle:
				names = [x.split()[-1] for x in handle if "/libcrypto" in x]
		except OSError:
			pass
		for name in names + ["libcrypto.so.4", "libcrypto.so.3", "libcrypto.so.1.1", os.environ.get("ELIGHT_LIBCRYPTO", "")]:
			if name:
				try:
					return ctypes.CDLL(name)
				except OSError:
					continue
		raise HueError("The OpenSSL library was not found")

	def getKey(self, connection, hint, identity, identityLength, key, keyLength):
		if len(self.identity) + 1 > identityLength or len(self.key) > keyLength:
			return 0
		ctypes.memmove(identity, self.identity + b"\0", len(self.identity) + 1)
		ctypes.memmove(key, self.key, len(self.key))
		return len(self.key)

	def open(self, address, port, timeout):
		self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
		self.sock.connect((address, port))
		self.sock.setblocking(False)
		self.context = self.SSL_CTX_new(self.DTLS_client_method())
		if not self.context:
			raise HueError("OpenSSL has no DTLS")
		self.SSL_CTX_ctrl(self.context, 123, 0xFEFD, None)  # SSL_CTRL_SET_MIN_PROTO_VERSION, DTLS 1.2
		# OpenSSL 4 also offers DTLS 1.3, its first message is too long for one packet and the bridge does not answer to that
		self.SSL_CTX_ctrl(self.context, 124, 0xFEFD, None)  # SSL_CTRL_SET_MAX_PROTO_VERSION
		if not self.SSL_CTX_set_cipher_list(self.context, STREAM_CIPHER):
			raise HueError("OpenSSL has no %s" % STREAM_CIPHER.decode())
		self.SSL_CTX_set_psk_client_callback(self.context, self.callback)
		self.connection = self.SSL_new(self.context)

		bio = self.BIO_new_dgram(self.sock.fileno(), 0)
		peer = self.BIO_ADDR_new()
		self.BIO_ADDR_rawmake(peer, int(socket.AF_INET), socket.inet_aton(self.sock.getpeername()[0]), 4, socket.htons(port))
		self.BIO_ctrl(bio, 32, 0, peer)  # BIO_CTRL_DGRAM_SET_CONNECTED
		self.BIO_ADDR_free(peer)
		self.SSL_set_bio(self.connection, bio, bio)

		end = time.monotonic() + timeout
		while True:
			self.ERR_clear_error()
			result = self.SSL_connect(self.connection)
			if result == 1:
				return
			error = self.SSL_get_error(self.connection, result)
			if error not in (2, 3):  # SSL_ERROR_WANT_READ, SSL_ERROR_WANT_WRITE
				raise HueError("The bridge refused the stream (error %d)" % error)
			if time.monotonic() > end:
				raise HueError("The bridge does not answer to the stream")
			if not select.select([self.sock], [], [], 0.5)[0]:
				self.SSL_ctrl(self.connection, 74, 0, None)  # DTLS_CTRL_HANDLE_TIMEOUT, sends lost packets again

	def check(self, result):
		"""A picture that can't be sent at the moment is just left out"""
		if result <= 0 and self.SSL_get_error(self.connection, result) not in (2, 3):
			raise HueError("The bridge closed the stream")

	def send(self, data):
		# the bridge only sends something when it ends the stream
		self.ERR_clear_error()
		self.check(self.SSL_read(self.connection, self.buffer, len(self.buffer)))
		self.ERR_clear_error()
		self.check(self.SSL_write(self.connection, data, len(data)))

	def close(self):
		if self.connection:
			self.SSL_shutdown(self.connection)
			self.SSL_free(self.connection)
			self.connection = None
		if self.context:
			self.SSL_CTX_free(self.context)
			self.context = None
		if self.sock is not None:
			self.sock.close()
			self.sock = None


def streamMessage(area, sequence, colors):
	"""colors: list of channel id, r, g, b from 0 to 1"""
	message = b"HueStream" + bytes((2, 0, sequence & 0xFF, 0, 0, 0, 0)) + area.encode()
	for channel, *rgb in colors[:STREAM_CHANNELS]:
		message += struct.pack(">B3H", channel, *[int(round(min(1.0, max(0.0, x)) * 65535)) for x in rgb])
	return message


# ===============================================================================
# Script
# ===============================================================================
class NormalOutput:

	def __init__(self, bridge, lamps):
		self.bridge = bridge
		self.lamps = lamps
		self.sent = {}

	def start(self):
		pass

	def run(self, source):
		number = index = 0
		pause = 1.0 / COMMANDS_PER_SECOND
		while not source.closed:
			number, values = source.get(number)
			if not values:
				continue
			started = time.monotonic()
			# the next lamp that has to change
			for step in range(len(self.lamps)):
				current = (index + step) % len(self.lamps)
				if current >= len(values):
					continue
				color = values[current]
				old = self.sent.get(current)
				if old is None or max(abs(a - b) for a, b in zip(color, old)) > 0.015:
					if self.send(self.lamps[current], color, int(1000 * pause * len(self.lamps)), source):
						self.sent[current] = color
					index = current + 1
					break
			source.sleep(max(0, pause - (time.monotonic() - started)))

	def send(self, lamp, color, duration, source):
		"""Returns False if the lamp needs the color again"""
		try:
			self.bridge.resource("PUT", "light/" + lamp, lampState(*color, duration=max(100, duration)))
		except HueError as err:
			status = getattr(err, "status", None)
			if status == 429 or status == 503:
				source.sleep(0.5)  # too many commands
				return False
			elif status is None or status == 403:
				raise
			else:
				log(err)  # a lamp without power must not stop the others
		return True

	def stop(self):
		pass


class StreamWatch(threading.Thread):
	"""
	Asks the bridge if the area is still active.

	The stream only goes to the bridge. Without this nobody notices that the bridge had no power or was restarted.
	"""

	def __init__(self, bridge, area):
		threading.Thread.__init__(self, daemon=True)
		self.bridge = Bridge(bridge.address, bridge.key, bridge.fingerprint, bridge.port)  # a connection only for this thread
		self.path = "entertainment_configuration/" + area
		self.stopped = threading.Event()
		self.error = None

	def run(self):
		failed = 0
		while not self.stopped.wait(2 if failed else STREAM_CHECK):
			try:
				if any(x.get("status") == "inactive" for x in self.bridge.resource("GET", self.path)):
					self.error = "The bridge has ended the stream"
					break
				failed = 0
			except HueError as err:
				if getattr(err, "status", None) is not None:
					continue  # it answers, that is enough
				failed += 1
				if failed == 2:
					self.error = str(err)
					break
		self.bridge.close()


class StreamOutput:

	def __init__(self, bridge, area, channels, clientkey):
		self.bridge = bridge
		self.area = area
		self.channels = channels
		self.clientkey = clientkey
		self.stream = None
		self.watch = None

	def start(self):
		identity = self.bridge.getApplicationId() or self.bridge.key
		path = "entertainment_configuration/" + self.area
		if any(x.get("status") == "active" for x in self.bridge.resource("GET", path)):
			# still active after a crash or used by another app, a new stream would be refused
			self.bridge.resource("PUT", path, {"action": "stop"})
		self.bridge.resource("PUT", path, {"action": "start"})
		try:
			self.stream = DtlsStream(self.bridge.address, identity, self.clientkey)
		except HueError as err:
			if identity == self.bridge.key:
				raise
			log("%s, second try" % err)
			self.stream = DtlsStream(self.bridge.address, self.bridge.key, self.clientkey)
		self.watch = StreamWatch(self.bridge, self.area)
		self.watch.start()

	def run(self, source):
		number = sequence = 0
		while not source.closed:
			if self.watch.error:
				raise HueError(self.watch.error)
			number, values = source.get(number)
			if values:
				colors = [[channel] + color for channel, color in zip(self.channels, values)]
				self.stream.send(streamMessage(self.area, sequence, colors))
				sequence += 1

	def stop(self):
		if self.watch is not None:
			self.watch.stopped.set()
			self.watch = None
		if self.stream is not None:
			self.stream.close()
			self.stream = None
		try:
			self.bridge.resource("PUT", "entertainment_configuration/" + self.area, {"action": "stop"})
		except HueError as err:
			log(err)


def getStates(bridge, lamps):
	"""The state of the lamps, in the form that can be sent back"""
	states = {}
	for lamp in bridge.resource("GET", "light"):
		if lamp["id"] in lamps:
			state = {"on": {"on": lamp.get("on", {}).get("on", False)}}
			# also for a lamp that is off, it has them again when it is switched on
			if "brightness" in lamp.get("dimming", {}):
				state["dimming"] = {"brightness": lamp["dimming"]["brightness"]}
			gradient = lamp.get("gradient", {})
			points = [{"color": {"xy": x["color"]["xy"]}} for x in gradient.get("points", [])]
			mirek = lamp.get("color_temperature", {})
			if len(points) > 1:
				state["gradient"] = {"points": points}
				if gradient.get("mode"):
					state["gradient"]["mode"] = gradient["mode"]
			elif mirek.get("mirek_valid") and mirek.get("mirek"):
				state["color_temperature"] = {"mirek": mirek["mirek"]}
			elif "xy" in lamp.get("color", {}):
				state["color"] = {"xy": lamp["color"]["xy"]}
			states[lamp["id"]] = state
	return states


def finish(bridge, lamps, states, restore):
	"""Lamps off or back to the state before. Returns the lamps that are finished"""
	finished = []
	for lamp in lamps:
		state = states.get(lamp) if restore else None
		try:
			bridge.resource("PUT", "light/" + lamp, state or {"on": {"on": False}})
		except HueError as err:
			log(err)
			if getattr(err, "status", None) is None:
				break
			if state:
				try:
					bridge.resource("PUT", "light/" + lamp, {"on": state["on"]})
				except HueError as err2:
					log(err2)
		finished.append(lamp)
		time.sleep(1.0 / COMMANDS_PER_SECOND)
	return finished


def test(settings, lamp):
	"""One lamp shows red, green and blue, then it is as before"""
	bridge = Bridge(settings["address"], settings["key"], settings.get("fingerprint", ""))
	try:
		states = getStates(bridge, [lamp])
		if lamp not in states:
			raise HueError("The bridge does not know this lamp any more, connect it again")
		try:
			for color in TEST_COLORS:
				status, headers, answer = bridge.request("PUT", "/clip/v2/resource/light/" + lamp, lampState(*color, duration=100))
				errors = [x.get("description", "") for x in answer.get("errors", [])] if isinstance(answer, dict) else []
				if errors or status != 200:
					raise HueError(", ".join(errors) or "Error %s" % status)
				time.sleep(TEST_TIME)
		finally:
			finish(bridge, [lamp], states, True)
	finally:
		bridge.close()


def findAgain(bridge):
	"""The router may have given another address to the bridge"""
	try:
		for address in findBridges():
			if address != bridge.address:
				other = Bridge(address, bridge.key, bridge.fingerprint, bridge.port)
				try:
					other.getInfo()
					log("The bridge has the new address %s" % address)
					bridge.close()
					return other
				except HueError:
					other.close()
	except HueError as err:
		log(err)
	return bridge


def play(settings, targets, area="", restore=False):
	"""Sends the pictures from the daemon until it closes the pipe. targets are lamps or the channels of the area"""
	source = Input(sys.stdin)
	source.start()
	lock = waitForOther("hue.lock", source)
	bridge = Bridge(settings["address"], settings["key"], settings.get("fingerprint", ""))
	lamps = [] if area else targets
	states = None
	before = StatesBefore(BEFORE) if restore else None
	wait = 1
	while not source.closed:
		if area:
			output = StreamOutput(bridge, area, [int(x) for x in targets], settings.get("clientkey", ""))
		else:
			output = NormalOutput(bridge, targets)
		try:
			if states is None:
				if area:
					lamps = [lamp for x in bridge.getAreas() if x["id"] == area for lamp in x["lamps"]]
				states = getStates(bridge, lamps)
				if before is not None:
					states = {lamp: before.add(lamp, state, not state["on"]["on"]) for lamp, state in states.items()}
			try:
				output.start()
				log("Started: %s, %d lights" % ("entertainment" if area else "normal", len(targets)))
				wait = 1
				output.run(source)
			finally:
				output.stop()
		except (HueError, OSError, KeyError) as err:
			log("%s: %s" % (type(err).__name__, err))
			source.sleep(wait)
			wait = min(30, wait * 2)
			if wait > 4 and getattr(err, "status", None) is None and not source.closed:
				bridge = findAgain(bridge)
	if states is not None:
		finished = finish(bridge, lamps, states, restore)
		if before is not None:
			before.remove(finished)
	bridge.close()
	log("Stopped")
	if lock is not None:
		lock.close()


def main(arguments=None):
	parser = argparse.ArgumentParser(description="Sends the colors of the picture to Philips Hue lamps")
	parser.add_argument("--connect", nargs="?", const="", metavar="ADDRESS", help="connect a bridge")
	parser.add_argument("--list", action="store_true", help="show all lamps and areas")
	parser.add_argument("--area", default="", help="the entertainment area")
	parser.add_argument("--restore", action="store_true", help="give the lamps their old color back at the end")
	parser.add_argument("targets", nargs="*", help="lamps, or channels of the area")
	options = parser.parse_args(arguments)
	settings = loadSettings()
	try:
		if options.connect is not None:
			settings = connect(options.connect, settings, lambda seconds: print("Press the button of the bridge, %d s" % seconds))
			saveSettings(settings)
		if not settings.get("key") or not settings.get("address"):
			raise HueError("No bridge is connected, use the config editor")
		if options.connect is not None or options.list:
			for lamp in settings.get("lamps", []):
				print("lamp %s  %s" % (lamp["id"], lamp["name"]))
			for area in settings.get("areas", []):
				print("area %s  %s, channels %s" % (area["id"], area["name"], " ".join(str(x["id"]) for x in area["channels"])))
		elif options.targets:
			play(settings, options.targets, options.area, options.restore)
		else:
			parser.error("lamps or channels are missing")
	except (HueError, OSError) as err:
		log(err)
		sys.exit(str(err))


if __name__ == "__main__":
	main()
