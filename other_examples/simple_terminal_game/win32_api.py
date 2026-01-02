import ctypes
import ctypes.wintypes

# Load DLLs to talk to Windows Kernel and User subsystems
kernel32 = ctypes.windll.kernel32
user32 = ctypes.windll.user32
shcore = ctypes.windll.shcore

STD_OUTPUT_HANDLE = -11
hStdOut = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)

# --- KEYBOARD INPUT ---
def is_key_pressed(vk_code):
    """ Checks if a specific key is currently held down. """
    return (user32.GetAsyncKeyState(vk_code) & 0x8000) != 0

# Virtual Key Codes (Magic numbers that represent keyboard keys)
VK_LEFT = 0x25; VK_UP = 0x26; VK_RIGHT = 0x27; VK_DOWN = 0x28
VK_SPACE = 0x20; VK_ESCAPE = 0x1B
VK_W = 0x57; VK_A = 0x41; VK_S = 0x53; VK_D = 0x44
# ZOOM KEYS
VK_OEM_PLUS = 0xBB   # The '+' key
VK_OEM_MINUS = 0xBD  # The '-' key

# --- CONSOLE STRUCTS ---
# We have to define C-compatible structures so Python can talk to the API
class COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]

class SMALL_RECT(ctypes.Structure):
    _fields_ = [("Left", ctypes.c_short), ("Top", ctypes.c_short),
                ("Right", ctypes.c_short), ("Bottom", ctypes.c_short)]

class CHAR_INFO(ctypes.Structure):
    _fields_ = [("UnicodeChar", ctypes.c_wchar), ("Attributes", ctypes.c_ushort)]

class CONSOLE_FONT_INFOEX(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("nFont", ctypes.c_ulong), 
                ("dwFontSize", COORD), ("FontFamily", ctypes.c_uint), 
                ("FontWeight", ctypes.c_uint), ("FaceName", ctypes.c_wchar * 32)]

def write_console_output(buffer_array, width, height, x, y):
    """ 
    The fast way to draw. Instead of print(), we blast a whole buffer 
    of characters and attributes directly to the console memory. 
    """
    buf_size = COORD(width, height)
    buf_coord = COORD(0, 0)
    rect = SMALL_RECT(x, y, x + width - 1, y + height - 1)
    # Convert numpy array to C-pointer
    ptr_buf = buffer_array.ctypes.data_as(ctypes.POINTER(CHAR_INFO))
    kernel32.WriteConsoleOutputW(hStdOut, ptr_buf, buf_size, buf_coord, ctypes.byref(rect))

def get_console_info():
    """ Figures out how big the window is and what font we are using. """
    csbi = ctypes.create_string_buffer(22)
    kernel32.GetConsoleScreenBufferInfo(hStdOut, csbi)
    import struct
    left, top, right, bottom = struct.unpack("hhhh", csbi[10:18])
    win_w = right - left + 1
    win_h = bottom - top + 1
    
    font = CONSOLE_FONT_INFOEX()
    font.cbSize = ctypes.sizeof(CONSOLE_FONT_INFOEX)
    kernel32.GetCurrentConsoleFontEx(hStdOut, False, ctypes.byref(font))
    return win_w, win_h, font.dwFontSize.X, font.dwFontSize.Y

def set_font_size(size_y=4):
    """ 
    Hacks the console font size on the fly. 
    This allows us to 'zoom' in and out by just making the text bigger/smaller.
    """
    # Clamp size to prevent crashing the console with 0 or negative values
    size_y = max(2, min(72, size_y))
    
    font = CONSOLE_FONT_INFOEX()
    font.cbSize = ctypes.sizeof(CONSOLE_FONT_INFOEX)
    kernel32.GetCurrentConsoleFontEx(hStdOut, False, ctypes.byref(font))
    
    font.dwFontSize.Y = size_y
    font.dwFontSize.X = 0 # 0 = Auto width based on aspect ratio
    font.FontWeight = 400
    
    kernel32.SetCurrentConsoleFontEx(hStdOut, False, ctypes.byref(font))

def set_dpi_awareness():
    """ 
    Tells Windows "We know what pixels are, please don't stretch our window." 
    Crucial for crisp rendering on modern screens.
    """
    try: user32.SetThreadDpiAwarenessContext(-4)
    except: pass