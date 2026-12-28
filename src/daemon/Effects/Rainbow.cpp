#include <math.h>
#include "Effects/Rainbow.h"

using namespace std;


CRainbow::CRainbow(CEffect* effect, CEnigmaLight* enigmalight)
{
      m_enigmalight = enigmalight;
      m_effect = effect;
}

bool CRainbow::Run()
{
    Log("Rainbow");

    static const int rgb[7][3] = {{0xFF, 0, 0}, {0xFF, 0x80, 0}, {0xFF, 0xFF,  0}, {0, 0xFF, 0}, {0, 0, 0xFF}, {0x4B, 0, 0x82}, {0xEE, 0x82, 0xEE}};
    const int interval = 50; //msecs
    float offset = 0.0; //0 to 7, how far the rainbow has moved

    while(!m_effect->e_stop && m_effect->GetMode() == 5)
    {
        int   numPix = m_enigmalight->GetNrLights();
        int   speed  = m_effect->m_guiserver.m_faderspeed;
        float bright = m_effect->m_guiserver.m_brightness / 255.0f;

        //with a speed of 100 percent one round takes a minute, 0 stands still
        offset = speed > 0 ? fmodf(offset + 7.0f * interval / 60000.0f * speed / 100.0f, 7.0f) : 0.0f;

        for(int i = 0; i < numPix; i++)
        {
            int   light = 7 * (numPix - 1 - i);
            float pos   = speed > 0 ? (float)light / numPix + offset : light / numPix;
            int   color = (int)pos;
            float part  = pos - color; //of the next color
            int   mixed[3];

            for(int c = 0; c < 3; c++)
                mixed[c] = lround((rgb[color % 7][c] * (1.0f - part) + rgb[(color + 1) % 7][c] * part) * bright);

            m_enigmalight->AddPixel( i, mixed);
        }

        m_effect->SendRGB();

        m_effect->Wait(interval, 5);
    }
    return true;
}

