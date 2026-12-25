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

#ifndef CDEVICEUDP
#define CDEVICEUDP

#include "Device/Device.h"

//Leds in the network. WLED: realtime protocol of WLED, UDPRAW: only the RGB bytes in one packet
class CDeviceUdp : public CDevice
{
  public:
    CDeviceUdp(CMainLoop& mainloop);

    void Sync();

  private:
    bool SetupDevice();
    bool WriteOutput();
    void CloseDevice();

    bool OpenSocket();
    void Send(const std::vector<uint8_t>& values);

    CSignalTimer m_timer;
    int          m_sock;
    int64_t      m_nexttry;   //when to look for the address again
    int64_t      m_lasterror;
    bool         m_errorgiven;
};

#endif //CDEVICEUDP
