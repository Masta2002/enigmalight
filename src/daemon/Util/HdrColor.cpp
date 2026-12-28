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

#include <math.h>

#include "Util/HdrColor.h"
#include "Util/Misc.h"

#define WHITE 203.0  //nit
#define PEAK  1000.0 //nit, the screen HLG is made for

//SMPTE ST 2084, returns nit
static double PqToLight(double value)
{
  double power = pow(value, 32.0 / 2523.0);
  return 10000.0 * pow(Max(power - 3424.0 / 4096.0, 0.0) / (2413.0 / 128.0 - 2392.0 / 128.0 * power), 16384.0 / 2610.0);
}

//ARIB STD-B67, returns the light in front of the camera from 0 to 1
static double HlgToLight(double value)
{
  if (value <= 0.5)
    return value * value / 3.0;
  return (exp((value - 0.55991073) / 0.17883277) + 0.28466892) / 12.0;
}

CHdrColor::CHdrColor()
{
  m_mode = HDR_OFF;
  for (int i = 0; i < 1024; i++)
    m_output[i] = (unsigned char)lround(pow(i / 1023.0, 2.0 / 2.4) * 255.0);
}

void CHdrColor::SetMode(int mode)
{
  if (mode == m_mode)
    return;

  m_mode = mode;
  for (int i = 0; i < 256; i++)
    m_light[i] = mode == HDR_PQ ? PqToLight(i / 255.0) / WHITE : HlgToLight(i / 255.0);
  for (int i = 0; i < 1024; i++)
    m_system[i] = pow(Max(i, 1) / 1023.0, 0.2) * PEAK / WHITE;
}

void CHdrColor::Convert(unsigned char* rgb, size_t pixels) const
{
  if (m_mode != HDR_PQ && m_mode != HDR_HLG)
    return;

  for (unsigned char* end = rgb + pixels * 3; rgb < end; rgb += 3)
  {
    float r = m_light[rgb[0]];
    float g = m_light[rgb[1]];
    float b = m_light[rgb[2]];

    if (m_mode == HDR_HLG)
    {
      float factor = m_system[(int)((r * 0.2627f + g * 0.6780f + b * 0.0593f) * 1023.0f)];
      r *= factor;
      g *= factor;
      b *= factor;
    }

    //BT.2020 to BT.709
    float out[3] = {
      1.6605f * r - 0.5876f * g - 0.0728f * b,
      -0.1246f * r + 1.1329f * g - 0.0083f * b,
      -0.0182f * r - 0.1006f * g + 1.1187f * b
    };

    //colors brighter than white keep their hue
    float highest = Max(Max(out[0], out[1]), Max(out[2], 1.0f));
    for (int i = 0; i < 3; i++)
      rgb[i] = m_output[(int)(sqrtf(Max(out[i], 0.0f) / highest) * 1023.0f)];
  }
}
