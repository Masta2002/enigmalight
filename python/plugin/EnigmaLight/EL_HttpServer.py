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

The web remote: one page and a small JSON interface

GET  /            the page
GET  /api/status  the state of the lights and all options
POST /api/set     one of these as JSON:
                  {"lights": "on", "off", "dynamic" or "moodlamp"}
                  {"color": "RRGGBB"}  moodlamp with this color
                  {"moodlamp": "static", "fader", "rainbow" or "test"}
                  {"profile": "0" to "6"}
                  {"option": name, "value": value}

The addresses of the versions before still work, for scripts and home automation:
GET  /control/light?set=on (off, dynamic, moodlamp)
GET  /control/option?set=brightness&v=2.0, /control/option?get=brightness
GET  /control/statusinfo
"""
import json
from urllib.parse import urlsplit

from twisted.internet import reactor
from twisted.internet.error import CannotListenError
from twisted.web import resource, server, static

from . import PLUGIN_PATH
from .__common__ import EnigmaLight_log as log


class ApiResource(resource.Resource):
	isLeaf = True

	def __init__(self, controller):
		resource.Resource.__init__(self)
		self.controller = controller

	def answer(self, request, data, code=200):
		request.setResponseCode(code)
		request.setHeader(b"content-type", b"application/json; charset=utf-8")
		request.setHeader(b"cache-control", b"no-store")
		return json.dumps(data).encode("utf-8")


class StatusResource(ApiResource):

	def render_GET(self, request):
		return self.answer(request, self.controller.getRemoteState())


class SetResource(ApiResource):

	def render_POST(self, request):
		# Another web site can't send this content type without asking first, so it can't switch the lights
		if not (request.getHeader(b"content-type") or b"").startswith(b"application/json"):
			return self.answer(request, {"result": False, "message": "JSON expected"}, 415)
		try:
			data = json.loads(request.content.read(1024))
			result = self.controller.setRemote(data)
		except (KeyError, TypeError, ValueError):
			result = False
		return self.answer(request, {"result": result}, 200 if result else 400)


class ControlResource(ApiResource):
	"""The addresses of the versions before 1.42"""

	def __init__(self, controller, name):
		ApiResource.__init__(self, controller)
		self.name = name

	@staticmethod
	def isForeign(request):
		"""True if a page of another web site has opened the address"""
		referer = request.getHeader(b"referer")
		return bool(referer) and urlsplit(referer).netloc != request.getHeader(b"host")

	def render_GET(self, request):
		if self.isForeign(request):
			return self.answer(request, {"result": False, "message": "Forbidden"}, 403)
		arguments = {key.decode("utf-8", "replace"): values[0].decode("utf-8", "replace") for key, values in request.args.items()}
		result = getattr(self, self.name)(arguments)
		return self.answer(request, result, 200 if result.get("result", True) else 400)

	def render_POST(self, request):
		return self.render_GET(request)

	def light(self, arguments):
		result = self.controller.setRemoteLights(arguments.get("set"))
		# the lights need a moment, so this is what they will be
		return {"result": result, "lightsEnabled": arguments["set"] != "off" if result else self.controller.lightsEnabled}

	def option(self, arguments):
		if "get" in arguments:
			value = self.statusinfo().get("option_" + arguments["get"])
			return {"result": value is not None, "value": value}
		return {"result": self.controller.handleWebRemote(arguments.get("set"), arguments.get("v", ""))}

	def statusinfo(self, _arguments=None):
		state = self.controller.getRemoteState()
		result = {"option_" + name: value for name, value in state["options"].items()}
		result.update(lights_onoff="on" if state["lights"] else "off", current_mode=self.controller.current_mode)
		return result


class HttpServer:

	def __init__(self, controller):
		root = resource.Resource()
		page = static.File(PLUGIN_PATH + "/remote/index.html")
		root.putChild(b"", page)
		root.putChild(b"logo.png", static.File(PLUGIN_PATH + "/remote/logo.png"))
		api = resource.Resource()
		api.putChild(b"status", StatusResource(controller))
		api.putChild(b"set", SetResource(controller))
		root.putChild(b"api", api)
		control = resource.Resource()
		for name in ("light", "option", "statusinfo"):
			control.putChild(name.encode(), ControlResource(controller, name))
			api.putChild(name.encode(), ControlResource(controller, name))
		root.putChild(b"control", control)
		self.site = server.Site(root)
		self.listener = None

	@property
	def port(self):
		return self.listener.getHost().port if self.listener else None

	def start(self, port):
		"""Returns False if the port is used by another program"""
		try:
			self.listener = reactor.listenTCP(port, self.site)
		except CannotListenError as err:
			log("", self, str(err))
			return False
		log("", self, "web remote on port %d" % port)
		return True

	def stop(self):
		if self.listener:
			self.listener.stopListening()
			self.listener = None
