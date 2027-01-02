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

#include <stdlib.h>

#include "Util/BlackbarDetection.h"

//a pixel with one brighter color is no black, with the lower value it has to be a quarter of the line
#define MAXBLACK   15
#define MAXNOISE   5

//a bar has not more than a quarter of the picture
#define MAXBAR     4

//differences up to this number of lines are only noise at the edge of the bar
#define TOLERANCE  1

void CBlackbars::Reset()
{
  m_size    = 0;
  m_newsize = 0;
  m_count   = 0;
}

bool CBlackbars::Update(int first, int second, int limit, int pictures)
{
  //the whole picture is dark, nobody can see if there are bars
  if (first > limit && second > limit)
    return false;

  int smaller = first < second ? first : second;
  int larger  = first < second ? second : first;

  //the same bars as before, or subtitles in only one of them
  if (abs(smaller - m_size) <= TOLERANCE || (m_size > 0 && abs(larger - m_size) <= TOLERANCE))
  {
    m_count = 0;
    return false;
  }

  //real bars are on both sides, so a dark sky is none
  if (m_count == 0 || abs(smaller - m_newsize) > TOLERANCE)
  {
    m_newsize = smaller;
    m_count   = 0;
  }
  if (++m_count < pictures)
    return false;

  m_size  = m_newsize;
  m_count = 0;
  return true;
}

//only the middle of the line is checked, because there may be a logo in the corner
static bool IsContent(CBitmap* bitmap, int line, bool horizontal)
{
  int size  = horizontal ? bitmap->GetXres() : bitmap->GetYres();
  int start = size / 5;
  int end   = size - start;
  int noise = 0;
  for (int i = start; i < end; i++)
  {
    Color c = horizontal ? bitmap->GetPixel(i, line) : bitmap->GetPixel(line, i);
    int brightest = Max(Max((int)c.R, (int)c.G), (int)c.B);
    if (brightest > MAXBLACK)
      return true;
    if (brightest >= MAXNOISE)
      noise++;
  }
  return noise > (end - start) / 4;
}

static int CountBlackLines(CBitmap* bitmap, bool horizontal, bool fromend, int limit)
{
  int last = (horizontal ? bitmap->GetYres() : bitmap->GetXres()) - 1;
  int count = 0;
  while (count <= limit && !IsContent(bitmap, fromend ? last - count : count, horizontal))
    count++;
  return count;
}

static bool UpdateBars(CBlackbars& bars, CBitmap* bitmap, bool horizontal, int pictures)
{
  int limit = (horizontal ? bitmap->GetYres() : bitmap->GetXres()) / MAXBAR;
  return bars.Update(CountBlackLines(bitmap, horizontal, false, limit), CountBlackLines(bitmap, horizontal, true, limit), limit, pictures);
}

void CBlackbarDetection::Reset()
{
  m_horizontal.Reset();
  m_vertical.Reset();
}

bool CBlackbarDetection::UpdateHorizontal(CBitmap* bitmap, int pictures)
{
  return UpdateBars(m_horizontal, bitmap, true, pictures);
}

bool CBlackbarDetection::UpdateVertical(CBitmap* bitmap, int pictures)
{
  return UpdateBars(m_vertical, bitmap, false, pictures);
}
