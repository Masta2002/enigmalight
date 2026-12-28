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

#ifndef BMPREADER
#define BMPREADER

#include <stddef.h>
#include <vector>

//Turns the BMP file of the grab program into RGB data from top to bottom.
//Pictures that are larger than maxsize in one direction are scaled down.
//Returns false if the data is not complete or not a BMP with 24 or 32 bits.
bool ReadBmp(const unsigned char* bmp, size_t size, int maxsize, std::vector<unsigned char>& rgb, int& width, int& height);

#endif //BMPREADER
