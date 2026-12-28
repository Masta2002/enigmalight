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

#ifndef FADER
#define FADER

#include "Util/Inclstdint.h"
#include "Util/Mutex.h"

//The brightness of all lights together from 0 to 1. The GUI makes them darker at night, and it can fade them in and out.
class CFader
{
  public:
    CFader();

    void  SetTime(int msecs);                //how long it takes from dark to bright
    void  SetBrightness(float brightness);   //the brightness when the lights are on
    void  On(bool fromdark);                 //starts to fade in
    void  Off();                             //starts to fade out
    void  Reset(int64_t delay);              //full brightness after some time, for the clients of the server
    float GetValue();
    bool  IsDark();

  private:
    void  Update();

    CMutex  m_mutex;
    int     m_msecs;
    bool    m_on;
    float   m_brightness;
    float   m_value;
    int64_t m_lastupdate;
    int64_t m_wait;          //do not change the value before this time
};

#endif //FADER
