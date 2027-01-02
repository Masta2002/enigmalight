# -*- coding: utf-8 -*-
"""
Watches what Enigma2 plays: HDR videos need other colors, radio has no picture

EnigmaLight Plugin by Speedy1985, 2014

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import os
from threading import Thread

from enigma import iPlayableService, iServiceInformation

from Components.config import config

from .__common__ import EnigmaLight_log as log, logException
from .EL_Hdr import HDR10, HLG, readFile, readService, SDR
from .EL_ThreadHelper import callLater, callOnMainThread

HEVC = 7
RADIO = (2, 10)  # types of a service
START_TIME = 2.5  # seconds until a new channel shows a picture
RETRY_TIME = 4
RETRIES = 3

# not every image has it
GAMMA_CHANGED = getattr(iPlayableService, "evVideoGammaChanged", None)
GAMMA = getattr(iServiceInformation, "sGamma", None)


class ServiceWatch:

	def __init__(self, controller):
		self.controller = controller
		self.nav = None
		self.number = 0  # of the last check, the ones before are not valid any more

	def setSession(self, session):
		if self.nav is None and session is not None:
			self.nav = session.nav
			self.nav.event.append(self.serviceEvent)

	def serviceEvent(self, event):
		if event == iPlayableService.evStart:
			callLater(0, self.serviceStarted)
		elif event == iPlayableService.evVideoSizeChanged or event == GAMMA_CHANGED:
			self.logVideo()
			self.check(0.5)

	def logVideo(self):
		service = self.nav.getCurrentService()
		info = service and service.info()
		if info:
			log("", self, "video: %sx%s, codec %s" % (info.getInfo(iServiceInformation.sVideoWidth), info.getInfo(iServiceInformation.sVideoHeight), info.getInfo(iServiceInformation.sVideoType)))

	def logService(self):
		"""The address of a stream may have a password, so it is not in the log"""
		reference = self.nav and self.nav.getCurrentlyPlayingServiceReference()
		if reference:
			path = reference.getPath()
			name = "stream" if "://" in path else "file (%s)" % os.path.splitext(path)[1] if path else ":".join(reference.toString().split(":")[:10])
			log("", self, "%s %s" % ("radio" if self.isRadio() else "TV", name))

	def serviceStarted(self):
		self.logService()
		self.controller.setHdr(SDR)
		self.controller.setRadio(self.isRadio())
		self.check(START_TIME)

	def isRadio(self):
		reference = self.nav and self.nav.getCurrentlyPlayingServiceReference()
		return bool(reference) and reference.getUnsignedData(0) in RADIO and not reference.getPath()

	#===============================================================================
	# HDR
	#===============================================================================
	def check(self, delay=0.0):
		"""Looks for the format of the video, only while the lights follow it"""
		self.number += 1
		callLater(delay, self.checkVideo, self.number, RETRIES)

	def checkVideo(self, number, retries):
		if number != self.number or self.nav is None or not self.controller.isDynamic():
			return
		try:
			result = self.askService(number, retries) if config.plugins.enigmalight.hdr.value else SDR
		except Exception:
			logException()
			result = SDR
		if result is not None:
			self.controller.setHdr(result)

	def askService(self, number, retries):
		"""Returns None if the answer comes later"""
		service = self.nav.getCurrentService()
		info = service and service.info()
		reference = self.nav.getCurrentlyPlayingServiceReference()
		if not info or not reference:
			return SDR
		codec = info.getInfo(iServiceInformation.sVideoType)
		if codec != HEVC:
			if codec < 0 and retries:  # not known yet
				callLater(RETRY_TIME, self.checkVideo, number, retries - 1)
				return None
			return SDR
		gamma = info.getInfo(GAMMA) if GAMMA is not None else -1
		if gamma in (1, HDR10, HLG):
			return HLG if gamma == HLG else HDR10

		path = reference.getPath()
		if not path:
			function, name = readService, ":".join(reference.toString().split(":")[:10]) + ":"
		elif os.path.isfile(path):
			function, name = readFile, path
		else:
			return self.getUnknown()  # a stream, reading it a second time could disturb it
		Thread(target=self.readThread, args=(function, name, number, retries), daemon=True).start()
		return None

	@staticmethod
	def getUnknown():
		return int(config.plugins.enigmalight.hdr_unknown.value)

	def readThread(self, function, name, number, retries):
		result = None
		try:
			result = function(name, stopped=lambda: number != self.number)
		except OSError as err:
			log("", self, "%s: %s" % (name, err))
		except Exception:
			logException()
		callOnMainThread(self.readFinished, number, retries, result)

	def readFinished(self, number, retries, result):
		if number != self.number:
			return
		if result is None and retries:  # an encrypted channel needs some time
			callLater(RETRY_TIME, self.checkVideo, number, retries - 1)
			return
		self.controller.setHdr(self.getUnknown() if result is None else result)
