/*
 * EnigmaLight (c) 2014 Speedy1985, Oktay Oeztueter (Based on Boblight from Bob Loosen)
 * parts of this code were taken from
 *
 * - aiograb		(http://schwerkraft.elitedvb.net/projects/aio-grab/)
 * - enigmalight (c) 2009 Bob Loosen
 * 
 * EnigmaLight is free software: you can redistribute it and/or modify it
 * under the terms of the GNU General Public License as published by the
 * Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 * 
 * EnigmaLight is distributed in the hope that it will be useful, but
 * WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
 * See the GNU General Public License for more details.
 * 
 * You should have received a copy of the GNU General Public License along
 * with this program.  If not, see <http://www.gnu.org/licenses/>.
 */

#include "Device/UdpPackets.h"

#define DRGB      2
#define DNRGB     4
#define DRGBLEDS  490
#define DNRGBLEDS 489

void BuildWledPackets(const std::vector<uint8_t>& values, int timeout, std::vector<std::vector<uint8_t> >& packets)
{
  packets.clear();
  size_t leds = values.size() / 3;

  if (leds <= DRGBLEDS)
  {
    std::vector<uint8_t> packet;
    packet.push_back(DRGB);
    packet.push_back(timeout);
    packet.insert(packet.end(), values.begin(), values.begin() + leds * 3);
    packets.push_back(packet);
    return;
  }

  for (size_t start = 0; start < leds; start += DNRGBLEDS)
  {
    size_t end = start + DNRGBLEDS < leds ? start + DNRGBLEDS : leds;
    std::vector<uint8_t> packet;
    packet.push_back(DNRGB);
    packet.push_back(timeout);
    packet.push_back(start >> 8);
    packet.push_back(start & 0xFF);
    packet.insert(packet.end(), values.begin() + start * 3, values.begin() + end * 3);
    packets.push_back(packet);
  }
}
