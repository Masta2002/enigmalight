# -*- coding: utf-8 -*-
"""
Switches the lights on and off at the configured times

EnigmaLight Plugin by Speedy1985, 2014
"""
from time import localtime

from Components.config import config

from .__common__ import EnigmaLight_log as log


class ELightTimer:

	def __init__(self):
		self.lastCheck = None

	def check(self, standby):
		"""
		Called about twice a second. Returns "on", "off" or None.
		Every minute is looked at only once, so a busy receiver can not miss it and nothing is switched twice.
		"""
		now = list(localtime()[3:5])
		if now == self.lastCheck:
			return None
		self.lastCheck = now

		settings = config.plugins.enigmalight
		if not settings.timer_onoff.value or (standby and settings.timer_standby_onoff.value):
			return None
		if now == list(settings.time_start.value):
			log("", self, "switch the lights on")
			return "on"
		if now == list(settings.time_end.value):
			log("", self, "switch the lights off")
			return "off"
		return None
