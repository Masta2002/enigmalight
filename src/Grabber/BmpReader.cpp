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

#include "Grabber/BmpReader.h"

static unsigned int ReadLE(const unsigned char* data, int bytes)
{
  unsigned int value = 0;
  for (int i = bytes - 1; i >= 0; i--)
    value = (value << 8) | data[i];
  return value;
}

bool ReadBmp(const unsigned char* bmp, size_t size, int maxsize, std::vector<unsigned char>& rgb, int& width, int& height)
{
  if (size < 54 || bmp[0] != 'B' || bmp[1] != 'M')
    return false;

  size_t offset  = ReadLE(bmp + 10, 4);
  int srcwidth   = (int)ReadLE(bmp + 18, 4);
  int srcheight  = (int)ReadLE(bmp + 22, 4);
  size_t bytes   = ReadLE(bmp + 28, 2) / 8;
  bool   topdown = srcheight < 0; //normally the last line comes first
  if (topdown)
    srcheight = -srcheight;

  if (srcwidth < 1 || srcwidth > 8192 || srcheight < 1 || srcheight > 8192 || (bytes != 3 && bytes != 4))
    return false;

  //lines are filled up to a multiple of 4 bytes, but not every version of grab does that
  size_t stride = (srcwidth * bytes + 3) / 4 * 4;
  if (offset > size || size - offset < stride * srcheight)
    stride = srcwidth * bytes;
  if (offset < 54 || offset > size || size - offset < stride * srcheight)
    return false;

  int step = 1;
  while (srcwidth / step > maxsize || srcheight / step > maxsize)
    step++;
  width  = srcwidth / step;
  height = srcheight / step;
  if (width < 1 || height < 1)
    return false;

  rgb.resize((size_t)width * height * 3);
  unsigned char* dst = &rgb[0];
  for (int y = 0; y < height; y++)
  {
    int line = y * step + step / 2;
    if (!topdown)
      line = srcheight - 1 - line;
    const unsigned char* src = bmp + offset + line * stride + (step / 2) * bytes;
    for (int x = 0; x < width; x++, src += step * bytes, dst += 3)
    {
      dst[0] = src[2];
      dst[1] = src[1];
      dst[2] = src[0];
    }
  }
  return true;
}
