# -*- coding: utf-8 -*-
"""
Sends the colors of the picture to LIFX, Yeelight, Govee and Nanoleaf lamps, without a cloud.

The enigmalight daemon starts this script and writes one line per picture: three values from 0 to 1 for every light.
The config editor of the plugin searches the lamps and writes the command into enigmalight.conf:

lamps.py [--restore] LAMP:LIGHTS LAMP:LIGHTS ...
	LIGHTS is the number of lights of a lamp, 1 or the number of panels of a Nanoleaf

--restore gives the lamps their old color back at the end, otherwise they are switched off.

Without the editor:
lamps.py --search [ADDRESS]   searches the lamps
lamps.py --list               shows all lamps that were found

Yeelight and Govee lamps only answer if "LAN Control" is switched on in their app.

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import argparse
import colorsys
import http.client
import json
import math
import re
import socket
import struct
import sys
import threading
import time

from elight_common import findServices, Input, Log, readSettings, StatesBefore, waitForOther, writeSettings

SETTINGS = "/etc/enigma2/enigmalight_lamps.json"
BEFORE = "/etc/enigma2/enigmalight_lamps_before.json"

SEARCH_TIME = 3
PAIR_TIME = 60
CHECK_TIME = 10  # seconds between two checks if a lamp is still there
REPEAT_TIME = 3  # a packet may be lost, so the same color is sent again
MULTICAST = "239.255.255.250"  # NOSONAR the address devices are searched with

log = Log("enigmalight_lamps.log")


TEST_COLORS = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
TEST_TIME = 1.2  # seconds for each color


class LampError(Exception):
	pass


def checkId(name):
	"""The ids become a part of the command in enigmalight.conf, so nothing else is accepted from a lamp"""
	name = re.sub(r"[^\w-]", "", str(name))[:64]
	if not name:
		raise LampError("A lamp sent a wrong id")
	return name


def openUdp(timeout=1.0, port=None):
	sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
	try:
		sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
		sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
		sock.settimeout(timeout)
		if port is not None:
			sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
			sock.bind(("", port))
	except OSError:
		sock.close()
		raise
	return sock


def ask(sock, message, target, seconds=SEARCH_TIME):
	"""Sends a question every second and returns all answers: data, address"""
	end = time.monotonic() + seconds
	nextQuestion = 0
	while time.monotonic() < end:
		if time.monotonic() >= nextQuestion:
			nextQuestion = time.monotonic() + 1
			sock.sendto(message, target)
		sock.settimeout(0.2)
		try:
			data, address = sock.recvfrom(9000)
		except OSError:
			continue
		yield data, address[0]


class Lamp:
	"""
	One lamp. settings: id, kind, name and address

	open and getState raise an error if the lamp does not answer. The state is only used by restore.
	"""
	KIND = ""
	RATE = 10  # pictures per second

	def __init__(self, settings):
		self.settings = settings

	@property
	def address(self):
		return self.settings["address"]

	@classmethod
	def find(cls, address):
		"""Returns the settings of the lamps in the network, or only of the one with this address"""
		return []

	def open(self):
		pass

	def getState(self):
		return None

	def isOff(self, state):
		return False

	def start(self):
		pass

	def send(self, colors):
		pass

	def check(self):
		"""Raises an error if the lamp is gone or has forgotten that it is used. Who switches it off in its app wants it to stay off"""

	def switchOff(self):
		pass

	def restore(self, state):
		pass

	def close(self):
		pass


# ===============================================================================
# LIFX
# ===============================================================================
class Lifx(Lamp):
	KIND = "lifx"
	RATE = 15
	PORT = 56700
	SOURCE = 0x454C4947

	def __init__(self, settings):
		Lamp.__init__(self, settings)
		self.sock = None
		self.sequence = 0

	@classmethod
	def packet(cls, kind, payload=b"", target=b"", sequence=0, answer=False):
		header = struct.pack("<HHI", 36 + len(payload), 0x1400 if target else 0x3400, cls.SOURCE)
		header += target.ljust(8, b"\0") + bytes(6) + bytes((1 if answer else 0, sequence & 0xFF))
		return header + bytes(8) + struct.pack("<HH", kind, 0) + payload

	@classmethod
	def find(cls, address):
		lamps = {}
		with openUdp() as sock:
			for data, sender in ask(sock, cls.packet(2, answer=True), (address or "255.255.255.255", cls.PORT)):
				if len(data) >= 41 and struct.unpack_from("<H", data, 32)[0] == 3 and data[36] == 1:
					lamps.setdefault(data[8:14].hex(), sender)
		result = []
		for serial, sender in lamps.items():
			settings = {"id": checkId("lifx-" + serial), "kind": cls.KIND, "name": "LIFX " + serial[-4:], "address": sender}
			lamp = cls(settings)
			try:
				lamp.open()
				settings["name"] = lamp.getState()[5] or settings["name"]
			except (LampError, OSError) as err:
				log("%s: %s" % (sender, err))
			finally:
				lamp.close()
			result.append(settings)
		return result

	def open(self):
		self.sock = openUdp(0.5)

	def sendPacket(self, kind, payload=b"", answer=False):
		self.sequence += 1
		target = bytes.fromhex(self.settings["id"].split("-")[1])
		self.sock.sendto(self.packet(kind, payload, target, self.sequence, answer), (self.address, self.PORT))

	def isOff(self, state):
		return not state[4]

	def getState(self):
		"""Returns hue, saturation, brightness, kelvin, power and the name"""
		for _attempt in range(4):
			self.sendPacket(101, answer=True)
			try:
				while True:
					data = self.sock.recvfrom(2000)[0]
					if len(data) >= 80 and struct.unpack_from("<H", data, 32)[0] == 107:
						hue, saturation, brightness, kelvin, _reserved, power = struct.unpack_from("<4HhH", data, 36)
						name = data[48:80].split(b"\0")[0].decode("utf-8", "replace")
						return hue, saturation, brightness, kelvin, power, name
			except socket.timeout:
				continue
		raise LampError("no answer")

	def setColor(self, hue, saturation, brightness, kelvin, duration):
		self.sendPacket(102, struct.pack("<B4HI", 0, hue, saturation, brightness, kelvin, duration))

	def setPower(self, power, duration=0):
		self.sendPacket(117, struct.pack("<HI", 65535 if power else 0, duration))

	def start(self):
		self.setPower(True)

	def send(self, colors):
		self.setColor(*[int(round(x * 65535)) for x in colorsys.rgb_to_hsv(*colors[0])], kelvin=6500, duration=1000 // self.RATE)

	def check(self):
		self.getState()

	def switchOff(self):
		for _attempt in range(3):  # there is no answer, so better more than once
			self.setPower(False, 300)
			time.sleep(0.05)

	def restore(self, state):
		for _attempt in range(3):
			self.setPower(state[4], 300)
			self.setColor(*state[:4], duration=300)
			time.sleep(0.05)

	def close(self):
		if self.sock is not None:
			self.sock.close()
			self.sock = None


# ===============================================================================
# Yeelight
# ===============================================================================
class Yeelight(Lamp):
	KIND = "yeelight"
	RATE = 10
	PORT = 55443
	SEARCH_PORT = 1982
	PROPERTIES = ("power", "bright", "color_mode", "ct", "rgb", "hue", "sat")

	def __init__(self, settings):
		Lamp.__init__(self, settings)
		self.control = None
		self.reader = None
		self.music = None
		self.number = 0

	@classmethod
	def find(cls, address):
		question = "M-SEARCH * HTTP/1.1\r\nHOST: %s:%d\r\nMAN: \"ssdp:discover\"\r\nST: wifi_bulb\r\n\r\n" % (MULTICAST, cls.SEARCH_PORT)
		lamps = {}
		with openUdp() as sock:
			for data, sender in ask(sock, question.encode(), (address or MULTICAST, cls.SEARCH_PORT)):
				lines = [x.partition(":") for x in data.decode("utf-8", "replace").split("\r\n")]
				values = {name.strip().lower(): value.strip() for name, _colon, value in lines}
				if "id" in values and "set_rgb" in values.get("support", "").split():
					lamps[values["id"]] = {
						"id": checkId("yeelight-" + values["id"]),
						"kind": cls.KIND,
						"name": values.get("name") or "Yeelight %s %s" % (values.get("model", ""), values["id"][-4:]),
						"address": sender
					}
		return list(lamps.values())

	def open(self):
		self.control = socket.create_connection((self.address, self.PORT), timeout=3)
		self.reader = self.control.makefile("rb")

	def command(self, method, *parameters):
		"""Only for a few commands, the lamp accepts 60 per minute this way"""
		self.number += 1
		self.control.sendall(json.dumps({"id": self.number, "method": method, "params": parameters}).encode() + b"\r\n")
		while True:
			line = self.reader.readline()
			if not line:
				raise LampError("the lamp closed the connection")
			try:
				answer = json.loads(line)
			except ValueError:
				continue
			if answer.get("id") != self.number:
				continue  # the lamp tells every change
			if "error" in answer:
				raise LampError("%s: %s" % (method, answer["error"].get("message", "")))
			return answer.get("result", [])

	def isOff(self, state):
		return state.get("power") == "off"

	def getState(self):
		return dict(zip(self.PROPERTIES, self.command("get_prop", *self.PROPERTIES)))

	def start(self):
		"""Now the lamp connects to this script, only that way it accepts many colors"""
		self.command("set_power", "on", "sudden", 0, 2)
		with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
			server.bind((self.control.getsockname()[0], 0))
			server.listen(1)
			server.settimeout(5)
			self.command("set_music", 1, *server.getsockname()[:2])
			end = time.monotonic() + 5
			while self.music is None:
				connection, address = server.accept()
				if address[0] == self.address:
					self.music = connection
				else:
					connection.close()
					if time.monotonic() > end:
						raise LampError("the lamp does not connect")
		self.music.settimeout(3)
		self.closeControl()

	def sendMusic(self, method, *parameters):
		self.number += 1
		self.music.sendall(json.dumps({"id": self.number, "method": method, "params": parameters}).encode() + b"\r\n")

	def send(self, colors):
		highest = max(colors[0])
		duration = 1000 // self.RATE
		if highest >= 0.01:  # a dark lamp only gets darker, it can't show black
			red, green, blue = [int(round(x / highest * 255)) for x in colors[0]]
			self.sendMusic("set_rgb", red << 16 | green << 8 | blue, "smooth", duration)
		self.sendMusic("set_bright", max(1, int(round(highest * 100))), "smooth", duration)

	def check(self):
		"""The connection has no answers, but it is closed if the lamp is switched off or restarted"""
		self.music.settimeout(0.01)
		try:
			if self.music.recv(1000) == b"":
				raise LampError("the lamp closed the connection")
		except socket.timeout:
			pass
		finally:
			self.music.settimeout(3)

	def endMusic(self):
		if self.music is not None:
			self.music.close()
			self.music = None
			time.sleep(0.2)
		if self.control is None:
			self.open()

	def switchOff(self):
		self.endMusic()
		self.command("set_power", "off", "smooth", 300)

	def restore(self, state):
		if state.get("power") != "on":
			self.switchOff()
			return
		self.endMusic()
		mode = state.get("color_mode")
		if mode == "2":
			self.command("set_ct_abx", int(state["ct"]), "smooth", 300)
		elif mode == "3":
			self.command("set_hsv", int(state["hue"]), int(state["sat"]), "smooth", 300)
		else:
			self.command("set_rgb", int(state["rgb"]), "smooth", 300)
		self.command("set_bright", int(state["bright"]), "smooth", 300)

	def closeControl(self):
		if self.control is not None:
			self.reader.close()
			self.control.close()
			self.reader = self.control = None

	def close(self):
		if self.music is not None:
			self.music.close()
			self.music = None
		self.closeControl()


# ===============================================================================
# Govee
# ===============================================================================
class Govee(Lamp):
	KIND = "govee"
	RATE = 10
	SEARCH_PORT = 4001
	ANSWER_PORT = 4002
	PORT = 4003
	# all lamps answer to the same port of this receiver
	answers = threading.Lock()

	def __init__(self, settings):
		Lamp.__init__(self, settings)
		self.sock = None

	@staticmethod
	def message(command, **data):
		return json.dumps({"msg": {"cmd": command, "data": data}}).encode()

	@staticmethod
	def readAnswer(data, command):
		try:
			answer = json.loads(data.decode("utf-8", "replace"))["msg"]
			return answer["data"] if answer["cmd"] == command and isinstance(answer["data"], dict) else None
		except (KeyError, TypeError, ValueError):
			return None

	@classmethod
	def find(cls, address):
		lamps = {}
		with cls.answers, openUdp(port=cls.ANSWER_PORT) as sock:
			for data, sender in ask(sock, cls.message("scan", account_topic="reserve"), (address or MULTICAST, cls.SEARCH_PORT)):
				answer = cls.readAnswer(data, "scan")
				if answer and answer.get("device"):
					name = checkId(answer["device"])
					lamps[name] = {"id": "govee-" + name, "kind": cls.KIND, "name": "Govee %s %s" % (answer.get("sku", ""), name[-4:]), "address": sender}
		return list(lamps.values())

	def open(self):
		self.sock = openUdp()

	def command(self, command, **data):
		self.sock.sendto(self.message(command, **data), (self.address, self.PORT))

	def isOff(self, state):
		return not state.get("onOff")

	def getState(self):
		with self.answers, openUdp(port=self.ANSWER_PORT) as sock:
			for data, sender in ask(sock, self.message("devStatus"), (self.address, self.PORT)):
				answer = self.readAnswer(data, "devStatus") if sender == self.address else None
				if answer is not None:
					return answer
		raise LampError("no answer")

	def start(self):
		self.command("turn", value=1)
		time.sleep(0.1)
		self.command("brightness", value=100)

	def setColor(self, red, green, blue, kelvin=0):
		self.command("colorwc", color={"r": red, "g": green, "b": blue}, colorTemInKelvin=kelvin)

	def send(self, colors):
		# without any color some lamps take the color temperature
		red, green, blue = [int(round(x * 255)) for x in colors[0]]
		self.setColor(red, green, blue if red or green or blue else 1)

	def check(self):
		self.getState()

	def switchOff(self):
		for _attempt in range(3):
			self.command("turn", value=0)
			time.sleep(0.1)

	def restore(self, state):
		if not state.get("onOff"):
			self.switchOff()
			return
		color = state.get("color", {})
		for _attempt in range(2):
			self.setColor(color.get("r", 255), color.get("g", 255), color.get("b", 255), state.get("colorTemInKelvin", 0))
			time.sleep(0.1)
			self.command("brightness", value=state.get("brightness", 100))
			time.sleep(0.1)

	def close(self):
		if self.sock is not None:
			self.sock.close()
			self.sock = None


# ===============================================================================
# Nanoleaf
# ===============================================================================
class NotPaired(LampError):
	pass


class Nanoleaf(Lamp):
	"""Has one light for every panel"""
	KIND = "nanoleaf"
	RATE = 10
	PORT = 16021
	STREAM_PORT = 60222
	NO_LEDS = (1, 12, 16, 19, 20)  # shapes that are only controllers or connectors

	def __init__(self, settings):
		Lamp.__init__(self, settings)
		self.sock = None
		self.version = 2
		self.streamPort = self.STREAM_PORT

	def request(self, method, path, data=None):
		"""Returns status and the decoded answer"""
		connection = http.client.HTTPConnection(self.address, self.PORT, timeout=4)  # NOSONAR it has no HTTPS
		try:
			connection.request(method, "/api/v1/" + path, None if data is None else json.dumps(data), {"Content-Type": "application/json"})
			response = connection.getresponse()
			content = response.read()
		except http.client.HTTPException as err:
			raise LampError(type(err).__name__) from err
		finally:
			connection.close()
		try:
			answer = json.loads(content.decode("utf-8", "replace")) if content else None
		except ValueError:
			answer = None
		return response.status, answer

	def resource(self, method, path, data=None):
		status, answer = self.request(method, "%s/%s" % (self.settings.get("token", "-"), path), data)
		if status in (401, 403):
			raise NotPaired("the connection was removed, search the lamps again")
		if status >= 300:
			raise LampError("status %d" % status)
		return answer

	def pair(self):
		"""Only possible after the power button was pressed for some seconds"""
		status, answer = self.request("POST", "new")
		if status != 200 or not isinstance(answer, dict) or not re.fullmatch(r"\w{1,128}", str(answer.get("auth_token", ""))):
			raise NotPaired("the button was not pressed")
		self.settings["token"] = answer["auth_token"]

	def readInfo(self):
		"""The name and the places of the panels"""
		info = self.resource("GET", "")
		if not isinstance(info, dict):
			raise LampError("no answer")
		layout = info.get("panelLayout", {})
		self.settings.update(
			id=checkId("nanoleaf-" + str(info.get("serialNo") or self.address.replace(".", "-"))),
			kind=self.KIND,
			name=str(info.get("name") or "Nanoleaf"),
			panels=self.getPanels(layout.get("layout", {}).get("positionData", []), layout.get("globalOrientation", {}).get("value", 0))
		)

	@classmethod
	def getPanels(cls, positions, orientation):
		"""Returns id, x from left to right and y from top to bottom, both 0 to 1"""
		angle = math.radians(orientation)
		panels = []
		for panel in positions:
			if panel.get("shapeType") not in cls.NO_LEDS:
				x, y = panel.get("x", 0), panel.get("y", 0)
				panels.append((int(panel["panelId"]), x * math.cos(angle) - y * math.sin(angle), x * math.sin(angle) + y * math.cos(angle)))
		if not panels:
			return []
		left, right = min(x[1] for x in panels), max(x[1] for x in panels)
		bottom, top = min(x[2] for x in panels), max(x[2] for x in panels)

		def scale(value, start, end):
			return round((value - start) / (end - start), 3) if end - start > 1 else 0.5

		return [{"id": name, "x": scale(x, left, right), "y": round(1 - scale(y, bottom, top), 3)} for name, x, y in panels]

	def isOff(self, state):
		return not state["state"].get("on", {}).get("value")

	def getState(self):
		return {"state": self.resource("GET", "state"), "effect": self.resource("GET", "effects/select")}

	def start(self):
		self.resource("PUT", "state", {"on": {"value": True}})
		self.resource("PUT", "state", {"brightness": {"value": 100}})
		answer = None
		for version in (2, 1):  # the first Light Panels with old software only know version 1
			try:
				answer = self.resource("PUT", "effects", {"write": {"command": "display", "animType": "extControl", "extControlVersion": "v%d" % version}})
				self.version = version
				break
			except NotPaired:
				raise
			except LampError:
				if version == 1:
					raise
		self.streamPort = answer.get("streamControlPort", self.STREAM_PORT) if isinstance(answer, dict) else self.STREAM_PORT
		self.sock = openUdp()

	def getMessage(self, colors):
		panels = [x["id"] for x in self.settings.get("panels", [])][:len(colors)]
		values = [[int(round(x * 255)) for x in color] for color in colors]
		if self.version == 1:
			return bytes((len(panels),)) + b"".join(struct.pack(">7B", panel & 0xFF, 1, *rgb, 0, 1) for panel, rgb in zip(panels, values))
		return struct.pack(">H", len(panels)) + b"".join(struct.pack(">H4BH", panel, *rgb, 0, 1) for panel, rgb in zip(panels, values))

	def send(self, colors):
		self.sock.sendto(self.getMessage(colors), (self.address, self.streamPort))

	def check(self):
		effect = self.resource("GET", "effects/select")
		if effect and not str(effect).startswith("*"):
			raise LampError("the lamp shows an effect again")

	def switchOff(self):
		self.resource("PUT", "state", {"on": {"value": False}})

	def restore(self, state):
		effect = state.get("effect")
		values = {name: value.get("value") for name, value in (state.get("state") or {}).items() if isinstance(value, dict)}
		if effect and not str(effect).startswith("*"):
			self.resource("PUT", "effects", {"select": effect})
		elif state.get("state", {}).get("colorMode") == "ct":
			self.resource("PUT", "state", {"ct": {"value": values.get("ct", 4000)}})
		elif "hue" in values and "sat" in values:
			self.resource("PUT", "state", {"hue": {"value": values["hue"]}, "sat": {"value": values["sat"]}})
		if "brightness" in values:
			self.resource("PUT", "state", {"brightness": {"value": values["brightness"]}})
		if not values.get("on"):
			self.switchOff()

	def close(self):
		if self.sock is not None:
			self.sock.close()
			self.sock = None


KINDS = {x.KIND: x for x in (Lifx, Yeelight, Govee, Nanoleaf)}


# ===============================================================================
# Search
# ===============================================================================
def findNanoleafs(address, known):
	"""Returns the lamps that can be used and the ones that have to be paired"""
	paired, unpaired = [], []
	try:
		addresses = [address] if address else findServices("_nanoleafapi", SEARCH_TIME)
	except OSError as err:
		log("nanoleaf: %s" % err)
		return paired, unpaired
	# the router may have changed the addresses, so every token is tried
	tokens = [x["token"] for x in known if x.get("token")]
	for found in addresses:
		lamp = Nanoleaf({"address": found})
		try:
			for token in tokens:
				lamp.settings["token"] = token
				try:
					lamp.readInfo()
					paired.append(lamp.settings)
					break
				except NotPaired:
					continue
			else:
				lamp.settings.pop("token", None)
				if address:
					socket.create_connection((address, Nanoleaf.PORT), timeout=2).close()  # NOSONAR the address of the own lamp, entered by the user
				unpaired.append(lamp)
		except (LampError, OSError) as err:
			if not address:
				log("nanoleaf %s: %s" % (found, err))
	return paired, unpaired


def search(address="", settings=None, progress=None, stopped=lambda: False, timeout=PAIR_TIME):
	"""
	Searches all lamps and returns the new settings.

	A new Nanoleaf has to be paired: progress is called with the remaining seconds until its button was pressed.
	Lamps that do not answer at the moment are kept. Returns None if stopped returns True.
	"""
	settings = dict(settings or {})
	known = settings.get("lamps", [])
	results = []

	def find(kind):
		try:
			results.extend(kind.find(address))
		except (LampError, OSError) as err:
			log("%s: %s" % (kind.KIND, err))

	threads = [threading.Thread(target=find, args=(x,), daemon=True) for x in (Lifx, Yeelight, Govee)]
	for thread in threads:
		thread.start()
	paired, unpaired = findNanoleafs(address, known)
	for thread in threads:
		thread.join()
	results += paired

	end = time.monotonic() + timeout
	while unpaired and time.monotonic() < end:
		if stopped():
			return None
		if progress:
			progress(int(end - time.monotonic()))
		for lamp in list(unpaired):
			try:
				lamp.pair()
				unpaired.remove(lamp)
				lamp.readInfo()
				results.append(lamp.settings)
			except (LampError, OSError):
				continue
		time.sleep(1)
	if stopped():
		return None

	lamps = {x["id"]: x for x in known}
	lamps.update((x["id"], x) for x in results)
	settings["lamps"] = sorted(lamps.values(), key=lambda x: (x["kind"], x["name"].lower()))
	settings["unpaired"] = len(unpaired)
	settings["found"] = len(results)
	return settings


# ===============================================================================
# Script
# ===============================================================================
class Player(threading.Thread):
	"""Sends the colors to one lamp, so a lamp without power does not stop the others"""

	def __init__(self, lamp, source, first, count, before):
		threading.Thread.__init__(self, daemon=True)
		self.lamp = lamp
		self.source = source
		self.first = first
		self.count = count
		self.before = before  # StatesBefore, or None if the lamp is switched off at the end
		self.state = None
		self.used = False

	def run(self):
		wait = 1
		name = self.lamp.settings["name"]
		while not self.source.closed:
			started = time.monotonic()
			try:
				self.lamp.open()
				state = self.lamp.getState()
				if self.state is None and state:
					self.state = self.before.add(self.lamp.settings["id"], state, self.lamp.isOff(state)) if self.before else state
				self.used = True
				self.lamp.start()
				log("%s: started, %d lights" % (name, self.count))
				self.play()
			except (LampError, OSError, KeyError, ValueError) as err:
				log("%s: %s" % (name, err or type(err).__name__))
				self.lamp.close()
				wait = 1 if time.monotonic() - started > 30 else min(30, wait * 2)
				self.source.sleep(wait)
				if wait > 4 and not self.source.closed:
					self.findAgain()
		if self.used:
			self.finish()
		self.lamp.close()

	def play(self):
		number = 0
		sent = None
		sentTime = 0
		checkTime = time.monotonic() + CHECK_TIME
		while not self.source.closed:
			number, values = self.source.get(number)
			now = time.monotonic()
			colors = (values or [])[self.first:self.first + self.count]
			if len(colors) == self.count:
				changed = sent is None or max(abs(a - b) for new, old in zip(colors, sent) for a, b in zip(new, old)) > 0.004
				if changed or now - sentTime > REPEAT_TIME:
					self.lamp.send(colors)
					sent = colors
					sentTime = now
			if now > checkTime:
				self.lamp.check()
				checkTime = time.monotonic() + CHECK_TIME
			self.source.sleep(max(0, 1.0 / self.lamp.RATE - (time.monotonic() - now)))

	def finish(self):
		try:
			if isinstance(self.lamp, (Lifx, Govee)) and self.lamp.sock is None:
				self.lamp.open()
			if self.before and self.state:
				self.lamp.restore(self.state)
				self.before.remove([self.lamp.settings["id"]])
			else:
				self.lamp.switchOff()
		except (LampError, OSError, KeyError, ValueError) as err:
			log("%s: %s" % (self.lamp.settings["name"], err or type(err).__name__))

	def findAgain(self):
		"""The router may have given another address to the lamp"""
		settings = self.lamp.settings
		try:
			if isinstance(self.lamp, Nanoleaf):
				found = findNanoleafs("", [settings])[0]
			else:
				found = self.lamp.find("")
			for lamp in found:
				if lamp["id"] == settings["id"] and lamp["address"] != settings["address"]:
					log("%s: new address %s" % (settings["name"], lamp["address"]))
					settings["address"] = lamp["address"]
		except (LampError, OSError) as err:
			log(err)


def play(settings, targets, restore=False):
	"""Sends the pictures from the daemon until it closes the pipe. targets: ID:LIGHTS"""
	source = Input(sys.stdin)
	source.start()
	lock = waitForOther("lamps.lock", source)
	lamps = {x["id"]: x for x in settings.get("lamps", [])}
	before = StatesBefore(BEFORE) if restore else None
	players = []
	first = 0
	for target in targets:
		name, _colon, count = target.partition(":")
		count = int(count or 1)
		if name in lamps and lamps[name].get("kind") in KINDS:
			players.append(Player(KINDS[lamps[name]["kind"]](dict(lamps[name])), source, first, count, before))
			players[-1].start()
		else:
			log("%s is not known, search the lamps again" % name)
		first += count
	while not source.closed:
		source.sleep(60)
	end = time.monotonic() + 15
	for player in players:
		player.join(max(0, end - time.monotonic()))
	log("Stopped")
	if lock is not None:
		lock.close()


def test(settings, name):
	"""One lamp shows red, green and blue, then it is as before"""
	found = [x for x in settings.get("lamps", []) if x["id"] == name and x.get("kind") in KINDS]
	if not found:
		raise LampError("%s is not known, search the lamps again" % name)
	lamp = KINDS[found[0]["kind"]](dict(found[0]))
	try:
		lamp.open()
		state = lamp.getState()
		try:
			lamp.start()
			for color in TEST_COLORS:
				lamp.send([color] * (len(found[0].get("panels", [])) or 1))
				time.sleep(TEST_TIME)
		finally:
			if state:
				lamp.restore(state)
			else:
				lamp.switchOff()
	finally:
		lamp.close()


def loadSettings(filename=SETTINGS):
	return readSettings(filename)


def saveSettings(settings, filename=SETTINGS):
	writeSettings(settings, filename)


def main(arguments=None):
	parser = argparse.ArgumentParser(description="Sends the colors of the picture to LIFX, Yeelight, Govee and Nanoleaf lamps")
	parser.add_argument("--search", nargs="?", const="", metavar="ADDRESS", help="search the lamps")
	parser.add_argument("--list", action="store_true", help="show all lamps")
	parser.add_argument("--restore", action="store_true", help="give the lamps their old color back at the end")
	parser.add_argument("targets", nargs="*", metavar="LAMP:LIGHTS", help="lamps and the number of their lights")
	options = parser.parse_args(arguments)
	settings = loadSettings()
	try:
		if options.search is not None:
			settings = search(options.search, settings, lambda seconds: print("Hold the power button of the Nanoleaf for 7 seconds, %d s" % seconds))
			saveSettings(settings)
		if options.search is not None or options.list:
			for lamp in settings.get("lamps", []):
				print("%s:%d  %s  %s" % (lamp["id"], len(lamp.get("panels", [])) or 1, lamp["address"], lamp["name"]))
		elif options.targets:
			play(settings, options.targets, options.restore)
		else:
			parser.error("lamps are missing")
	except (LampError, OSError) as err:
		log(err)
		sys.exit(str(err))


if __name__ == "__main__":
	main()
