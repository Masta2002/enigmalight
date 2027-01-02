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
"""
from gettext import bindtextdomain, dgettext, gettext, translation
from os.path import join
from time import localtime, mktime

from Components.config import config, ConfigClock, ConfigDirectory, ConfigFloat, ConfigInteger, ConfigIP, ConfigOnOff, ConfigSelection, ConfigSlider, ConfigSubsection, ConfigText, ConfigYesNo
from Components.Language import language
from Tools.Directories import resolveFilename, SCOPE_PLUGINS

__version__ = "1.43"

PluginLanguageDomain = "EnigmaLight"
PLUGIN_PATH = resolveFilename(SCOPE_PLUGINS, "Extensions/EnigmaLight")
CONFIG_PATH = "/etc/enigma2/enigmalight"  # a part of the settings backup of every image
CONFIG_FILE = CONFIG_PATH + "/enigmalight.conf"
SAMPLES_PATH = join(PLUGIN_PATH, "config_samples")
OLD_CONFIG_FILE = "/etc/enigmalight.conf"  # until version 1.42
TMP_PATH = "/tmp/enigmalight"  # NOSONAR only root writes there


def localeInit():
	bindtextdomain(PluginLanguageDomain, join(PLUGIN_PATH, "locale"))


def pluginCatalog():
	# The plugin's own catalogue for the current language ({} without one); gettext caches the file.
	return getattr(translation(PluginLanguageDomain, join(PLUGIN_PATH, "locale"), fallback=True), "_catalog", {})


def _(txt):
	if not txt:
		return ""
	text = dgettext(PluginLanguageDomain, txt)
	if text == txt and txt not in pluginCatalog():
		# Only strings the plugin does not translate fall back to the catalogue of Enigma2
		text = gettext(txt)
	return text


localeInit()
language.addCallback(localeInit)


def clockTime(hour):
	now = localtime()
	return mktime((now[0], now[1], now[2], hour, 0, 0, 0, 0, -1))


INT_0_100 = [str(x) for x in range(101)]
TENTHS_0_20 = ["%.1f" % (x / 10) for x in range(201)]
# 0.00 to 0.09 in small steps, then 0.1 to 1.0
FINE_0_1 = ["0.0%d" % x for x in range(10)] + TENTHS_0_20[1:11]

config.plugins.enigmalight = ConfigSubsection()

config.plugins.enigmalight.about = ConfigSelection(default="1", choices=[("1", " ")])  # need this for seperator in settings
config.plugins.enigmalight.sampleBackground = ConfigYesNo(default=False)
config.plugins.enigmalight.sampleBackground_mvi = ConfigSelection(default="rgb_test", choices=[
	("rgb_test", _("RGB Test")),
	("blackbar_test", _("Blackbar Test (horizontal)")),
	("blackbar_test2", _("Blackbar Test (vertical)")),
	("wallpaper_and", _("Blue wallpaper")),
	("bars_test", _("Bars Test")),
	("white", _("Solid: White")),
	("aquamarine", _("Solid: Aquamarine")),
	("blue", _("Solid: Blue")),
	("royalblue", _("Solid: Royalblue")),
	("red", _("Solid: Red")),
	("green", _("Solid: Green")),
	("gray", _("Solid: Gray")),
	("lightgray", _("Solid: Lightgray")),
	("magenta", _("Solid: Magenta")),
	("yellow", _("Solid: Yellow")),
	("yellowdark", _("Solid: Dark yellow")),
	("circles", _("Circles")),
	("rose", _("Rose"))
])

config.plugins.enigmalight.showstatusbar = ConfigYesNo(default=True)
config.plugins.enigmalight.showstatusbar_tuning = ConfigYesNo(default=True)  # remove statusbar from colortuning screen

config.plugins.enigmalight.remote_server = ConfigOnOff(default=False)
config.plugins.enigmalight.remote_port = ConfigInteger(default=1414, limits=(1, 65535))

config.plugins.enigmalight.EnableEventLog = ConfigSelection(default="0", choices=[
	("0", _("off")),
	("1", _("Console")),
	("file", _("File"))
])
config.plugins.enigmalight.log_path = ConfigDirectory(default="/home/root/logs", visible_width=50)
OLD_LOG_PATHS = {"2": TMP_PATH, "/hdd/enigmalight": "/hdd/enigmalight", "/home/root/logs": "/home/root/logs"}  # until version 1.42 one setting for both
if config.plugins.enigmalight.EnableEventLog.saved_value in OLD_LOG_PATHS:
	config.plugins.enigmalight.log_path.value = OLD_LOG_PATHS[config.plugins.enigmalight.EnableEventLog.saved_value]
	config.plugins.enigmalight.log_path.save()
	config.plugins.enigmalight.EnableEventLog.value = "file"
	config.plugins.enigmalight.EnableEventLog.save()
config.plugins.enigmalight.save_logs = ConfigSelection(default="", choices=[("", _("press OK"))])  # a line for the OK key
config.plugins.enigmalight.configfilepath = ConfigDirectory(default=CONFIG_FILE, visible_width=50)

config.plugins.enigmalight.server = ConfigOnOff(default=False)
config.plugins.enigmalight.mode = ConfigSelection(default="2", choices=[
	("1", _("Moodlamp")),
	("2", _("Dynamic"))
])

config.plugins.enigmalight.standbymode = ConfigSelection(default="0", choices=[
	("0", _("Lights off")),
	("1", _("Moodlamp"))
])

config.plugins.enigmalight.radio = ConfigSelection(default="same", choices=[
	("same", _("No change")),
	("moodlamp", _("Moodlamp")),
	("off", _("Lights off"))
])

config.plugins.enigmalight.fade = ConfigSelection(default="0", choices=[
	("0", _("Off")),
	("500", _("%s seconds") % "0.5"),
	("1000", _("%s seconds") % "1"),
	("2000", _("%s seconds") % "2"),
	("3000", _("%s seconds") % "3"),
	("5000", _("%s seconds") % "5")
])

# the values are the numbers Enigma2 uses for the gamma of a video
config.plugins.enigmalight.hdr = ConfigYesNo(default=True)
config.plugins.enigmalight.hdr_unknown = ConfigSelection(default="0", choices=[
	("0", _("no HDR")),
	("3", "HLG"),
	("2", "HDR10")
])

config.plugins.enigmalight.moodlamp_fader_brightness = ConfigSlider(default=40, increment=1, limits=(1, 100))  # percent
speeds = [
	("25", _("Very slow")),
	("50", _("Slow")),
	("100", _("Normal")),
	("200", _("Fast")),
	("400", _("Faster")),
	("800", _("Very fast"))
]
config.plugins.enigmalight.moodlamp_fader_speed = ConfigSelection(default="100", choices=speeds)
config.plugins.enigmalight.moodlamp_rainbow_brightness = ConfigSlider(default=100, increment=1, limits=(1, 100))  # percent
config.plugins.enigmalight.moodlamp_rainbow_speed = ConfigSelection(default="0", choices=[("0", _("Stands still"))] + speeds)
config.plugins.enigmalight.moodlamp_static_brightness = ConfigSlider(default=100, increment=1, limits=(1, 100))  # percent
config.plugins.enigmalight.moodlamp_static_color_r = ConfigSlider(default=255, increment=1, limits=(0, 255))
config.plugins.enigmalight.moodlamp_static_color_g = ConfigSlider(default=21, increment=1, limits=(0, 255))
config.plugins.enigmalight.moodlamp_static_color_b = ConfigSlider(default=2, increment=1, limits=(0, 255))

config.plugins.enigmalight.address = ConfigIP(default=[127, 0, 0, 1])

config.plugins.enigmalight.port = ConfigInteger(default=19333, limits=(1, 65535))
config.plugins.enigmalight.network_onoff = ConfigOnOff(default=False)

config.plugins.enigmalight.moodlamp_mode = ConfigSelection(default="1", choices=[
	("1", _("Static color")),
	("3", _("RGBTest")),
	("4", _("Color fader")),
	("5", _("Rainbow"))
])

config.plugins.enigmalight.use_live_adjust = ConfigSelection(default="false", choices=[
	("false", _("Automatic")),
	("true", _("Manual"))
])

config.plugins.enigmalight.adjustr = ConfigSlider(default=255, increment=1, limits=(0, 255))
config.plugins.enigmalight.adjustg = ConfigSlider(default=255, increment=1, limits=(0, 255))
config.plugins.enigmalight.adjustb = ConfigSlider(default=255, increment=1, limits=(0, 255))

config.plugins.enigmalight.threshold = ConfigSelection(default="0", choices=INT_0_100)
config.plugins.enigmalight.cluster = ConfigSelection(default="1", choices=[str(x) for x in range(1, 11)])
config.plugins.enigmalight.autostart = ConfigSelection(default="0", choices=[
	("0", _("Off")),
	("1", _("Start server on boot")),
	("2", _("Start Dynamic on boot")),
	("3", _("Start Moodlamp on boot"))
])

PROFILES = [
	("0", _("Custom Profile 0")),
	("1", _("Custom Profile 1")),
	("2", _("Custom Profile 2")),
	("3", _("Custom Profile 3")),
	("4", _("Custom Profile 4")),
	("5", _("Custom Profile 5")),
	("6", _("Custom Profile 6"))
]
config.plugins.enigmalight.presets = ConfigSelection(default="1", choices=PROFILES)

config.plugins.enigmalight.night = ConfigYesNo(default=False)
config.plugins.enigmalight.night_start = ConfigClock(default=clockTime(22))
config.plugins.enigmalight.night_end = ConfigClock(default=clockTime(6))
config.plugins.enigmalight.night_mode = ConfigSelection(default="dark", choices=[("dark", _("Darker"))] + PROFILES)
config.plugins.enigmalight.night_brightness = ConfigSelection(default="40", choices=[(str(x), "%d %%" % x) for x in range(5, 100, 5)])

config.plugins.enigmalight.interval = ConfigSelection(default="0.10", choices=["%.2f" % (x / 100) for x in (*range(1, 51), 75, 100, 150, 200, 300, 500)])  # some receivers need more than a second for a picture
config.plugins.enigmalight.picture_width = ConfigSelection(default="128", choices=[(x, _("%s pixels") % x) for x in ("64", "128", "192", "256")])
config.plugins.enigmalight.picture_source = ConfigSelection(default="0", choices=[
	("0", _("Automatic")),
	("1", _("Video device")),
	("2", _("Grab program"))
])
config.plugins.enigmalight.value = ConfigSelection(default="1.0", choices=TENTHS_0_20)
config.plugins.enigmalight.saturation = ConfigSelection(default="1.0", choices=TENTHS_0_20)
config.plugins.enigmalight.valuemin = ConfigSelection(default="0.00", choices=FINE_0_1)
config.plugins.enigmalight.valuemax = ConfigSelection(default="1.0", choices=FINE_0_1)
config.plugins.enigmalight.gamma = ConfigSelection(default="2.2", choices=TENTHS_0_20[10:101])
config.plugins.enigmalight.saturationmin = ConfigSelection(default="0.00", choices=FINE_0_1)
config.plugins.enigmalight.saturationmax = ConfigSelection(default="1.0", choices=FINE_0_1)
config.plugins.enigmalight.speed = ConfigSelection(default="60", choices=INT_0_100)
config.plugins.enigmalight.autospeed = ConfigSelection(default="0", choices=INT_0_100)
config.plugins.enigmalight.delay = ConfigSelection(default="0", choices=[str(x) for x in range(21)])

config.plugins.enigmalight.blackbar_h = ConfigOnOff(default=False)
config.plugins.enigmalight.blackbar_v = ConfigOnOff(default=False)
config.plugins.enigmalight.blackbar_f = ConfigSelection(default="10", choices=[str(x) for x in range(10, 101, 10)])
config.plugins.enigmalight.type = ConfigSelection(default="Adalight/Momo", choices=[
	("Adalight/Momo", "Adalight/Momo"),
	("Ambioder", "Ambioder"),
	("Atmolight", "Atmolight"),
	("Karatelight", "Karatelight"),
	("Lightpack1", "Lightpack Firmware < 6.2"),
	("Lightpack2", "Lightpack Firmware 6.3 >"),
	("Oktolight", "Oktolight"),
	("Sedulight 5A A0 A5", "Sedulight 96 channels"),
	("Sedulight 5A A1 A5", "Sedulight 256 channels"),
	("Sedulight 5A A2 A5", "Sedulight 512 channels"),
	("Sedulight 5A B0 A5", "Sedulight 768 channels"),
	("iBelight", "iBelight"),
	("WifiLight", "WifiLight, limitlessled.."),
	("WLED", "WLED (network)"),
	("UDP", "UDP raw RGB (network)"),
	("Philips Hue", "Philips Hue"),
	("Lamps", "LIFX, Yeelight, Govee, Nanoleaf")
])

config.plugins.enigmalight.hue_also = ConfigYesNo(default=False)
config.plugins.enigmalight.hue_ip = ConfigIP(default=[0, 0, 0, 0])  # 0.0.0.0 = search
config.plugins.enigmalight.hue_mode = ConfigSelection(default="normal", choices=[
	("normal", _("Normal (slow)")),
	("entertainment", _("Entertainment (fast)"))
])
config.plugins.enigmalight.hue_restore = ConfigSelection(default="off", choices=[
	("off", _("Switch the lamps off")),
	("restore", _("Lamps as before"))
])

config.plugins.enigmalight.lamps_also = ConfigYesNo(default=False)
config.plugins.enigmalight.lamps_ip = ConfigIP(default=[0, 0, 0, 0])  # 0.0.0.0 = search
config.plugins.enigmalight.lamps_restore = ConfigSelection(default="off", choices=[
	("off", _("Switch the lamps off")),
	("restore", _("Lamps as before"))
])

config.plugins.enigmalight.wifilight_ip = ConfigIP(default=[0, 0, 0, 0])
config.plugins.enigmalight.wifilight_port = ConfigInteger(default=50000, limits=(1, 65535))

config.plugins.enigmalight.udp_ip = ConfigIP(default=[0, 0, 0, 0])
config.plugins.enigmalight.wled_end = ConfigSelection(default="off", choices=[
	("off", _("Switch WLED off")),
	("preset", _("Start a WLED preset")),
	("effect", _("Effect of WLED as before"))
])
config.plugins.enigmalight.wled_preset = ConfigInteger(default=1, limits=(1, 250))
config.plugins.enigmalight.wled_search = ConfigSelection(default="", choices=[("", _("press OK"))])  # a line for the OK key
config.plugins.enigmalight.udp_port = ConfigInteger(default=21324, limits=(1, 65535))

config.plugins.enigmalight.bus = ConfigInteger(default=0, limits=(0, 255))  # 0 = first device
config.plugins.enigmalight.laddress = ConfigInteger(default=0, limits=(0, 255))  # 0 = first device
config.plugins.enigmalight.serial = ConfigText(default="", fixed_size=False)  # empty = first device

config.plugins.enigmalight.output = ConfigDirectory(default="/dev/ttyUSB0")

config.plugins.enigmalight.rate = ConfigInteger(default=115200, limits=(1, 500000))
config.plugins.enigmalight.lights_left = ConfigInteger(default=0, limits=(0, 999))
config.plugins.enigmalight.lights_top = ConfigInteger(default=0, limits=(0, 999))
config.plugins.enigmalight.lights_right = ConfigInteger(default=0, limits=(0, 999))
config.plugins.enigmalight.lights_bottom = ConfigInteger(default=0, limits=(0, 999))
config.plugins.enigmalight.lights_bottom_right = ConfigInteger(default=0, limits=(0, 999))
config.plugins.enigmalight.lights_bottom_left = ConfigInteger(default=0, limits=(0, 999))
config.plugins.enigmalight.lights_bottom_center = ConfigInteger(default=0, limits=(0, 999))

config.plugins.enigmalight.layout = ConfigSelection(default="strip", choices=[
	("strip", _("Strip around the TV")),
	("matrix", _("Matrix"))
])
config.plugins.enigmalight.matrix_width = ConfigInteger(default=16, limits=(1, 128))
config.plugins.enigmalight.matrix_height = ConfigInteger(default=16, limits=(1, 128))
config.plugins.enigmalight.matrix_begin = ConfigSelection(default="top-left", choices=[
	("top-left", _("top left")),
	("top-right", _("top right")),
	("bottom-left", _("bottom left")),
	("bottom-right", _("bottom right"))
])
config.plugins.enigmalight.matrix_lines = ConfigSelection(default="rows", choices=[
	("rows", _("Rows")),
	("columns", _("Columns"))
])
config.plugins.enigmalight.matrix_zigzag = ConfigYesNo(default=False)

config.plugins.enigmalight.scanl = ConfigInteger(default=10, limits=(0, 100))
config.plugins.enigmalight.scanr = ConfigInteger(default=10, limits=(0, 100))
config.plugins.enigmalight.scant = ConfigInteger(default=10, limits=(0, 100))
config.plugins.enigmalight.scanb = ConfigInteger(default=10, limits=(0, 100))

config.plugins.enigmalight.color_order = ConfigSelection(default="0", choices=[
	("0", "RGB"),
	("1", "BGR"),
	("2", "GBR"),
	("3", "GRB"),
	("4", "BRG"),
	("5", "RBG")
])

config.plugins.enigmalight.begincount_cw = ConfigSelection(default="left-bottom", choices=[
	("left-bottom", _("LEFT [bottom]")),
	("top-left", _("TOP [left]")),
	("right-top", _("RIGHT [top]")),
	("bottom-right", _("BOTTOM [right]")),
	("bottom-middle-left", _("BOTTOM [middle]"))
])

config.plugins.enigmalight.begincount_bw = ConfigSelection(default="bottom-left", choices=[
	("bottom-left", _("BOTTOM [left]")),
	("right-bottom", _("RIGHT [bottom]")),
	("top-right", _("TOP [right]")),
	("left-top", _("LEFT [top]")),
	("bottom-middle-right", _("BOTTOM [middle]"))
])

config.plugins.enigmalight.clockwise = ConfigSelection(default="1", choices=[
	("1", _("Clockwise")),
	("2", _("Anti-clockwise"))
])
config.plugins.enigmalight.floorstand = ConfigSelection(default="1", choices=[
	("1", _("No")),
	("2", _("Yes"))
])
config.plugins.enigmalight.precision = ConfigInteger(default=255, limits=(15, 255))

config.plugins.enigmalight.m_3dmode = ConfigSelection(default="1", choices=[
	("1", _("Disabled")),
	("2", _("Top and Bottom")),
	("3", _("SidebySide"))
])

config.plugins.enigmalight.config_r_gamma = ConfigFloat(default=[0, 91], limits=[(0, 9), (0, 99)])
config.plugins.enigmalight.config_r_blacklevel = ConfigFloat(default=[0, 0], limits=[(0, 9), (0, 99)])
config.plugins.enigmalight.config_g_gamma = ConfigFloat(default=[0, 86], limits=[(0, 9), (0, 99)])
config.plugins.enigmalight.config_g_blacklevel = ConfigFloat(default=[0, 0], limits=[(0, 9), (0, 99)])

config.plugins.enigmalight.config_b_gamma = ConfigFloat(default=[0, 95], limits=[(0, 9), (0, 99)])
config.plugins.enigmalight.config_b_blacklevel = ConfigFloat(default=[0, 0], limits=[(0, 9), (0, 99)])

config.plugins.enigmalight.timer_standby_onoff = ConfigYesNo(default=True)
config.plugins.enigmalight.timer_onoff = ConfigOnOff(default=False)
config.plugins.enigmalight.time_start = ConfigClock(default=clockTime(20))
config.plugins.enigmalight.time_end = ConfigClock(default=clockTime(23))
config.plugins.enigmalight.message_onoff = ConfigOnOff(default=False)
config.plugins.enigmalight.message_error_onoff = ConfigOnOff(default=False)
