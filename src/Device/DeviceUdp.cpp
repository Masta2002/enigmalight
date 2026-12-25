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
#include <netdb.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <unistd.h>

#include "Device/DeviceUdp.h"
#include "Device/UdpPackets.h"
#include "Util/Log.h"
#include "Util/Misc.h"
#include "Util/TimeUtils.h"

#define WLEDTIMEOUT 2          //seconds
#define RETRYTIME   10000000LL //microseconds

using namespace std;

CDeviceUdp::CDeviceUdp(CMainLoop& mainloop) : CDevice(mainloop), m_timer(&m_stop)
{
  m_sock       = -1;
  m_nexttry    = 0;
  m_lasterror  = 0;
  m_errorgiven = false;
}

void CDeviceUdp::Sync()
{
  if (m_allowsync)
    m_timer.Signal();
}

bool CDeviceUdp::SetupDevice()
{
  m_timer.SetInterval(m_interval);
  if (m_delayafteropen > 0)
    USleep(m_delayafteropen, &m_stop);

  //the lights may be switched on later, so a missing address is not an error here
  OpenSocket();
  return true;
}

//output is host or host:port
bool CDeviceUdp::OpenSocket()
{
  m_nexttry = GetTimeUs() + RETRYTIME;

  string host = m_output;
  host.erase(host.find_last_not_of(" \t\r") + 1);
  string port = m_type == WLED ? "21324" : "19446";
  size_t pos = host.find(':');
  if (pos != string::npos)
  {
    port = host.substr(pos + 1);
    host = host.substr(0, pos);
  }

  addrinfo hints;
  memset(&hints, 0, sizeof(hints));
  hints.ai_family   = AF_INET;
  hints.ai_socktype = SOCK_DGRAM;
  addrinfo* address = NULL;
  int returnv = getaddrinfo(host.c_str(), port.c_str(), &hints, &address);
  if (returnv != 0)
  {
    if (!m_errorgiven)
      LogError("%s: %s: %s", m_name.c_str(), m_output.c_str(), gai_strerror(returnv));
    m_errorgiven = true;
    return false;
  }

  m_sock = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
  if (m_sock != -1 && connect(m_sock, address->ai_addr, address->ai_addrlen) == -1)
  {
    close(m_sock);
    m_sock = -1;
  }
  if (m_sock == -1 && !m_errorgiven)
  {
    LogError("%s: %s: %s", m_name.c_str(), m_output.c_str(), GetErrno().c_str());
    m_errorgiven = true;
  }
  freeaddrinfo(address);
  return m_sock != -1;
}

void CDeviceUdp::Send(const vector<uint8_t>& values)
{
  if (m_sock == -1 && (GetTimeUs() < m_nexttry || !OpenSocket()))
    return;

  vector<vector<uint8_t> > packets;
  if (m_type == WLED)
    BuildWledPackets(values, WLEDTIMEOUT, packets);
  else
    packets.push_back(values);

  int64_t now = GetTimeUs();
  int     error = 0;
  for (size_t i = 0; i < packets.size(); i++)
  {
    //a refused connection is the answer to the packet before, this one was not sent yet
    ssize_t sent = -1;
    for (int j = 0; j < 2 && sent == -1; j++)
    {
      sent = send(m_sock, &packets[i][0], packets[i].size(), MSG_DONTWAIT | MSG_NOSIGNAL);
      if (sent == -1)
        error = errno;
      if (sent == -1 && errno != ECONNREFUSED)
        break;
    }
  }

  //only one message until it works again, the lights may just be switched off
  if (error != 0 && error != EAGAIN)
  {
    if (!m_errorgiven)
      LogError("%s: %s: %s", m_name.c_str(), m_output.c_str(), GetErrno(error).c_str());
    m_errorgiven = true;
    m_lasterror  = now;

    //the address of the lights or of this receiver may have changed
    if (now >= m_nexttry)
    {
      close(m_sock);
      m_sock = -1;
      OpenSocket();
    }
  }
  else if (m_errorgiven && now - m_lasterror > RETRYTIME)
  {
    Log("%s: %s: sending again", m_name.c_str(), m_output.c_str());
    m_errorgiven = false;
  }
}

bool CDeviceUdp::WriteOutput()
{
  //get the channel values from the clienshandler
  int64_t now = GetTimeUs();
  m_mainloop.FillChannels(m_channels, now, this);

  vector<uint8_t> values(m_channels.size());
  for (size_t i = 0; i < m_channels.size(); i++)
    values[i] = Clamp(Round32(m_channels[i].GetValue(now) * 255.0f), 0, 255);
  Send(values);

  m_timer.Wait(); //wait for the timer to signal us
  return true;    //a problem in the network must not stop the other devices
}

void CDeviceUdp::CloseDevice()
{
  if (m_sock == -1)
    return;

  //lights off
  Send(vector<uint8_t>(m_channels.size(), 0));
  close(m_sock);
  m_sock = -1;
}
