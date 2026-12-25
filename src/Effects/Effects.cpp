#include "Effects/Effects.h"
#include "Effects/Static.h"
#include "Effects/Moodlamp.h"
#include "Effects/RGBTest.h"
#include "Effects/Rainbow.h"
#include "Util/Misc.h"
#include "Util/TimeUtils.h"

using namespace std;

CEffect::CEffect(CMainLoop* g_mainloop, CGuiServer& g_guiserver, CEnigmaLight* g_enigmalight, CClient* g_client, volatile bool& stop) :m_enigmalight(g_enigmalight), m_mainloop(g_mainloop), m_guiserver(g_guiserver), m_client(g_client), e_stop(stop)
{
  m_failed = false;
}

int CEffect::GetMode()
{
  return m_failed ? -1 : m_guiserver.GetMode();
}

//sends the colors, an effect ends if the connection to the other daemon is lost
void CEffect::SendRGB()
{
  if (!m_enigmalight->SendRGB(1, NULL, m_client, 1))
  {
    LogError("%s", m_enigmalight->GetError());
    m_failed = true;
  }
}

//waits as long as the effect is used
void CEffect::Wait(int msecs, int mode)
{
  for (; msecs > 0 && !e_stop && GetMode() == mode; msecs -= 50)
    USleep(Min(msecs, 50) * 1000LL, &e_stop);
}

bool CEffect::Run()
{

  while(!e_stop && !m_failed && m_guiserver.GetMode() != 2 && m_guiserver.GetMode() != 0 && m_guiserver.GetMode() != 100)
  {
  	if(m_guiserver.GetMode() == 1)    		//Static mode
    {
      CStatic* i_static = new CStatic(this,m_enigmalight);

      i_static->Run();
         
      delete i_static;
    }
    else if(m_guiserver.GetMode() == 3)  	//Test RGB
    {            
      CRgbTest* i_test = new CRgbTest(this,m_enigmalight);
       
     	i_test->Run();
       
     	delete i_test;
    }
    else if(m_guiserver.GetMode() == 4) 	// Moodlamp
    {
      CMoodlamp* i_mood = new CMoodlamp(this,m_enigmalight);
       
     	i_mood->Run();
       
     	delete i_mood;
    }
    else if(m_guiserver.GetMode() == 5) 	//Rainbow
    {
      CRainbow* i_rain = new CRainbow(this,m_enigmalight);
       
     	i_rain->Run();
       
     	delete i_rain;	    
  	}
    else
    {
      USleep(100000, &e_stop);
    }
  }
  return true;
}
