import ctypes
import ctypes.wintypes
import sys
import threading
import queue
import numpy as np

# Loading up the Windows DLLs. This is how we talk to the OS.
# kernel32 handles memory/console, user32 manages windows, and gdi32 draws stuff.
kernel32 = ctypes.windll.kernel32
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
shcore = ctypes.windll.shcore
dwmapi = ctypes.windll.dwmapi

# -11 is the magic number for 'Standard Output' (aka your screen)
STD_OUTPUT_HANDLE = -11
hStdOut = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)

# Magic numbers for GDI screen capture
SRCCOPY = 0x00CC0020
PW_RENDERFULLCONTENT = 0x00000002
DWMWA_EXTENDED_FRAME_BOUNDS = 9

# We need this struct to make sense of the raw bitmap data from GDI.
# Without this, GetDIBits just gives us a blob of nonsense.
class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32), 
                ("biHeight", ctypes.c_int32), ("biPlanes", ctypes.c_uint16), 
                ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32), 
                ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_int32), 
                ("biYPelsPerMeter", ctypes.c_int32), ("biClrUsed", ctypes.c_uint32), 
                ("biClrImportant", ctypes.c_uint32)]

# Windows likes Short Ints for coordinates, so we oblige.
class COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]

# The specific box on the screen we're going to paint over.
class SMALL_RECT(ctypes.Structure):
    _fields_ = [("Left", ctypes.c_short), ("Top", ctypes.c_short),
                ("Right", ctypes.c_short), ("Bottom", ctypes.c_short)]

# The smallest building block of the Windows Console. 
# It packs the character and its color into one tight package.
class CHAR_INFO(ctypes.Structure):
    _fields_ = [("UnicodeChar", ctypes.c_wchar),
                ("Attributes", ctypes.c_ushort)]

# The big gun.
# Forget printing strings. We pass a pointer to a huge array of CHAR_INFO structs.
# Windows blasts this straight into video memory. That's how we get high FPS in a terminal.
def write_console_output(buffer_array, width, height, x, y):
    buf_size = COORD(width, height)
    buf_coord = COORD(0, 0)
    # Define the area of the console we are overwriting
    rect = SMALL_RECT(x, y, x + width - 1, y + height - 1)
    # Tricking Python into giving us a raw C-pointer that Windows understands
    ptr_buf = buffer_array.ctypes.data_as(ctypes.POINTER(CHAR_INFO))
    kernel32.WriteConsoleOutputW(hStdOut, ptr_buf, buf_size, buf_coord, ctypes.byref(rect))

# --- EXISTING HELPERS ---

# We have to tell Windows, 'Hands off! Don't scale my window.'
# If we don't, Windows stretches our tiny font and ruins the high-res look.
def set_dpi_awareness():
    try: user32.SetThreadDpiAwarenessContext(-4) # Per Monitor v2
    except: 
        try: shcore.SetProcessDpiAwareness(2) # Per Monitor
        except: user32.SetProcessDPIAware() # System wide fallback

class CONSOLE_FONT_INFOEX(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("nFont", ctypes.c_ulong), 
                ("dwFontSize", ctypes.wintypes._COORD), ("FontFamily", ctypes.c_uint), 
                ("FontWeight", ctypes.c_uint), ("FaceName", ctypes.c_wchar * 32)]

class CONSOLE_SCREEN_BUFFER_INFO(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.wintypes._COORD), ("dwCursorPosition", ctypes.wintypes._COORD), 
                ("wAttributes", ctypes.c_ushort), ("srWindow", ctypes.wintypes.SMALL_RECT), 
                ("dwMaximumWindowSize", ctypes.wintypes._COORD)]

# A helper to check how big our 'Canvas' actually is.
# Also grabs the font size so we don't stretch things weirdly.
def get_console_info():
    csbi = CONSOLE_SCREEN_BUFFER_INFO()
    kernel32.GetConsoleScreenBufferInfo(hStdOut, ctypes.byref(csbi))
    win_w = csbi.srWindow.Right - csbi.srWindow.Left + 1
    win_h = csbi.srWindow.Bottom - csbi.srWindow.Top + 1
    font = CONSOLE_FONT_INFOEX(); font.cbSize = ctypes.sizeof(CONSOLE_FONT_INFOEX)
    kernel32.GetCurrentConsoleFontEx(hStdOut, False, ctypes.byref(font))
    font_h = font.dwFontSize.Y; font_w = font.dwFontSize.X
    # Sanity checks so we don't divide by zero and crash
    if font_w <= 0: font_w = max(1, font_h // 2)
    if font_h <= 0: font_h = 8
    return win_w, win_h, font_w, font_h

# Sets the font size via code.
# Setting the height to 2 gives us insane 'resolution' for a terminal.
def set_font_size(size_y=4):
    font = CONSOLE_FONT_INFOEX(); font.cbSize = ctypes.sizeof(CONSOLE_FONT_INFOEX)
    kernel32.GetCurrentConsoleFontEx(hStdOut, False, ctypes.byref(font))
    font.dwFontSize.Y = size_y; font.dwFontSize.X = 0; font.FontWeight = 400
    kernel32.SetCurrentConsoleFontEx(hStdOut, False, ctypes.byref(font))

def set_console_title(title):
    kernel32.SetConsoleTitleW(title)