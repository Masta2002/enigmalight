/*
 * EnigmaLight (c) 2014 Speedy1985, Oktay Oeztueter (Based on Boblight from Bob Loosen)
 * parts of this code were taken from
 *
 * - aiograb    (http://schwerkraft.elitedvb.net/projects/aio-grab/)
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
 
#include <stdio.h>
#include <stdlib.h>

#include <math.h>       /* log10 */
#include <string.h>

#include "Util/Misc.h"
#include "Util/Lock.h"
#include "Util/Log.h"
#include "Util/TimeUtils.h"

#include "GuiServer/GuiServer.h"

using namespace std;
extern volatile bool g_stop;

CGuiClient::CGuiClient()
{
}

CGuiServer::CGuiServer(CEnigmaLight* g_enigmalight) : m_enigmalight(g_enigmalight)
{ 
  m_grabber = NULL;
  m_client  = NULL;
  m_mode = 0;
  m_nextmode = -1;
  m_pidnr = getpid();
  m_xres=m_yres = 0;
  m_fps = 0.0;
  m_clientconnected = false;
  m_connectedport = 0;
  m_color = 0;
  m_brightness = 0;
  m_faderspeed = 100;

  //Set socket address and port
  SetInterface("127.0.0.1",6767);

  m_enigmalight->SetFader(&m_fader);
}

//Socket connection for GUI // Mainloop
void CGuiServer::Process()
{
  //
  // Loop
  //
  int64_t nextopen = 0;
  while(!m_stop)
  {
    CheckFader();

    if (!m_socket.IsOpen() && GetTimeUs() >= nextopen)
    {
      if (nextopen == 0)
        Log("Opening listening socket for Enigma2 GUI on %s:%i", m_address.empty() ? "*" : m_address.c_str(), m_port);
      if (!m_socket.Open(m_address, m_port, 1000000))
      {
        //only the first error, the GUI waits for this socket so it is tried often
        if (nextopen == 0)
          LogError("%s", m_socket.GetError().c_str());
        m_socket.Close();
        nextopen = GetTimeUs() + 1000000;
      }
    }

    //see if there's a socket we can read from
    vector<int> sockets;
    GetReadableFd(sockets);

    for (vector<int>::iterator it = sockets.begin(); it != sockets.end(); ++it)
    {
      int sock = *it;
      if (sock == m_socket.GetSock()) //we can read from the listening socket
      {
        CGuiClient* client = new CGuiClient;
        int returnv = m_socket.Accept(client->m_socket);
        if (returnv == SUCCESS)
        {
          Log("GuiClient %s:%i connected successful.", client->m_socket.GetAddress().c_str(), client->m_socket.GetPort());
          AddClient(client);
        }
        else
        {
          delete client;
          Log("%s", m_socket.GetError().c_str());
        }
      }
      else
      {
        //get the client the sock fd belongs to
        CGuiClient* client = GetClientFromSock(sock);
        if (client == NULL) //guess it belongs to nobody
                continue;

        //try to read data from the client
        CTcpData data;
        int returnv = client->m_socket.Read(data);
        if (returnv == FAIL)
        { //socket broke probably
          Log("%s", client->m_socket.GetError().c_str());
          RemoveClient(client);
          continue;
        }

        char* sth_data;
        int sth_size;

        sth_data=data.GetData();
        sth_size=data.GetSize();

        if( sth_size < 0 ) 
          continue;

        //add data to the messagequeue
        client->m_messagequeue.AddData(sth_data, sth_size);

        //check messages from the messaqueue and parse them, if it fails remove the client
        if (!HandleMessages(client))
          RemoveClient(client);
      }
    }
  }  
} // end process

void CGuiServer::Cleanup()
{
  //kick off all clients
  Log("Removing clients");
  CLock lock(m_mutex);
  while (m_clients.size())
  {
    RemoveClient(m_clients.front());
  }
  lock.Leave();

  Log("Closing listening socket");
  m_socket.Close();
}

//called by the server handler
void CGuiServer::AddClient(CGuiClient* client)
{
  CLock lock(m_mutex);
    
  if (m_clients.size() >= 10) //maximum number of clients reached
  {
    LogError("Number of clients reached maximum %i", FD_SETSIZE);
    CTcpData data;
    data.SetData("full\n");
    client->m_socket.Write(data);
    delete client;
    return;
  }

  m_clients.push_back(client);
}

#define WAITTIME 100000
//does select on all the client sockets, with a timeout of 10 seconds
void CGuiServer::GetReadableFd(vector<int>& sockets)
{
  CLock lock(m_mutex);

  //no clients so we just sleep
  if (m_clients.size() == 0 && !m_socket.IsOpen())
  {
    lock.Leave();
    USleep(WAITTIME, &m_stop);
    return;
  }

  //store all the client sockets
  vector<int> waitsockets;
  if (m_socket.IsOpen())
    waitsockets.push_back(m_socket.GetSock());
  for (int i = 0; i < m_clients.size(); ++i)
    waitsockets.push_back(m_clients[i]->m_socket.GetSock());

  lock.Leave();

  int highestsock = -1;
  fd_set rsocks;

  FD_ZERO(&rsocks);
  for (int i = 0; i < waitsockets.size(); ++i)
  {
    FD_SET(waitsockets[i], &rsocks);
    if (waitsockets[i] > highestsock)
      highestsock = waitsockets[i];
  }

  struct timeval tv;
  tv.tv_sec = WAITTIME / 1000000;
  tv.tv_usec = (WAITTIME % 1000000);

  int returnv = select(highestsock + 1, &rsocks, NULL, NULL, &tv);

  if (returnv == 0) //select timed out
  {
    return;
  }
  else if (returnv == -1) //select had an error
  {
    return;
  }

  //return all sockets that can be read
  for (int i = 0; i < waitsockets.size(); ++i)
  {
    if (FD_ISSET(waitsockets[i], &rsocks))
      sockets.push_back(waitsockets[i]);
  }
}


//gets a client from a socket fd
CGuiClient* CGuiServer::GetClientFromSock(int sock)
{
  CLock lock(m_mutex);
  for (int i = 0; i < m_clients.size(); ++i)
  {
    if (m_clients[i]->m_socket.GetSock() == sock)
      return m_clients[i];
  }
  return NULL;
}

//removes a client based on socket
void CGuiServer::RemoveClient(int sock)
{
  CLock lock(m_mutex);
  for (int i = 0; i < m_clients.size(); ++i)
  {
    if (m_clients[i]->m_socket.GetSock() == sock)
    {
      Log("Removing %s:%i",
          m_clients[i]->m_socket.GetAddress().c_str(), m_clients[i]->m_socket.GetPort());
      delete m_clients[i];
      m_clients.erase(m_clients.begin() + i);

      return;
    }
  }
}

//removes a client based on pointer
void CGuiServer::RemoveClient(CGuiClient* client)
{
  CLock lock(m_mutex);
  for (int i = 0; i < m_clients.size(); ++i)
  {
    if (m_clients[i] == client)
    {
      //Log("removing %s:%i",m_clients[i]->m_socket.GetAddress().c_str(), m_clients[i]->m_socket.GetPort());
      delete m_clients[i];
      m_clients.erase(m_clients.begin() + i);

      return;
    }
  }
}

//handles client messages
bool CGuiServer::HandleMessages(CGuiClient* client)
{
  if (client->m_messagequeue.GetRemainingDataSize() > MAXDATA) //client sent too much data
  {
    LogError("%s:%i sent too much data",
        client->m_socket.GetAddress().c_str(), client->m_socket.GetPort());
    return false;
  }

  //loop until there are no more messages
  while (client->m_messagequeue.GetNrMessages() > 0)
  {
    CMessage message = client->m_messagequeue.GetMessage();
    if (!ParseMessage(client, message))
      return false;
  }
  return true;
}

//parses client messages
bool CGuiServer::ParseMessage(CGuiClient* client, CMessage& message)
{

  //the names are compared at fixed places, so a message that is too short must not end before them
  message.message.append(32, '\0');
  const char *messageString = message.message.c_str();

  //Log("ParseMessage->%s", messageString);

  if (messageString[0] == 'g')
  {
    // get
    messageString = messageString + 4;
    return ParseGet(client, messageString, message);
  }
  else if (messageString[0] == 's')
  {
    // set
    messageString = messageString + 4;
    return ParseSet(client, messageString, message);
  }
  else if (messageString[0] == 'p' && messageString[3] == 'g') //ping
  {
    // ping
    return SendPing(client);
  }
  else
  {
    LogError("%s:%i Message (%s) unknown, ignored",
        client->m_socket.GetAddress().c_str(), client->m_socket.GetPort(), messageString);
    
    return true;
  }

  return true;
}

bool CGuiServer::ParseGet(CGuiClient* client, const char *message, CMessage& messageOrg)
{
  //Log("ParseGet->%s", message);
  CTcpData data;  

  if (message[0] == 'p' && message[3] == 'n') //pidnr
  {
    data.SetData(ToString(m_pidnr));
  }
  else if (message[0] == 'f' && message[1] == 'p') //fps
  {
    char fps[16];
    snprintf(fps, sizeof(fps), "%2.1f", m_fps);
    data.SetData(fps);//Get fps
  }
  else if (message[0] == 'r' && message[1] == 'e') //res
  {
    char res[48];
    snprintf(res, sizeof(res), "%dx%d", m_xres, m_yres);
    data.SetData(res);//resolution
  }
  else if (message[0] == 'e' && message[1] == 'r') //error
  {
    CLock lock(m_mutex);
    string names;
    for (set<string>::iterator it = m_errors.begin(); it != m_errors.end(); ++it)
      names += (names.empty() ? "" : ", ") + *it;
    data.SetData(names.empty() ? "-" : names);
  }
  else if (message[0] == 'c' && message[9] == 'p') //client port
  {
    data.SetData(ToString(m_connectedport));//client port
  }
  else if (message[0] == 'c' && message[9] == 'a') //client address
  {
    data.SetData(ToString(m_connectedaddress));//client address
  }
  else if (message[0] == 'c' && message[6] == 'c') //client connected
  {
    data.SetData(ToString(m_clientconnected));
  }
  else if (message[0] == 'm' && message[1] == 'o') //mode
  {
    data.SetData(ToString(m_mode));//mode
  }
  else
  {
    //Log("Message:%s---", message);
    LogError("%s:%i Message (%s) unknown, ignored",
        client->m_socket.GetAddress().c_str(), client->m_socket.GetPort(), message);
    
    return true;
  }

  if (client->m_socket.Write(data) != SUCCESS)
  {
    Log("%s", client->m_socket.GetError().c_str());
    return false;
  }

  return true;
  
}

bool CGuiServer::SendPing(CGuiClient* client)
{
  CTcpData data;
  data.SetData("ping");

  if (client->m_socket.Write(data) != SUCCESS)
  {
    Log("%s", client->m_socket.GetError().c_str());
    return false;
  }
  return true;
}

//a device or the other daemon does not work at the moment, the GUI shows it
void CGuiServer::SetError(std::string name, bool failed)
{
  CLock lock(m_mutex);
  if (failed)
    m_errors.insert(name);
  else
    m_errors.erase(name);
}

//called by the main loop when it has a new client and a new grabber or none, they get the settings the GUI sent before
void CGuiServer::SetHandlers(CClient* client, CGrabber* grabber)
{
  CLock lock(m_handlermutex);
  m_client  = client;
  m_grabber = grabber;
  for (map<string, string>::iterator it = m_settings.begin(); it != m_settings.end(); ++it)
    SetOption(it->first, it->second);
}

//the client and the grabber are only deleted after this
void CGuiServer::RemoveHandlers()
{
  CLock lock(m_handlermutex);
  m_client  = NULL;
  m_grabber = NULL;
}

#define MODE_SERVER 0
#define MODE_END    100

//switches the lights, without lights they are faded out first
void CGuiServer::SetMode(int mode)
{
  bool lights    = mode != MODE_SERVER && mode != MODE_END;
  bool hadlights = m_mode != MODE_SERVER && m_mode != MODE_END;

  if (lights)
  {
    m_nextmode = -1;
    m_fader.On(!hadlights);
  }
  else if (hadlights)
  {
    m_nextmode = mode;
    m_fader.Off();
    CheckFader();
    return;
  }
  m_mode = mode;
}

void CGuiServer::CheckFader()
{
  if (m_nextmode == -1 || !m_fader.IsDark())
    return;

  m_mode = m_nextmode;
  m_nextmode = -1;
  if (m_mode == MODE_SERVER)
    m_fader.Reset(1000000); //the devices have to see that it is dark
}

static bool ToBool(const std::string& value)
{
  bool b = false;
  istringstream(value) >> std::boolalpha >> b;
  return b;
}

//sets one option, returns false if there is no such option or the value is wrong
bool CGuiServer::SetOption(const std::string& name, const std::string& value)
{
  if (name == "3dmode")
  {
    if (m_grabber != NULL)
      m_grabber->Set3DMode(atoi(value.c_str()));
  }
  else if (name == "cluster")
  {
    if (m_grabber != NULL)
      m_grabber->SetCluster(atoi(value.c_str()));
  }
  else if (name == "hdr")
  {
    if (m_grabber != NULL)
      m_grabber->SetHdr(atoi(value.c_str()));
  }
  else if (name == "delay")
  {
    if (m_grabber != NULL)
      m_grabber->SetDelay(Clamp(atoi(value.c_str()), 0, 100));
  }
  else if (name == "blackbar_h")
  {
    if (m_grabber != NULL)
      m_grabber->SetBlackbar_h(ToBool(value));
  }
  else if (name == "blackbar_v")
  {
    if (m_grabber != NULL)
      m_grabber->SetBlackbar_v(ToBool(value));
  }
  else if (name == "blackbar_f")
  {
    if (m_grabber != NULL)
      m_grabber->SetBlackbar_f(Clamp(atoi(value.c_str()), 1, 1000));
  }
  else if (name == "size")
  {
    if (m_grabber != NULL)
      m_grabber->SetSize(Clamp(atoi(value.c_str()), 32, 512));
  }
  else if (name == "source")
  {
    if (m_grabber != NULL)
      m_grabber->SetSource(atoi(value.c_str()));
  }
  else if (name == "interval")
  {
    if (m_grabber != NULL)
      m_grabber->SetInterval(atof(value.c_str()));
  }
  else if (name == "color_sequence")
  {
    m_enigmalight->SetColorSequence(atoi(value.c_str()));
  }
  else if (name == "speed" && m_enigmalight->m_local)
  {
    if (m_client != NULL)
      for (int i = 0; i < m_client->m_lights.size(); ++i)
        m_client->m_lights[i].SetSpeed(strtof(value.c_str(), NULL));
  }
  else if (name == "adjust")
  {
    //red, green, blue and if they are used
    int  adjust[3];
    istringstream stream(value);
    if (!(stream >> adjust[0] >> adjust[1] >> adjust[2]))
      return false;
    m_enigmalight->SetAdjust(adjust);
  }
  else
  {
    return m_enigmalight->SetOption(-1, (name + " " + value).c_str()) != 0;
  }
  return true;
}

bool CGuiServer::ParseSet(CGuiClient* client, const char *message, CMessage& messageOrg)
{
  string value = message;
  string name;

  if (!GetWord(value, name))
    return true;
  value.erase(0, value.find_first_not_of(" \t"));

  //the GUI sends all values again at every start, only the changes are interesting
  map<string, string>::iterator logged = m_logged.find(name);
  if (logged == m_logged.end())
    Log("%s: %s", name.c_str(), value.c_str());
  else if (logged->second != value)
    Log("%s: %s -> %s", name.c_str(), logged->second.c_str(), value.c_str());
  m_logged[name] = value;

  if (name == "mode")
    return ParseSetMode(client, value.c_str());

  if (name == "moodlamp_brightness")
  {
    SetFaderBrightness(Clamp(atoi(value.c_str()), 0, 255));
  }
  else if (name == "moodlamp_speed")
  {
    m_faderspeed = Clamp(atoi(value.c_str()), 0, 1000);
  }
  else if (name == "fade")
  {
    m_fader.SetTime(Clamp(atoi(value.c_str()), 0, 10000));
  }
  else if (name == "dim")
  {
    m_fader.SetBrightness(Clamp(atoi(value.c_str()), 1, 100) / 100.0f);
  }
  else if (name == "static_color")
  {
    int color;
    if (HexStrToInt(value, color))
      SetColor(color);
  }
  else
  {
    CLock lock(m_handlermutex);
    if (SetOption(name, value))
      m_settings[name] = value;
    else
      LogError("%s:%i Message (%s) ignored", client->m_socket.GetAddress().c_str(), client->m_socket.GetPort(), message);
  }
  return true;
}

bool CGuiServer::ParseSetMode(CGuiClient* client, const char *message)
{

  if (m_mode == 100) //the program already ends
    return true;

  if (message[0] == '0') // Mode
  {
    SetMode(0); //Run server
  }
  else if (message[0] == '1') // Mode
  {
    SetMode(1); //Static
  }
  else if (message[0] == '2') // Mode
  {
    SetMode(2); //Dynamic
  }
  else if (message[0] == '3') // Mode
  {
    SetMode(3); //Test RGB
  }
  else if (message[0] == '4') // Mode
  {
     SetMode(4); //Fader
  }
  else if (message[0] == '5') // Mode
  {
     SetMode(5); //Rainbow
  }
  else if (message[0] == '9') // Mode
  {
     SetMode(100); //Stop all
  }
  else if (message[0] == 's')
  {
    SetMode(100);
  }
  else
  {
    LogError("%s:%i Message ignored, Mode not supported. ",client->m_socket.GetAddress().c_str(), client->m_socket.GetPort());    
    return true;
  }
  return true;
}