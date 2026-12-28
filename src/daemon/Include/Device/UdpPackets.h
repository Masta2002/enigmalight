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

#ifndef UDPPACKETS
#define UDPPACKETS

#include <stddef.h>
#include <stdint.h>
#include <vector>

//Splits the channel values (3 for every led) into the packets for a WLED controller, realtime protocol DRGB or,
//for more than 490 leds, DNRGB. After timeout seconds without a packet WLED returns to its own state.
void BuildWledPackets(const std::vector<uint8_t>& values, int timeout, std::vector<std::vector<uint8_t> >& packets);

#endif //UDPPACKETS
