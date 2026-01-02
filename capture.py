import cv2
import numpy as np
import pygetwindow as gw
import time
import threading
import ctypes
from win32_api import user32, gdi32, dwmapi, PW_RENDERFULLCONTENT, SRCCOPY, DWMWA_EXTENDED_FRAME_BOUNDS, BITMAPINFOHEADER

class AsyncCapture:
    def __init__(self, mode, target):
        self.mode = mode
        self.frame = None
        self.running = True
        self.lock = threading.Lock()
        
        # Win32 GDI handles
        self.hwnd = None
        self.hwindc = None
        self.hmemdc = None
        self.hbitmap = None
        self.prev_w = 0; self.prev_h = 0
        
        # Target FPS control
        self.target_fps = 0
        self.frame_duration = 0
        
        # Start with a sensible default, but main.py will update this
        self.target_w = 640
        self.target_h = 360
        
        # Pre-load BitBlt
        self._BitBlt = gdi32.BitBlt
        self._BitBlt.argtypes = [ctypes.wintypes.HDC, ctypes.c_int, ctypes.c_int, 
                                 ctypes.c_int, ctypes.c_int, ctypes.wintypes.HDC, 
                                 ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
        
        if mode == 'window':
            try: 
                w = gw.getWindowsWithTitle(target)[0]; self.hwnd = w._hWnd
                if w.isMinimized: w.restore(); time.sleep(0.5)
            except: self.running = False
        elif mode == 'youtube':
            import yt_dlp
            ydl_opts = {'format': 'bestvideo[height<=480]+bestaudio/best[height<=480]', 
                        'quiet': True, 'nocheckcertificate': True}
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(target, download=False)
                    self.cap = cv2.VideoCapture(info['url'], cv2.CAP_FFMPEG)
            except:
                with yt_dlp.YoutubeDL({'format':'18/best', 'quiet':True}) as ydl:
                    info = ydl.extract_info(target, download=False)
                    self.cap = cv2.VideoCapture(info['url'], cv2.CAP_FFMPEG)
        elif mode == 'file': 
            self.cap = cv2.VideoCapture(target)
            
        if mode in ['file', 'youtube'] and self.cap.isOpened():
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            if fps > 0 and fps < 120:
                self.target_fps = fps
            else:
                self.target_fps = 30.0 
            self.frame_duration = 1.0 / self.target_fps

        if self.running: 
            threading.Thread(target=self._loop, daemon=True).start()

    # Allows main.py to tell us the exact terminal size
    def set_resolution(self, w, h):
        if w > 0 and h > 0:
            with self.lock:
                self.target_w = w
                self.target_h = h

    def _capture_window(self):
        try:
            # 1. Get bounds
            rect = ctypes.wintypes.RECT()
            dwmapi.DwmGetWindowAttribute(self.hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect))
            w = rect.right - rect.left; h = rect.bottom - rect.top
            if w <= 0 or h <= 0: return None
            
            # 2. Setup Memory DC
            if self.hbitmap is None or w != self.prev_w or h != self.prev_h:
                if self.hmemdc: gdi32.DeleteObject(self.hbitmap); gdi32.DeleteDC(self.hmemdc); user32.ReleaseDC(self.hwnd, self.hwindc)
                self.hwindc = user32.GetWindowDC(self.hwnd)
                self.hmemdc = gdi32.CreateCompatibleDC(self.hwindc)
                self.hbitmap = gdi32.CreateCompatibleBitmap(self.hwindc, w, h)
                gdi32.SelectObject(self.hmemdc, self.hbitmap)
                self.prev_w, self.prev_h = w, h
            
            # 3. Draw
            ret = user32.PrintWindow(self.hwnd, self.hmemdc, PW_RENDERFULLCONTENT)
            if ret == 0:
                hdc_screen = user32.GetWindowDC(0)
                self._BitBlt(self.hmemdc, 0, 0, w, h, hdc_screen, rect.left, rect.top, SRCCOPY)
                user32.ReleaseDC(0, hdc_screen)

            # 4. Extract
            bmi = BITMAPINFOHEADER()
            bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bmi.biWidth = w; bmi.biHeight = -h; bmi.biPlanes = 1; bmi.biBitCount = 32
            buffer = ctypes.create_string_buffer(w * h * 4)
            gdi32.GetDIBits(self.hmemdc, self.hbitmap, 0, h, buffer, ctypes.byref(bmi), 0)
            
            img = np.frombuffer(buffer, dtype=np.uint8).reshape(h, w, 4)
            img = img[..., :3] # Drop Alpha
            
            # RESIZE DIRECTLY TO TARGET
            img = cv2.resize(img, (self.target_w, self.target_h), interpolation=cv2.INTER_NEAREST)
            return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        except Exception: return None

    def _loop(self):
        while self.running:
            start_time = time.perf_counter()
            
            # Safely get current target size
            with self.lock: tw, th = self.target_w, self.target_h
            
            if self.mode == 'window': 
                frm = self._capture_window()
            else:
                ret, frm = self.cap.read()
                if not ret: 
                    if self.mode == 'file': self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0); continue
                    else: break
                
                # RESIZE DIRECTLY TO TARGET
                frm = cv2.resize(frm, (tw, th), interpolation=cv2.INTER_NEAREST)
                frm = cv2.cvtColor(frm, cv2.COLOR_BGR2RGB)
            
            if frm is not None:
                with self.lock: self.frame = frm
            
            # Timing
            elapsed = time.perf_counter() - start_time
            if self.mode == 'window':
                if elapsed < 0.005: time.sleep(0.005 - elapsed)
            else:
                if self.frame_duration > 0:
                    wait_time = self.frame_duration - elapsed
                    if wait_time > 0: time.sleep(wait_time)
                else:
                    if elapsed < 0.033: time.sleep(0.033 - elapsed) 

    def get_frame(self):
        with self.lock: return self.frame.copy() if self.frame is not None else None
    def stop(self): self.running = False