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

#ifndef HDRCOLOR
#define HDRCOLOR

#include <stddef.h>

//the same numbers that Enigma2 uses for the gamma of a video
#define HDR_OFF 0
#define HDR_PQ  2
#define HDR_HLG 3

//The grab program delivers HDR pictures as they are in the video, without a conversion their colors are pale.
//This turns them into normal pictures (BT.709), the white of texts and walls (203 nit) gets the full brightness.
class CHdrColor
{
  public:
    CHdrColor();

    void SetMode(int mode);
    void Convert(unsigned char* rgb, size_t pixels) const;

  private:
    int           m_mode;
    float         m_light[256];     //value of the video -> light
    float         m_system[1024];   //only HLG: brightness of a pixel -> factor
    unsigned char m_output[1024];   //square root of the light -> value for the lights
};

#endif //HDRCOLOR
