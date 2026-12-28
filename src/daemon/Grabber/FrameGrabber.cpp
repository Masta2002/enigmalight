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
 //

// General includes
#include <iostream>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/wait.h>
#include <unistd.h>

// Util includes
#include "Util/Inclstdint.h"
#include "Util/Misc.h"
#include "Util/TimeUtils.h"
#include "Util/Lock.h"
#include "Util/Log.h"

// Grabber includes
#include "Grabber/BmpReader.h"
#include "Grabber/FrameGrabber.h"
#include "GuiServer/GuiServer.h"

using namespace std;

//a picture of this size is enough, one pixel is less than one percent of the TV
#define GRABSIZE     128

//how long the last picture is kept when grab fails or needs longer
#define GRABTIMEOUT  5000000LL

//the speed is written to the log once, after this number of pictures
#define SPEEDPICTURES 100

CFrameGrabber::CFrameGrabber(CGrabber* grabber) : m_grabber(grabber)
{
	m_old_3d_mode = 0;
	m_noVideo     = true;
	m_errorGiven  = false;
	m_stateBlank  = false;
	m_lastframe   = 0;
	m_grabtime    = 0;
	m_grabs       = 0;
}

CFrameGrabber::~CFrameGrabber() {}

void CFrameGrabber::Setup()
{
	if(m_grabber->m_3d_mode != 1)
		Log("3D mode: %i",m_grabber->m_3d_mode);
	if (m_grabber->m_debug)
		Log("Debug mode: enabled");

	m_errorGiven = false;
	m_fps        = 0;

	//Set fps counters, updateInfo() uses them in every mode
	m_lastupdate      = GetTimeSec<long double>();
	m_lastmeasurement = m_lastupdate;
	m_measurements    = 0.0;
	m_nrmeasurements  = 0;
	m_lastframe       = GetTimeUs();
}

bool CFrameGrabber::isStopped()
{
	return m_grabber->m_stop || m_grabber->stopLoop || m_grabber->m_guiserver.GetMode() != 2;
}

//starts grab and reads its output into m_buffer
bool CFrameGrabber::runGrab()
{
	int outpipe[2];
	if (pipe2(outpipe, O_CLOEXEC) == -1)
	{
		LogError("pipe() %s", GetErrno().c_str());
		return false;
	}

	char size[16];
	snprintf(size, sizeof(size), "%i", GRABSIZE);

	pid_t pid = fork();
	if (pid == -1)
	{
		LogError("fork() %s", GetErrno().c_str());
		close(outpipe[0]);
		close(outpipe[1]);
		return false;
	}
	if (pid == 0)
	{
		//child, only async-signal-safe functions are allowed here
		int null = open("/dev/null", O_WRONLY);
		if (null != -1)
			dup2(null, STDERR_FILENO);
		dup2(outpipe[1], STDOUT_FILENO);
		execl("/usr/bin/grab", "grab", "-v", "-s", "-r", size, (char *)0);
		_exit(127);
	}

	close(outpipe[1]);
	m_buffer.clear();

	int64_t end = GetTimeUs() + GRABTIMEOUT;
	bool complete = false;
	while (!isStopped() && GetTimeUs() < end)
	{
		struct pollfd fd = { outpipe[0], POLLIN, 0 };
		int returnv = poll(&fd, 1, 200);
		if (returnv == 0 || (returnv == -1 && errno == EINTR))
			continue;
		if (returnv == -1)
			break;

		unsigned char chunk[16384];
		ssize_t nbytes = read(outpipe[0], chunk, sizeof(chunk));
		if (nbytes == -1 && errno == EINTR)
			continue;
		if (nbytes <= 0)
		{
			complete = nbytes == 0;
			break;
		}
		m_buffer.insert(m_buffer.end(), chunk, chunk + nbytes);
	}
	close(outpipe[0]);

	if (!complete)
		kill(pid, SIGKILL);
	int status = 0;
	while (waitpid(pid, &status, 0) == -1 && errno == EINTR);

	return complete && WIFEXITED(status) && WEXITSTATUS(status) == 0;
}

//Returns false if there is no new picture. m_noVideo is only set if that lasts longer, so the lights don't flicker
bool CFrameGrabber::grabFrame(CBitmap* bitmap)
{
	int xres, yres;
	int64_t start = GetTimeUs();
	if (runGrab() && ReadBmp(m_buffer.empty() ? NULL : &m_buffer[0], m_buffer.size(), GRABSIZE, m_rgb, xres, yres))
	{
		if (bitmap->GetXres() != xres || bitmap->GetYres() != yres)
			bitmap->SetData((unsigned char*)malloc(xres * yres * 4), xres, yres);
		m_hdrcolor.SetMode(m_grabber->m_hdr);
		m_hdrcolor.Convert(&m_rgb[0], (size_t)xres * yres);
		memcpy(bitmap->m_data, &m_rgb[0], m_rgb.size());
		m_lastframe = GetTimeUs();
		m_noVideo   = false;
		if (m_grabs < SPEEDPICTURES)
		{
			m_grabtime += m_lastframe - start;
			if (++m_grabs == SPEEDPICTURES)
				Log("Speed: %.1Lf FPS, grab needs %i ms", m_fps, (int)(m_grabtime / SPEEDPICTURES / 1000));
		}
		return true;
	}

	if (!isStopped())
	{
		if (!m_errorGiven)
			LogError("grab: no picture (%zu bytes)", m_buffer.size());
		m_errorGiven = true;
		USleep(200000LL, &m_grabber->m_stop);
	}
	m_noVideo = GetTimeUs() - m_lastframe > GRABTIMEOUT;
	return false;
}

void CFrameGrabber::sendBlank(CBitmap* bitmap)
{
	m_stateBlank = true;

	//a small black picture, the scan range is set again with the next real one
	int xres = 16, yres = 9;
	bitmap->SetData((unsigned char*)malloc(xres * yres * 4), xres, yres);
	bitmap->SetXresOld(0);
	bitmap->SetYresOld(0);
	m_grabber->SetScanRange(xres, yres);

	m_grabber->m_enigmalight->ProcessImage(&bitmap->m_data[0], xres, yres, 0);
	m_grabber->SendRGB();

	Log("Nothing to grab, Lights off");
}

//Returns true if there is no video
bool CFrameGrabber::CheckRes(CBitmap* bitmap)
{
	if (m_noVideo)
	{
		if (!m_stateBlank)
			sendBlank(bitmap);
		return true;
	}
	m_stateBlank = false;
	m_errorGiven = false;

	int xres = bitmap->GetXres();
	int yres = bitmap->GetYres();
	if (m_old_3d_mode != m_grabber->m_3d_mode || bitmap->GetXresOld() != xres || bitmap->GetYresOld() != yres)
	{
		bitmap->SetXresOld(xres);
		bitmap->SetYresOld(yres);
		m_old_3d_mode = m_grabber->m_3d_mode;

		const char* mode = "";
		if (m_old_3d_mode == 2)
		{
			yres /= 2;
			mode = ", 3D Mode: TAB";
		}
		else if (m_old_3d_mode == 3)
		{
			xres /= 2;
			mode = ", 3D Mode: SBS";
		}
		m_grabber->SetScanRange(xres, yres);
		Log("Set Scanrange to %dx%d%s", xres, yres, mode);
	}

	return false;
}

void CFrameGrabber::updateInfo(CBitmap* bitmap, CGuiServer& g_guiserver)
{
	long double now = GetTimeSec<long double>(); 		// current timestamp
	m_measurements += now - m_lastmeasurement;			// diff between last time we were here
	m_nrmeasurements++;									// got another measurement
	m_lastmeasurement = now;							// save the timestamp
	
	if (now - m_lastupdate >= 1.0)						// if we've measured for one second, place fps on ouput.
	{
		m_lastupdate = now;

		if (m_nrmeasurements > 0) 
			m_fps = 1.0 / (m_measurements / m_nrmeasurements); // we need at least one measurement
		
		m_measurements = 0.0;
		m_nrmeasurements = 0;

		g_guiserver.SetInfo(m_fps,bitmap->GetXres(),bitmap->GetYres());
		
		if(m_grabber->m_debug)
		{
		    Log("DBG -> gFPS:%2.1Lf | Res:%dx%d",m_fps,bitmap->GetXres(),bitmap->GetYres());
		}
	}
}
