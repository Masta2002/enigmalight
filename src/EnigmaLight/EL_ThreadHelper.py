# -*- coding: utf-8 -*-
from threading import current_thread, main_thread

from twisted.internet import reactor

from enigma import eTimer

timers = set()  # a timer without a reference is stopped


def callOnMainThread(func, *args, **kwargs):
	"""Calls a function in the main loop of Enigma2. There is no return value."""
	if current_thread() is main_thread():
		callLater(0, func, *args, **kwargs)
	else:
		try:
			reactor.callFromThread(func, *args, **kwargs)
		except AttributeError:
			pass  # Enigma2 is closing, the main loop is already gone


def callLater(seconds, func, *args, **kwargs):
	"""
	Calls a function after some time without blocking the receiver. Only for the main thread.

	reactor.callLater is some seconds late if nothing else happens in Enigma2.
	"""
	def timeout():
		timers.discard(timer)
		try:
			func(*args, **kwargs)
		except Exception:  # it would be a crash of Enigma2
			from .__common__ import logException
			logException()

	timer = eTimer()
	timer.callback.append(timeout)
	timers.add(timer)
	timer.start(int(seconds * 1000), True)
