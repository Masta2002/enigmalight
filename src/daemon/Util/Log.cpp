
#include <algorithm>
#include <cstdarg>
#include <cstdio>
#include <fstream>
#include <dirent.h>
#include <stdlib.h>
#include <string.h>
#include <iostream>
#include <string>
#include <sys/stat.h>
#include <time.h>
#include <sstream>
#include <vector>
#include <sys/time.h>

#include "Util/Log.h"
#include "Util/Mutex.h"
#include "Util/Lock.h"
#include "Util/Misc.h"

using namespace std;

bool logtostderr = true;
bool printlogtofile = true;

static CMutex   g_logmutex;
static ofstream g_logfile;
static string   g_logfilename;

//the log may be in the flash, it starts again when it gets too big
#define MAXLOGSIZE 2000000

static int g_logday = -1; //day of the last line

//returns hour:minutes:seconds.milliseconds, the first line of a day or file also gets a line with the date
string GetStrTime()
{
  struct timeval tv;
  struct tm      time;
  time_t         now;

  //get current time
  gettimeofday(&tv, NULL);
  now = tv.tv_sec; //seconds since EPOCH
  localtime_r(&now, &time); //convert to hours, minutes, seconds

  char buff[100];
  snprintf(buff, sizeof(buff), "%02i:%02i:%02i.%03i", time.tm_hour, time.tm_min, time.tm_sec, (int)(tv.tv_usec / 1000));

  if (time.tm_yday != g_logday)
  {
    char date[200];
    snprintf(date, sizeof(date), "%s === %04i-%02i-%02i ===\n", buff, time.tm_year + 1900, time.tm_mon + 1, time.tm_mday);
    g_logday = time.tm_yday;
    return string(date) + buff;
  }

  return buff;
}

//number of logs that are kept, with the new one. /tmp is in the memory
#define KEEPLOGS 5

//deletes the logs with the oldest changes
static void RemoveOldLogs(const string& directory, const string& name)
{
  vector<pair<time_t, string> > files;
  DIR* dir = opendir(directory.c_str());
  if (dir == NULL)
    return;
  while (struct dirent* entry = readdir(dir))
  {
    string path = directory + entry->d_name;
    struct stat info;
    if (strncmp(entry->d_name, (name + "_").c_str(), name.length() + 1) == 0 && stat(path.c_str(), &info) == 0)
      files.push_back(make_pair(info.st_mtime, path));
  }
  closedir(dir);

  sort(files.begin(), files.end());
  for (size_t i = 0; i + KEEPLOGS <= files.size(); i++)
    remove(files[i].second.c_str());
}

//name_version_date_time.log, the plugin sets the version
static string GetLogName(const string& name)
{
  time_t    now = time(NULL);
  struct tm time;
  localtime_r(&now, &time);
  char date[40];
  strftime(date, sizeof(date), "_%Y%m%d_%H%M%S.log", &time);

  const char* version = getenv("ELIGHT_VERSION");
  return name + (version && *version ? "_" + string(version) : "") + date;
}

bool InitLog(string name, ofstream& logfile)
{
  //the plugin sets the folder that is chosen in its settings
  const char* logpath = getenv("ELIGHT_LOGPATH");
  string directory = logpath && *logpath ? string(logpath) + "/" : "/tmp/enigmalight/";  // NOSONAR
  string fullpath = directory + GetLogName(name);

  //try to make the directory the log goes in
  if (mkdir(directory.c_str(), S_IRWXU | S_IRGRP | S_IXGRP | S_IROTH | S_IXOTH) == -1)
  {
    //if it already exists we're ok
    if (errno != EEXIST)
    {
      PrintError("unable to make directory " + directory + ":\n" + GetErrno());
      return false;
    }
  }

  RemoveOldLogs(directory, name);

  logfile.open(fullpath.c_str());
  if (logfile.fail())
  {
    PrintError("unable to open " + fullpath + ":\n" + GetErrno());
    return false;
  }

  g_logfilename = fullpath;
  Log("start of log %s", fullpath.c_str());

  return true;
}

//we only want the function name and the namespace, so we search for '(' and get the string before that
string PruneFunction(string function)
{
  size_t parenpos = function.find('(');
  size_t spacepos = function.rfind(' ', parenpos);

  if (parenpos == string::npos || spacepos == string::npos)
    return function;
  else
    return function.substr(spacepos + 1, parenpos - spacepos - 1);
}

void SetLogFile(std::string filename)
{
  CLock lock(g_logmutex);

  if (!g_logfile.is_open())
  {
    if (!InitLog(filename, g_logfile))
    {
      printlogtofile = false;
    }
  }
}

void PrintLog(const char* fmt, const char* function, int error, ...)
{
  string                logstr;
  string                funcstr;
  va_list               args;
  int                   nrspaces;

  static int            logbuffsize = 128; //size of the buffer
  static char*          logbuff = reinterpret_cast<char*>(malloc(logbuffsize)); //buffer for vsnprintf
  static vector<string> logstrings;      //we save any log lines here while the log isn't open

  CLock lock(g_logmutex);
  
  va_start(args, error);

  //print to the logbuffer and check if our buffer is large enough
  int neededbuffsize = vsnprintf(logbuff, logbuffsize, fmt, args);
  if (neededbuffsize + 1 > logbuffsize)
  {
    logbuffsize = neededbuffsize + 1;
    logbuff = reinterpret_cast<char*>(realloc(logbuff, logbuffsize)); //resize the buffer to the needed size

    va_end(args); //need to reinit or we will crash
    va_start(args, error);

    vsnprintf(logbuff, logbuffsize, fmt, args);                       //write to the buffer again
  }
  
  va_end(args);

  if (error)
    logstr += "ERROR: ";

  logstr += logbuff;

  funcstr = "[" + PruneFunction(function) + "]";
  nrspaces = 32 - funcstr.length();
  if (nrspaces > 0)
    funcstr.insert(funcstr.length(), nrspaces, ' ');
  
  if (g_logfile.is_open() && printlogtofile)
  {
    //print any saved log lines
    if (!logstrings.empty())
    {
      for (int i = 0; i < logstrings.size(); i++)
      {
        g_logfile << logstrings[i] << flush;
      }
      logstrings.clear();
    }
    if (g_logfile.tellp() > MAXLOGSIZE)
    {
      g_logfile.close();
      rename(g_logfilename.c_str(), string(g_logfilename + ".old.1").c_str());
      g_logfile.open(g_logfilename.c_str());
      g_logday = -1;
      if (g_logfile.fail()) //no more lines, they would only fill the memory
        printlogtofile = false;
    }
    //write the string to the logfile
    g_logfile << GetStrTime() << " " << funcstr << " " << logstr << '\n' << flush;
  }
  else if (printlogtofile)
  {
    //save the log line if the log isn't open yet
    logstrings.push_back(GetStrTime() + " " + funcstr + " " + logstr + '\n');
  }

  //print to stdout when requested
  if (logtostderr)
    cerr << funcstr << logstr << '\n' << flush;
}
