/*
 * EnigmaLight (c) 2014 Speedy1985, Oktay Oeztueter (Based on Boblight from Bob Loosen)
 * parts of this code were taken from
 *
 * - aiograb		(http://schwerkraft.elitedvb.net/projects/aio-grab/)
 * - Boblight (c) 2009 Bob Loosen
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

#include <iostream>
#include <time.h>
#include <assert.h> 
#include <stdio.h>
#include <stdlib.h>

#include "Util/Bitmap.h"
#include "Util/Misc.h"
#include "Util/Log.h"

#include <string.h>
#include <vector>

using namespace std;

//Constructor
CBitmap::CBitmap(unsigned char* data, int xres=0, int yres=0)
{
    //Counter for saving images
    filename_count = 0;

    m_xres   = xres;
    m_yres   = yres;

    m_data   = data;
    
    memset(m_data,0,m_xres*m_yres*4);    

    m_xres_old = 0;
    m_yres_old = 0;
}

CBitmap::~CBitmap()
{
  Log("[Bitmap] Destroy bitmaps..");

  // free all memory
  if (m_data && m_data != NULL)
    free(m_data);
}

void CBitmap::SetData(unsigned char* data, int xres, int yres)
{
  //If m_data exists remove it
  if (m_data != NULL)
  {    
    free(m_data);
  }

  m_xres   = xres;
  m_yres   = yres;

  m_data = data;
  memset(m_data,0,xres*yres*4);
}

void CBitmap::SaveImage()
{
  char filename [50]; // stores the filename
  snprintf (filename, sizeof(filename), "/tmp/enigmalight/enigmalight_%04d.bmp", filename_count++);  // NOSONAR

  FILE* file = fopen(filename, "wb");
  if (file == NULL)
  {
    LogError("Unable to write %s", filename);
    return;
  }

  // 24 bits per pixel, the size of every line is a multiple of 4 bytes
  const unsigned int linesize = (m_xres * 3 + 3) / 4 * 4;
  const unsigned int headersize = 54;
  const unsigned int fields[13] = { headersize + linesize * m_yres, 0, headersize, 40, (unsigned int)m_xres,
    (unsigned int)m_yres, 1 | 24 << 16, 0, linesize * m_yres, 0, 0, 0, 0 };

  std::vector<unsigned char> header(1, 'B');
  header.push_back('M');
  for (int i = 0; i < 13; ++i)
  {
    for (int shift = 0; shift < 32; shift += 8)
      header.push_back(fields[i] >> shift & 0xFF);
  }
  bool ok = fwrite(&header[0], header.size(), 1, file) == 1;

  // The last line is the first one in the file, the colors are blue, green, red
  std::vector<unsigned char> line(linesize + 1);
  for (int y = m_yres - 1; y >= 0 && ok; --y)
  {
    for (int x = 0; x < m_xres; ++x)
    {
      const unsigned char* pixel = m_data + (y * m_xres + x) * 3;
      line[x * 3] = pixel[2];
      line[x * 3 + 1] = pixel[1];
      line[x * 3 + 2] = pixel[0];
    }
    ok = fwrite(&line[0], 1, linesize, file) == linesize;
  }

  if (fclose(file) == 0 && ok)
    Log("Bitmap saved to %s (%dx%d)", filename, m_xres, m_yres);
  else
    LogError("Unable to write %s", filename);
}

Color CBitmap::GetPixel(int x, int y)
{
  int offset = (y*m_xres+x)*3;
        
  Color c;

  c.R = m_data[offset+0];
  c.G = m_data[offset+1];
  c.B = m_data[offset+2];

  //cout << "GetPixel >> R:" << c.R << " G:" << c.G << " B:" << c.B << "\n";
  
  return c;
}

void CBitmap::SetPixel(int x, int y, int color)
{
  int offset = (y*m_xres+x)*3;
  //cout << "color hex " << color << "\n";
  //cout << "SetPixel @ X:"<< x << "Y:"<< y << " R:" << color / 0x10000 << " G:" << (color / 0x100) % 0x100 << " B:" << color % 0x10000 << "\n";
  m_data[offset+0] = Clamp(color / 0x10000,0,255);
  m_data[offset+1] = Clamp((color / 0x100) % 0x100,0,255);
  m_data[offset+2] = Clamp(color % 0x10000,0,255);  
}