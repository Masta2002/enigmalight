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

#include "Util/Fader.h"
#include "Util/Lock.h"
#include "Util/Misc.h"
#include "Util/TimeUtils.h"

CFader::CFader()
{
  m_msecs = 0;
  m_on = true;
  m_brightness = 1.0;
  m_value = 1.0;
  m_lastupdate = GetTimeUs();
  m_wait = 0;
}

//moves the value to the wanted one, the lock is already set
void CFader::Update()
{
  int64_t now = GetTimeUs();
  float   target = m_on ? m_brightness : 0.0f;

  if (now < m_wait)
  {
    m_lastupdate = now;
    return;
  }

  if (m_msecs <= 0 || m_wait != 0)
  {
    m_value = target;
  }
  else
  {
    float step = (now - m_lastupdate) / (m_msecs * 1000.0f);
    if (m_value < target)
      m_value = Min(m_value + step, target);
    else
      m_value = Max(m_value - step, target);
  }
  m_wait = 0;
  m_lastupdate = now;
}

void CFader::SetTime(int msecs)
{
  CLock lock(m_mutex);
  Update();
  m_msecs = msecs;
}

void CFader::SetBrightness(float brightness)
{
  CLock lock(m_mutex);
  Update();
  m_brightness = brightness;
}

void CFader::On(bool fromdark)
{
  CLock lock(m_mutex);
  Update();
  m_on = true;
  m_wait = 0;
  if (fromdark && m_msecs > 0)
    m_value = 0.0;
}

void CFader::Off()
{
  CLock lock(m_mutex);
  Update();
  m_on = false;
  m_wait = 0;
}

void CFader::Reset(int64_t delay)
{
  CLock lock(m_mutex);
  m_on = true;
  m_wait = GetTimeUs() + delay;
}

float CFader::GetValue()
{
  CLock lock(m_mutex);
  Update();
  return m_value;
}

bool CFader::IsDark()
{
  return GetValue() <= 0.0;
}
