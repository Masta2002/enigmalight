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
from Components.ActionMap import ActionMap
from Components.ScrollLabel import ScrollLabel

from . import _, CONFIG_FILE
from .EL_ScreenBase import EL_ScreenBase


class EL_Screen_Help(EL_ScreenBase):

	def __init__(self, session, controller):
		EL_ScreenBase.__init__(self, session, controller)
		questions = (
			(_("How do I start?"), _("Open the Config Editor, choose your device and the number of LEDs and press the yellow key to test the colors.")),
			(_("How do I find a setting?"), _("The settings and the Config Editor are divided into groups. OK opens a group, EXIT goes back to the list, < and > lead to the next group.")),
			(_("How do I use WLED?"), _("In the network: device type WLED and OK on \"Search WLED\". On a USB port: device type Adalight/Momo with rate 115200.")),
			(_("How do I use Philips Hue?"), _("Device type Philips Hue, press OK on \"Connect the bridge\" and then the button on the bridge. Give every lamp its place, or create an entertainment area in the Hue app for fast lights. The blue key shows which lamp is in the selected line.")),
			(_("How do I use LIFX, Yeelight, Govee or Nanoleaf?"), _("Choose this device type and press OK on \"Search the lamps\". Then give every lamp its place, the blue key shows which one it is. Yeelight and Govee need LAN Control in their app.")),
			(_("Are HDR videos possible?"), _("Yes, the format is detected and the colors are corrected automatically. For streams from the internet choose it in the settings, group HDR.")),
			(_("Can the lights be darker at night or off with radio channels?"), _("Yes, both are in the settings: the group Night, and Radio channels in the general settings.")),
			(_("Can I use HyperHDR or Hyperion?"), _("Yes, EnigmaLight can send its colors to them: device type UDP, the address of HyperHDR and port 19446. Switch on the UDP raw receiver there and use the same number and order of LEDs.")),
			(_("Why does the video stop for short moments?"), _("Some receivers with HiSilicon chipset need more than a second to read one picture and stop the video meanwhile. There only Moodlamp is useful, or a long interval in the general settings.")),
			(_("Can I use my boblight.conf?"), _("Yes, copy it to %s.") % CONFIG_FILE),
			(_("Can I use one key of the remote control?"), _("Yes, put an entry of EnigmaLight on a key in the hotkey settings: on/off, next profile or dynamic/moodlamp.")),
			(_("The lights hang, what can I do?"), _("Press 0 in the main menu, this stops EnigmaLight.")),
			(_("Something does not work, how do I report it?"), _("Set the debug logs to \"File\" in the settings, group Logs, and start the lights again. When the error was there, press OK on \"Save logs for support\" and add this file to your report.")),
		)
		self["content"] = ScrollLabel("\n\n".join("%s\n%s" % x for x in questions))
		self["setupActions"] = ActionMap(["OkCancelActions", "NavigationActions"], {
			"cancel": self.close,
			"ok": self.close,
			"up": self["content"].pageUp,
			"down": self["content"].pageDown,
			"left": self["content"].pageUp,
			"right": self["content"].pageDown
		}, -2)
		self.setTitle(_("Help"))
