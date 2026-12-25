# -*- coding: utf-8 -*-
from threading import current_thread, main_thread

from twisted.internet import reactor


def callOnMainThread(func, *args, **kwargs):
	"""Calls a function in the main loop of Enigma2. There is no return value."""
	if current_thread() is main_thread():
		reactor.callLater(0, func, *args, **kwargs)
	else:
		reactor.callFromThread(func, *args, **kwargs)


def callLater(seconds, func, *args, **kwargs):
	"""Calls a function after some time without blocking the receiver. Only for the main thread."""
	reactor.callLater(seconds, func, *args, **kwargs)
