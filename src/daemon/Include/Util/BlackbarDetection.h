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

#ifndef CBLACKBAR
#define CBLACKBAR

#include "Util/Bitmap.h"

//The black bars of one direction: top and bottom or left and right, both have the same size.
class CBlackbars
{
  public:
    CBlackbars() { Reset(); }

    void Reset();

    //first and second: number of black lines at both edges, more than limit if no line has content.
    //A new size counts after it was the same for this number of pictures. Returns true if the size changed
    bool Update(int first, int second, int limit, int pictures);

    int  GetSize() const { return m_size; }

  private:
    int m_size;
    int m_newsize;
    int m_count;
};

class CBlackbarDetection
{
  public:
    void Reset();

    bool UpdateHorizontal(CBitmap* bitmap, int pictures); //bars at top and bottom
    bool UpdateVertical(CBitmap* bitmap, int pictures);   //bars left and right

    int  GetTop() const  { return m_horizontal.GetSize(); }
    int  GetLeft() const { return m_vertical.GetSize(); }

    void ResetHorizontal() { m_horizontal.Reset(); }
    void ResetVertical()   { m_vertical.Reset(); }

  private:
    CBlackbars m_horizontal;
    CBlackbars m_vertical;
};

#endif //CBLACKBAR
