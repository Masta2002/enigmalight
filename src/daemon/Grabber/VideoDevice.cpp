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

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#include "Util/Log.h"
#include "Grabber/VideoDevice.h"

//the driver always delivers this size, 3 bytes per pixel
#define FRAMEWIDTH  1920
#define FRAMEHEIGHT 1080
#define FRAMESIZE   ((size_t)FRAMEWIDTH * FRAMEHEIGHT * 3)

//every pixel of the small picture is the average of SAMPLES x SAMPLES pixels
#define SAMPLES 3

#define DEVICE "/dev/dvb/adapter0/video0"

//the chipsets where the grab program reads the same device
static const char* g_chipsets[] = { "7251", "7252", "7278", "7366", "7376", "7444" };

//the video may stop for a moment while it is read, so it has to be chosen
static const char* g_trychipsets[] = { "hi3716", "hi3798" };

static int GetSupport(std::string& name)
{
  char chipset[64] = "";
  FILE* file = fopen("/proc/stb/info/chipset", "r");
  if (file == NULL)
    return 0;
  if (fgets(chipset, sizeof(chipset), file) == NULL)
    chipset[0] = 0;
  fclose(file);
  chipset[strcspn(chipset, "\r\n")] = 0;
  name = chipset;

  for (size_t i = 0; i < sizeof(g_chipsets) / sizeof(g_chipsets[0]); i++)
  {
    if (strstr(chipset, g_chipsets[i]) != NULL)
      return 2;
  }
  for (size_t i = 0; i < sizeof(g_trychipsets) / sizeof(g_trychipsets[0]); i++)
  {
    if (strstr(chipset, g_trychipsets[i]) != NULL)
      return 1;
  }
  return 0;
}

CVideoDevice::CVideoDevice() : m_support(GetSupport(m_chipset)), m_fd(-1)
{
}

CVideoDevice::~CVideoDevice()
{
  Close();
}

void CVideoDevice::LogSupport()
{
  const char* support[] = { "not possible, grab is used", "only if it is chosen", "possible" };
  Log("Chipset: %s, direct reading from the video device: %s", m_chipset.empty() ? "unknown" : m_chipset.c_str(), support[m_support]);
}

void CVideoDevice::Close()
{
  if (m_fd != -1)
    close(m_fd);
  m_fd = -1;
}

bool CVideoDevice::ReadFrame()
{
  if (m_fd == -1)
    m_fd = open(DEVICE, O_RDONLY | O_CLOEXEC);
  if (m_fd == -1)
    return false;

  m_frame.resize(FRAMESIZE);
  ssize_t size;
  do
    size = read(m_fd, &m_frame[0], FRAMESIZE);
  while (size == -1 && errno == EINTR);

  return size == (ssize_t)FRAMESIZE;
}

bool CVideoDevice::Read(int maxsize, std::vector<unsigned char>& rgb, int& width, int& height)
{
  //open the device again once, the driver may have been reset
  if (!ReadFrame())
  {
    Close();
    if (!ReadFrame())
    {
      Close();
      return false;
    }
  }
  ScaleFrame(&m_frame[0], FRAMEWIDTH, FRAMEHEIGHT, maxsize, rgb, width, height);
  return true;
}

void ScaleFrame(const unsigned char* frame, int framewidth, int frameheight, int maxsize, std::vector<unsigned char>& rgb, int& width, int& height)
{
  width  = framewidth < maxsize ? framewidth : maxsize;
  height = frameheight * width / framewidth;
  rgb.resize((size_t)width * height * 3);

  std::vector<unsigned int> sums(width * 3);
  unsigned char* dst = &rgb[0];
  for (int y = 0; y < height; y++)
  {
    sums.assign(sums.size(), 0);
    for (int i = 0; i < SAMPLES; i++)
    {
      //the middle of each part of the pixel
      size_t line = (size_t)((y * SAMPLES + i) * 2 + 1) * frameheight / (height * SAMPLES * 2);
      const unsigned char* src = frame + line * framewidth * 3;
      for (int x = 0; x < width * SAMPLES; x++)
      {
        const unsigned char* pixel = src + (size_t)(x * 2 + 1) * framewidth / (width * SAMPLES * 2) * 3;
        unsigned int* sum = &sums[x / SAMPLES * 3];
        sum[0] += pixel[2];
        sum[1] += pixel[1];
        sum[2] += pixel[0];
      }
    }
    for (int x = 0; x < width * 3; x++)
      *dst++ = (sums[x] + SAMPLES * SAMPLES / 2) / (SAMPLES * SAMPLES);
  }
}
