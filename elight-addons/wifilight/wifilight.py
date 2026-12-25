# -*- coding: utf-8 -*-
"""
Sends the color of the picture to one WifiLight / LimitlessLED / MiLight lamp.

The enigmalight daemon starts this script and writes one line per picture: three values from 0 to 1.
The address of the bridge: wifilight.py IP PORT, without it wifilight.conf is used: ip|port
"""
import colorsys
import os
import socket
import sys
import time

CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wifilight.conf")


def getMessages(r, g, b):
	"""Color (or white) and brightness for the lamp"""
	hue, lightness = colorsys.rgb_to_hls(r, g, b)[:2]
	level = max(2, int(round(min(lightness, 0.25) * 100 + 2)))
	if max(r, g, b) - min(r, g, b) <= 0.01:
		color = b"\xC2\x00\x55"
	else:
		color = bytes((0x40, (170 - int(hue * 255)) % 256, 0x55))  # the lamp starts with blue and goes backwards
	return color, bytes((0x4E, level, 0x55))


def main():
	try:
		if len(sys.argv) > 2:
			ip, port = sys.argv[1:3]
		else:
			with open(CONFIG) as handle:
				ip, port = handle.read().strip().split("|")[:2]
		address = (ip, int(port))
	except (OSError, ValueError) as err:
		sys.exit("No address of the bridge: %s" % err)

	sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

	def send(message):
		try:
			sock.sendto(message, address)
		except OSError as err:  # the lamp may come back
			sys.stderr.write("%s\n" % err)

	send(b"\x42\x00\x55")  # all lamps on
	time.sleep(0.1)
	for line in sys.stdin:
		try:
			r, g, b = [min(1.0, max(0.0, float(x))) for x in line.split()[:3]]
		except ValueError:
			continue
		for message in getMessages(r, g, b):
			send(message)
	time.sleep(0.1)
	send(b"\x41\x00\x55")  # all lamps off


if __name__ == "__main__":
	main()
