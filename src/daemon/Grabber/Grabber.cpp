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
 
#include "Util/Inclstdint.h"
#include <iostream>
#include <fstream>
#include <sstream>

#include <stdio.h>
#include <stdlib.h>

#include "Util/Log.h"
#include "Util/Misc.h"
#include "Util/TimeUtils.h"

#include "Grabber/FrameGrabber.h"
#include "Grabber/VideoDevice.h"
#include "Effects/Effects.h"
#include "Util/BlackbarDetection.h"

using namespace std;

CGrabber::CGrabber(CGuiServer& g_guiserver, CEnigmaLight* g_enigmalight, CClient* g_client, volatile bool& stop, bool sync) : m_guiserver(g_guiserver), m_enigmalight(g_enigmalight), m_client(g_client), m_stop(stop), m_timer(&stop)
{   

	// Set defaults
	m_cluster       = 1;        // Default	
	m_debug         = false;    // Default
	m_grabinfo      = false;    // Default
	m_interval      = 0.1f;     // Default interval is 10ms		
	
	stopLoop		= false;
	m_3d_mode       = 1;        // Normal mode
	m_hdr           = 0;		// Normal colors
	m_delay         = 0;		// Video Delay	
	m_blackbar_h	= false;	//
	m_blackbar_v	= false;	//
	m_blackbar_f	= 10;
	m_picdump		= false;
	m_manadjust		= false;
	m_size			= 128;
	m_source		= SOURCE_AUTO;
}

CGrabber::~CGrabber()
{    
	
}

bool CGrabber::Setup()
{
	//Get number off lights    
    nrlights = m_enigmalight->GetNrLights();
    int channels = nrlights*3;
   
	// Clear errors
	m_error.clear();

	Log("Lights: %d, Cluster leds: %d as one led",nrlights,m_cluster);
	Log("Channels: %d",channels);
	Log("Interval: %.2f",m_interval);

	return true;
}

bool CGrabber::Run()
{
	//
    // Main loop
    //
    while(!m_stop && m_guiserver.GetMode() == 2 && !stopLoop)
	{
		//
	    // Write log and GuiInfo
	    //
    	Log("Mode -> Dynamic");

    	//
    	// New frameGrabber object
    	//
    	CFrameGrabber* m_framegrabber = new CFrameGrabber(this);	    	    	    		    

    	//
		// New bitmap object
		//
    	CBitmap* m_frameImage = new CBitmap((unsigned char*)malloc(2*2*4), 0, 0);

    	//
    	// Setup the frameGrabber
    	//
    	m_framegrabber->Setup();
    	m_enigmalight->m_delayed.clear(); // no pictures from the last time
    	
    	//
        // GrabLoop
        //
    	while(m_guiserver.GetMode() == 2 && !m_stop && !stopLoop)
    	{	 
    		//		    	
			// Get a RGB Frame from decoder
			//
    		if(!m_framegrabber->grabFrame(m_frameImage) && !m_framegrabber->m_noVideo)
    			continue;	// keep the last picture

    		//
    		// Check resolution on changes
    		//
			if(m_framegrabber->CheckRes(m_frameImage)) // set scanrange and check if frame is blank
				continue;
			//
			// Detect blackbars
			//
			ProcessBlackbars(m_frameImage);

			//
            // ProcessImage , get rgb pixels and at them info buffer
            //
            m_enigmalight->ProcessImage(&m_frameImage->m_data[0], m_frameImage->GetXres(), m_frameImage->GetYres(), m_delay);  //Filter               
			
			//
			// Save image to /tmp if enabled
			//
            if (m_picdump)
            	m_frameImage->SaveImage();
           	
           	//    
            // Add filters and send to leds.
            //
            SendRGB();

            //
    	    // Update fps and info for gui
    	    //
	        m_framegrabber->updateInfo(m_frameImage, m_guiserver);


	        //
	        // Wait for next loop (interval)                         
	        //
            m_timer.Wait();	  
    	}

    	//
    	// Delete objects
    	//
    	delete m_framegrabber;
    	delete m_frameImage;
    }  
    return true;
}

void CGrabber::SendRGB()
{
	// Only possible with another daemon in the network, the main loop connects again
	if (!m_enigmalight->SendRGB(1, NULL, m_client, m_cluster))
	{
		LogError("%s", m_enigmalight->GetError());
		stopLoop = true;
	}
}

void CGrabber::SetInterval(double interval)
{
	m_interval = Max(interval, 0.01);
	m_timer.SetInterval(Round64(m_interval * 1000000.0));
}

void CGrabber::SetScanRange(int width, int height)
{
	m_enigmalight->SetScanRange(width, height);

	// this also removed the depth of the blackbars
	m_blackbars.Reset();
}

void CGrabber::ProcessBlackbars(CBitmap* bitmap)
{
	if (m_blackbar_h) // top and bottom, depth is vertical
	{
		if (m_blackbars.UpdateHorizontal(bitmap, m_blackbar_f))
		{
			m_enigmalight->SetVscanDepth(m_blackbars.GetTop());
			Log("Blackbars top and bottom: %i of %i lines", m_blackbars.GetTop(), bitmap->GetYres());
		}
	}
	else if (m_blackbars.GetTop() != 0)
	{
		m_enigmalight->SetVscanDepth(0);
		m_blackbars.ResetHorizontal();
	}

	if (m_blackbar_v) // left and right, depth is horizontal
	{
		if (m_blackbars.UpdateVertical(bitmap, m_blackbar_f))
		{
			m_enigmalight->SetHscanDepth(m_blackbars.GetLeft());
			Log("Blackbars left and right: %i of %i lines", m_blackbars.GetLeft(), bitmap->GetXres());
		}
	}
	else if (m_blackbars.GetLeft() != 0)
	{
		m_enigmalight->SetHscanDepth(0);
		m_blackbars.ResetVertical();
	}
}
