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

#ifndef CFRAMEGRABBER
#define CFRAMEGRABBER

#include "Util/Inclstdint.h"

#include <iostream>
#include <fstream>
#include <sstream>
#include <stdio.h>
#include <stdlib.h>
#include <vector>

#include "Util/Bitmap.h"
#include "Util/HdrColor.h"
#include "Util/TimeUtils.h"
#include "Util/Lock.h"
#include "Util/Log.h"
#include "Grabber/Grabber.h"
#include "Grabber/VideoDevice.h"

class CGuiServer; //Forward declaration

class CFrameGrabber
{
	public:
                CFrameGrabber(CGrabber* grabber);
                ~CFrameGrabber();

                void		Setup();
                bool            grabFrame(CBitmap* bitmap);
                bool            CheckRes(CBitmap* bitmap);
                
                void            sendBlank(CBitmap* bitmap);
                void            updateInfo(CBitmap* bitmap, CGuiServer& g_guiserver);


                int             m_old_3d_mode;

                bool            m_noVideo;
                bool            m_errorGiven;
                bool            m_lostGiven;
                bool            m_stateBlank;

                int64_t         m_lastframe;                    // time of the last good picture
                long double     m_lastupdate;
                long double     m_lastmeasurement;
                long double     m_measurements;
                int             m_nrmeasurements;
                long double     m_fps;     
                int64_t         m_grabtime;                     // time the pictures needed, sum of m_grabs pictures
                int64_t         m_slowest;
                int             m_grabs;
                int64_t         m_speedstart;
                int64_t         m_speedtime;                    // until the next line in the log

                CTimer          m_timer;                                   // our timer
                std::string     m_error;                        // latest error

                CGrabber*       m_grabber;                      // Handler

	private:
                bool            isStopped();
                void            ResetSpeed();
                void            LogSpeed(int64_t needed, int xres, int yres);
                bool            runGrab(int size);
                bool            readGrab(int size, int& xres, int& yres);
                bool            readPicture(int& xres, int& yres);

                std::vector<unsigned char> m_buffer;            // output of grab
                std::vector<unsigned char> m_rgb;
                CHdrColor       m_hdrcolor;
                CVideoDevice    m_device;
                bool            m_isdirect;                     // the last picture is from the video device
                int             m_devicefails;                  // only the grab program had a picture
                int64_t         m_devicepause;                  // the video device is not used before this time

};

#endif //CFRAMEGRABBER