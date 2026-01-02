import cv2
import numpy as np
import pygetwindow as gw
import time
import threading
import ctypes
from win32_api import user32, gdi32, dwmapi, PW_RENDERFULLCONTENT, SRCCOPY, DWMWA_EXTENDED_FRAME_BOUNDS, BITMAPINFOHEADER

PROCESS_W, PROCESS_H = 854, 480

class AsyncCapture:
    def __init__(self, mode, target):
        self.mode = mode
        self.frame = None
        self.running = True
        self.lock = threading.Lock()
        self.hwnd = None
        self.hwindc = None
        self.hmemdc = None
        self.hbitmap = None
        self.prev_w = 0; self.prev_h = 0
        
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
            
        if self.running: 
            threading.Thread(target=self._loop, daemon=True).start()

    def _capture_window(self):
        try:
            rect = ctypes.wintypes.RECT()
            dwmapi.DwmGetWindowAttribute(self.hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect))
            w = rect.right - rect.left; h = rect.bottom - rect.top
            if w <= 0 or h <= 0: return None
            
            if self.hbitmap is None or w != self.prev_w or h != self.prev_h:
                if self.hmemdc: gdi32.DeleteObject(self.hbitmap); gdi32.DeleteDC(self.hmemdc); user32.ReleaseDC(self.hwnd, self.hwindc)
                self.hwindc = user32.GetWindowDC(self.hwnd)
                self.hmemdc = gdi32.CreateCompatibleDC(self.hwindc)
                self.hbitmap = gdi32.CreateCompatibleBitmap(self.hwindc, w, h)
                gdi32.SelectObject(self.hmemdc, self.hbitmap)
                self.prev_w, self.prev_h = w, h
            
            ret = user32.PrintWindow(self.hwnd, self.hmemdc, PW_RENDERFULLCONTENT)
            if ret == 0:
                hdc_screen = user32.GetWindowDC(0)
                self._BitBlt(self.hmemdc, 0, 0, w, h, hdc_screen, rect.left, rect.top, SRCCOPY)
                user32.ReleaseDC(0, hdc_screen)

            bmi = BITMAPINFOHEADER()
            bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bmi.biWidth = w; bmi.biHeight = -h; bmi.biPlanes = 1; bmi.biBitCount = 32
            buffer = ctypes.create_string_buffer(w * h * 4)
            gdi32.GetDIBits(self.hmemdc, self.hbitmap, 0, h, buffer, ctypes.byref(bmi), 0)
            
            img = np.frombuffer(buffer, dtype=np.uint8).reshape(h, w, 4)
            img = img[..., :3]
            img = cv2.resize(img, (PROCESS_W, PROCESS_H), interpolation=cv2.INTER_NEAREST)
            return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        except Exception: return None

    def _loop(self):
        while self.running:
            start = time.perf_counter()
            if self.mode == 'window': 
                frm = self._capture_window()
            else:
                ret, frm = self.cap.read()
                if not ret: 
                    if self.mode == 'file': self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0); continue
                    else: break
                frm = cv2.resize(frm, (PROCESS_W, PROCESS_H), interpolation=cv2.INTER_NEAREST)
                frm = cv2.cvtColor(frm, cv2.COLOR_BGR2RGB)
            
            if frm is not None:
                with self.lock: self.frame = frm
            
            elapsed = time.perf_counter() - start
            if elapsed < 0.005: time.sleep(0.005 - elapsed)
    
    def get_frame(self):
        with self.lock: return self.frame.copy() if self.frame is not None else None
    def stop(self): self.running = False