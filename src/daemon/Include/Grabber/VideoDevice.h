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

#ifndef VIDEODEVICE
#define VIDEODEVICE

#include <stddef.h>
#include <string>
#include <vector>

//where the pictures come from
#define SOURCE_AUTO   0
#define SOURCE_DEVICE 1
#define SOURCE_GRAB   2

//Reads the picture directly from the video device of the driver, without the start of the grab program for each one.
//Only some receivers can do that, all others need grab.
class CVideoDevice
{
  public:
    CVideoDevice();
    ~CVideoDevice();

    bool IsUsed(int source) const { return source == SOURCE_DEVICE ? m_support != 0 : source == SOURCE_AUTO && m_support == 2; }
    bool Read(int maxsize, std::vector<unsigned char>& rgb, int& width, int& height);
    void Close();
    void LogSupport();

  private:
    bool ReadFrame();

    std::string                m_chipset;
    int                        m_support; //0: not possible, 1: only if it is chosen, 2: yes
    int                        m_fd;
    std::vector<unsigned char> m_frame;
};

//makes a small picture (red, green, blue) from one of the driver (blue, green, red)
void ScaleFrame(const unsigned char* frame, int framewidth, int frameheight, int maxsize, std::vector<unsigned char>& rgb, int& width, int& height);

#endif //VIDEODEVICE
