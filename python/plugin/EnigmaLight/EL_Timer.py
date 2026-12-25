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
		self.times = None
		self.inside = False

	@staticmethod
	def isInside(now, start, end):
		return start <= now < end if start <= end else now >= start or now < end

	def isNight(self):
		"""True between the start and the end of the night"""
		settings = config.plugins.enigmalight
		now = localtime()
		if not settings.night.value or now[0] < 2020:
			return False
		return self.isInside(tuple(now[3:5]), tuple(settings.night_start.value), tuple(settings.night_end.value))

	def check(self, standby):
		"""
		Returns "on" or "off" when the time between start and end begins or ends, otherwise None.
		The beginning is not missed when the receiver was off or in standby. Later changes by hand are respected.
		"""
		settings = config.plugins.enigmalight
		if standby and settings.timer_standby_onoff.value:
			return None
		now = localtime()
		if now[0] < 2020:  # the receiver has no time yet
			return None

		times = (settings.timer_onoff.value, tuple(settings.time_start.value), tuple(settings.time_end.value))
		inside = times[0] and self.isInside(tuple(now[3:5]), times[1], times[2])
		before = self.inside if times == self.times else False if self.times is None else inside
		self.times = times
		self.inside = inside
		if inside == before:
			return None
		log("", self, "switch the lights %s" % ("on" if inside else "off"))
		return "on" if inside else "off"
