#ifndef CENIGMALIGHT
#define CENIGMALIGHT

#include <deque>
#include <string>
#include <vector>

#include "Util/Fader.h"
#include "Util/TcpSocket.h"
#include "Util/MessageQueue.h"
#include "Util/Mutex.h"

#include "Lights/Light.h"

class CClient;
class CMainLoop;

class CLightOption
{
    public:
        CLightOption();

        std::string                 SetOption(const char* option, bool& send);
        std::string                 GetOption(const char* option, std::string& output);

        void                        SetScanRange(int width, int height);
        void                        SetVscanDepth(int depth);
        void                        SetHscanDepth(int depth);
 
        void                        AddPixel(int* rgb);
        void                        SetColorSequence(int color_sequence)  { m_color_sequence = color_sequence; }
        
        std::string                 m_name;
        std::string                 m_pos;
        float                       m_speed;
        float                       m_autospeed;
        float                       m_singlechange;

        bool                        m_interpolation;
        bool                        m_use;

        float                       m_value;
        float                       m_valuerange[2];
        float                       m_saturation;
        float                       m_satrange[2];
        int                         m_threshold;
        float                       m_gamma;
        float                       m_gammacurve[256];
        int                         m_color_sequence;

        float                       m_rgb[3];
        int                         m_rgbcount;
        float                       m_prevrgb[3];
        void                        GetRGB(float* rgb);
        void                        Reset();

        float                       m_hscan[2];
        float                       m_vscan[2];
        float                       m_hscan_orginal[2];
        float                       m_vscan_orginal[2];

        int                         m_width;
        int                         m_height;
        int                         m_hscanscaled[2];
        int                         m_vscanscaled[2];
};

class CEnigmaLight
{
    public:
        CEnigmaLight();            
        
        std::deque<std::vector<unsigned char> > m_delayed; //last pictures for the delay

        void                        SetLocal        (bool local)    { m_local = local; }
        void                        SetFader        (CFader* fader) { m_fader = fader; }
        int                         Connect(const char* address, int port, int usectimeout);
        const char*                 GetError()                      { return m_error.c_str(); }

        int                         GetNrLights()                   { return m_lights.size(); }
        const char*                 GetLightName    (int lightnr);
        int                         SetAdjust       (int *adjust);
        
        void                        SetVscanDepth   (int depth);
        void                        SetHscanDepth   (int depth);
        
        int                         SetPriority     (int priority);
        void                        SetScanRange    (int width,   int height);

        int                         AddPixel(int lightnr, int* rgb);
        
        void                        ProcessImage(unsigned char* image, int xsize, int ysize, unsigned char delay);
        void                        SetColorSequence(int color_sequence);

        int                         SendRGB(int sync, int* outputused, CClient* client, int cluster_leds);
        int                         Ping(int* outputused, bool send);

        int                         GetNrOptions();
        const char*                 GetOptionDescription(int option);
        int                         SetOption(int lightnr, const char* option);
        int                         GetOption(int lightnr, const char* option, const char** output);
        
        bool                        CheckLightExists(int lightnr, bool printerror = true);
        
        int                         m_color_sequence;
        bool                        m_local; //this bool is true when grabber is used as local.
        std::vector<CLightOption>   m_lights;
        std::vector<CLight>         c_lights;
        
        std::vector<std::string>    m_options;
        std::string                 m_lastoption; //place to store the last option retrieved by GetOption

        CFader*                     m_fader; //brightness of all lights together
        CMainLoop*                  m_mainloop;
        bool                        InitLocal(std::vector<CLight>& lights, CMainLoop& mainloop);       

    private:
        CTcpClientSocket            m_socket;

        std::string                 m_address;
        int                         m_port;
        std::string                 m_error;
        CMessageQueue               m_messagequeue;
        CMutex                      m_mutex; //for the socket and for changes of the number of lights
        int                         m_usectimeout;

        bool                        ReadDataToQueue();
        bool                        WriteDataToSocket(std::string strdata);
        bool                        ParseWord(CMessage& message, std::string wordtocmp);
        bool                        ParseLights(CMessage& message);        
        
};

#endif //CEnigmaLight