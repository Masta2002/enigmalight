# -*- coding: utf-8 -*-
"""
Finds out if a HEVC video is HDR.

The receivers do not tell it reliably, but it is in the video itself: in the sequence parameter set (SPS) and for some
HLG channels in a message (SEI). This module needs nothing from Enigma2, so it can be tested on every computer.

EnigmaLight is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.
"""
import http.client
import os
import re
import time

# The numbers Enigma2 uses for the gamma of a video
SDR = 0
HDR10 = 2
HLG = 3

TRANSFER = {16: HDR10, 18: HLG}

BLOCK = 256 * 1024
MAX_STREAM = 16 * 1024 * 1024
MAX_FILE = 4 * 1024 * 1024
OVERLAP = 4096  # a SPS is much shorter

SPS = re.compile(rb"\x42\x01[\x01-\x0f]")
SEI = re.compile(rb"\x00\x00\x01\x4e\x01")
ALTERNATIVE_TRANSFER = 147  # the message channels use for HLG, older TVs only see the normal transfer in the SPS
# The same as the first message, for files without start codes
SEI_HLG = b"\x4e\x01\x93\x01\x12"


class BitReader:

	def __init__(self, data):
		self.value = int.from_bytes(data, "big")
		self.left = len(data) * 8

	def bits(self, count):
		self.left -= count
		if self.left < 0:
			raise ValueError("end of data")
		return (self.value >> self.left) & ((1 << count) - 1)

	def golomb(self):
		zeros = 0
		while not self.bits(1):
			zeros += 1
			if zeros > 31:
				raise ValueError("wrong number")
		return (1 << zeros) - 1 + self.bits(zeros)

	def skipGolomb(self, count):
		for _number in range(count):
			self.golomb()


def skipProfile(reader, layers):
	reader.bits(88)
	reader.bits(8)
	if layers:
		present = [(reader.bits(1), reader.bits(1)) for _layer in range(8)]
		for profile, level in present[:layers]:
			reader.bits(88 * profile + 8 * level)


def skipScalingLists(reader):
	for size in range(4):
		for _matrix in range(0, 6, 3 if size == 3 else 1):
			if reader.bits(1):
				reader.skipGolomb(min(64, 1 << (4 + (size << 1))) + (size > 1))
			else:
				reader.golomb()


def skipPictureSets(reader):
	"""The short term reference picture sets"""
	count = reader.golomb()
	if count > 64:
		raise ValueError("wrong number of picture sets")
	pictures = 0  # of the set before
	for number in range(count):
		if number and reader.bits(1):
			reader.bits(1)
			reader.golomb()
			used = 0
			for _picture in range(pictures + 1):
				if reader.bits(1) or reader.bits(1):
					used += 1
			pictures = used
		else:
			pictures = reader.golomb() + reader.golomb()
			if pictures > 32:
				raise ValueError("wrong number of pictures")
			for _picture in range(pictures):
				reader.golomb()
				reader.bits(1)


def parseSps(data):
	"""data begins with the header of the NAL unit. Returns the transfer characteristics, 2 = not specified"""
	reader = BitReader(data[2:].replace(b"\0\0\3", b"\0\0"))
	reader.bits(4)
	layers = reader.bits(3)
	reader.bits(1)
	skipProfile(reader, layers)
	if reader.golomb() > 15:
		raise ValueError("wrong id")
	chroma = reader.golomb()
	if chroma > 3:
		raise ValueError("wrong chroma format")
	if chroma == 3:
		reader.bits(1)
	width, height = reader.golomb(), reader.golomb()
	if not 64 <= width <= 8192 or not 64 <= height <= 8192:
		raise ValueError("wrong size")
	if reader.bits(1):
		reader.skipGolomb(4)
	if reader.golomb() > 8 or reader.golomb() > 8:
		raise ValueError("wrong bit depth")
	pocBits = reader.golomb() + 4
	if pocBits > 16:
		raise ValueError("wrong picture order count")
	reader.skipGolomb(3 * (layers + 1 if reader.bits(1) else 1))
	reader.skipGolomb(6)
	if reader.bits(1) and reader.bits(1):
		skipScalingLists(reader)
	reader.bits(2)
	if reader.bits(1):  # PCM
		reader.bits(8)
		reader.skipGolomb(2)
		reader.bits(1)
	skipPictureSets(reader)
	if reader.bits(1):  # long term reference pictures
		for _picture in range(reader.golomb()):
			reader.bits(pocBits + 1)
	reader.bits(2)
	if not reader.bits(1):  # no information about the colors
		return 2
	if reader.bits(1) and reader.bits(8) == 255:  # shape of the pixels
		reader.bits(32)
	if reader.bits(1):  # overscan
		reader.bits(1)
	if not reader.bits(1):  # video signal type
		return 2
	reader.bits(4)
	if not reader.bits(1):
		return 2
	reader.bits(8)
	return reader.bits(8)


def hasHlgMessage(data):
	"""Looks into all SEI units, one unit has several messages"""
	if SEI_HLG in data:
		return True
	for match in SEI.finditer(data):
		unit = bytes(data[match.end():match.end() + 2048]).split(b"\0\0\1")[0].replace(b"\0\0\3", b"\0\0")
		position = 0
		while position + 2 < len(unit):
			numbers = []
			for _number in range(2):  # type and size, 255 = more follows
				value = 0
				while position < len(unit) and unit[position] == 255:
					value += 255
					position += 1
				if position >= len(unit):
					break
				numbers.append(value + unit[position])
				position += 1
			if len(numbers) < 2:
				break
			if numbers == [ALTERNATIVE_TRANSFER, 1] and unit[position:position + 1] == b"\x12":
				return True
			position += numbers[1]
	return False


def findFormat(data):
	"""Returns SDR, HDR10 or HLG for a piece of a HEVC video, None if the piece has no SPS"""
	result = None
	for match in SPS.finditer(data):
		try:
			transfer = parseSps(bytes(data[match.start():match.start() + 1024]))
		except ValueError:
			continue  # only the same bytes by chance
		result = TRANSFER.get(transfer, SDR)
		if result != SDR:
			return result
		if hasHlgMessage(data):
			return HLG
	return result


class TsReader:
	"""Puts the packets of a transport stream together, one block of bytes for every PID"""

	def __init__(self):
		self.rest = b""
		self.size = 0
		self.offset = 0
		self.streams = {}

	@staticmethod
	def findSize(data):
		"""Returns the size of the packets and the first byte, (0, 0) if this is no transport stream"""
		for start in range(min(len(data), 400)):
			for size in (188, 192):
				marks = data[start:start + 6 * size:size]
				if len(marks) == 6 and marks == b"\x47" * 6:
					return size, start
		return 0, 0

	def add(self, data):
		"""Returns False if this is no transport stream"""
		data = self.rest + data
		if not self.size:
			self.size, start = self.findSize(data)
			if not self.size:
				return False
			data = data[start:]
		size = self.size
		end = len(data) // size * size
		for start in range(0, end, size):
			if data[start] != 0x47:
				self.size = 0  # some bytes are missing, begin again with the next block
				self.rest = b""
				return True
			control = data[start + 3]
			if control & 0xC0 or not control & 0x10:  # scrambled or without content
				continue
			first = start + 4
			if control & 0x20:
				first += 1 + data[first]
			if first < start + 188:
				pid = (data[start + 1] & 0x1F) << 8 | data[start + 2]
				self.streams.setdefault(pid, bytearray()).extend(data[first:start + 188])
		self.rest = data[end:]
		return True

	def findFormat(self):
		result = None
		for stream in self.streams.values():
			# the SEI comes after the SPS, so wait for more of them
			found = findFormat(stream)
			if found:
				return found
			if found is not None:
				result = found
			elif len(stream) > OVERLAP:
				del stream[:-OVERLAP]
		return result


def readFormat(read, limit, stopped=lambda: False):
	"""
	read returns the next bytes. A normal picture is only believed after some more data, because the message
	about HLG may come later. Returns None if nothing was found.
	"""
	reader = TsReader()
	result = None
	size = 0
	wait = 2
	while size < limit and not stopped():
		data = read(BLOCK)
		if not data:
			break
		size += len(data)
		if not reader.add(data):
			return None
		result = reader.findFormat()
		if result:
			break
		if result is not None:
			wait -= 1
			if wait < 0:
				break
	return result


def readFile(filename, stopped=lambda: False):
	"""A recording or another video file. MKV and MP4 have the SPS at the beginning or the end"""
	with open(filename, "rb") as handle:
		start = handle.read(4096)
		handle.seek(0)
		if TsReader.findSize(start)[0]:
			return readFormat(handle.read, MAX_STREAM, stopped)
		result = findFormat(handle.read(MAX_FILE))
		size = os.path.getsize(filename)
		if result is None and size > MAX_FILE and not stopped():
			handle.seek(max(MAX_FILE, size - MAX_FILE))
			result = findFormat(handle.read(MAX_FILE))
		return result


def readService(reference, port=8001, timeout=8, stopped=lambda: False):
	"""A channel, the receiver itself sends it decrypted to this port"""
	connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
	end = time.monotonic() + timeout
	try:
		connection.request("GET", "/" + reference)
		response = connection.getresponse()
		if response.status != 200:
			raise OSError("status %d" % response.status)
		return readFormat(response.read1, MAX_STREAM, lambda: stopped() or time.monotonic() > end)
	except http.client.HTTPException as err:
		raise OSError(type(err).__name__) from err
	finally:
		connection.close()
