import cv2
import numpy as np
import sys
import os
import time
import threading
import queue
import shutil
import msvcrt
from multiprocessing import freeze_support

import win32_api as w32
import renderer
from capture import AsyncCapture

class FramePipeline:
    def __init__(self, capture_source):
        self.source = capture_source
        self.frame_queue = queue.Queue(maxsize=2)
        self.running = True
        self.frame_count = 0
        
        self.buf_w = 0; self.buf_h = 0
        self.canvas = None
        self.win_buffer = None
        
        self.prev_frame_small = None
        self.static_frames = 0
        
        self.fps_start = time.time(); self.fps_frames = 0
        # Added "ColorO" to mode names
        self.mode_names = ["Hybrid", "Braille", "ASCII", "Blocks", "Visual", "ColorO"]
        
        # --- FX PARAMS ---
        self.render_mode = 0 
        self.draw_bg = True 
        self.black_and_white = False
        self.brightness = 0
        self.contrast = 1.0
        self.detail_thresh = 15
        
        # 0 = 256/Standard, 1 = 16 (Standard), 2 = 8 (Reduced)
        self.palette_mode = 0 
        self.palette_names = ["256", "16", "8"]
        
        self.fx_lut = np.arange(256, dtype=np.uint8)
        self.update_lut()
        
        threading.Thread(target=self._capture_worker, daemon=True).start()
        threading.Thread(target=self._render_worker, daemon=True).start()

    def update_lut(self):
        x = np.arange(256, dtype=np.float32)
        x = x * self.contrast + self.brightness
        np.clip(x, 0, 255, out=x)
        self.fx_lut = x.astype(np.uint8)

    def set_mode(self, mode):
        self.render_mode = mode
        self.static_frames = 10 
    
    def toggle_bg(self):
        self.draw_bg = not self.draw_bg
        self.static_frames = 10 

    def toggle_bw(self):
        self.black_and_white = not self.black_and_white
        self.static_frames = 10

    def cycle_palette(self):
        # Cycles 0 -> 1 -> 2 -> 0
        self.palette_mode = (self.palette_mode + 1) % 3
        self.static_frames = 10

    def adjust_fx(self, param, delta):
        if param == 'b': self.brightness += delta
        elif param == 'c': self.contrast = max(0.1, self.contrast + delta)
        elif param == 'd': self.detail_thresh = max(1, self.detail_thresh + delta)
        
        self.update_lut()
        self.static_frames = 10 

    def reset_defaults(self):
        self.brightness = 0
        self.contrast = 1.0
        self.detail_thresh = 15
        self.black_and_white = False
        self.draw_bg = True
        self.render_mode = 0
        self.palette_mode = 0 # Reset to 256
        self.update_lut()
        self.static_frames = 10

    def _capture_worker(self):
        while self.running:
            frame = self.source.get_frame()
            if frame is None: time.sleep(0.005); continue
            if self.frame_queue.full():
                try: self.frame_queue.get_nowait()
                except: pass
            self.frame_queue.put(frame)

    def _render_worker(self):
        while self.running:
            try:
                frame = self.frame_queue.get(timeout=0.1)
                while not self.frame_queue.empty():
                    try: frame = self.frame_queue.get_nowait(); self.frame_count += 1
                    except: break
            except: continue

            # --- SIZING LOGIC ---
            term_size = shutil.get_terminal_size()
            cols = term_size.columns
            rows = term_size.lines
            
            canvas_w_dots = cols * 2
            canvas_h_dots = rows * 4
            if canvas_w_dots < 4 or canvas_h_dots < 8: continue

            src_h, src_w, _ = frame.shape
            win_w, win_h, font_w, font_h = w32.get_console_info()
            
            safe_phys_w = cols * font_w
            safe_phys_h = rows * font_h
            scale = min(safe_phys_w / src_w, safe_phys_h / src_h)
            
            nw = int(src_w * scale / (font_w / 2))
            nh = int(src_h * scale / (font_h / 4))
            nw = min(nw, canvas_w_dots)
            nh = min(nh, canvas_h_dots)
            nw -= (nw % 2); nh -= (nh % 4)
            if nw < 2 or nh < 4: continue
            
            if abs(self.source.target_w - nw) > 2 or abs(self.source.target_h - nh) > 2:
                self.source.set_resolution(nw, nh)

            if self.canvas is None or self.canvas.shape[0] != canvas_h_dots or self.canvas.shape[1] != canvas_w_dots:
                 self.canvas = np.zeros((canvas_h_dots, canvas_w_dots, 3), dtype=np.uint8)
            else:
                 self.canvas.fill(0)

            resized = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_NEAREST)
            
            y_off = (canvas_h_dots - nh) // 2
            x_off = (canvas_w_dots - nw) // 2
            y_off -= (y_off % 4); x_off -= (x_off % 2)
            
            self.canvas[y_off:y_off+nh, x_off:x_off+nw] = resized

            thumb = cv2.resize(resized, (32, 32))
            is_high_motion = False
            if self.prev_frame_small is not None:
                if np.mean(cv2.absdiff(thumb, self.prev_frame_small)) > 5.0: 
                    is_high_motion = True
            self.prev_frame_small = thumb

            gh, gw = canvas_h_dots // 4, canvas_w_dots // 2
            
            if self.win_buffer is None or self.buf_w != gw or self.buf_h != gh:
                self.buf_w, self.buf_h = gw, gh
                self.win_buffer = np.zeros((gh, gw), dtype=np.uint32)

            # --- THE FUSED CALL ---
            renderer.jit_process_and_pack(
                self.canvas, self.win_buffer, renderer.COLOR_CUBE, renderer.BRAILLE_CHARS, 
                renderer.DENSITY_CHARS_INT, renderer.ANSI_TO_WIN, renderer.ANSI_TO_WIN_8,
                self.render_mode, self.draw_bg, self.fx_lut, 
                self.detail_thresh, self.black_and_white, self.palette_mode
            )

            # --- DIRECT BUFFER WRITE ---
            dest_x = (cols - gw) // 2
            dest_y = (rows - gh) // 2
            if dest_x < 0: dest_x = 0
            if dest_y < 0: dest_y = 0

            w32.write_console_output(self.win_buffer, gw, gh, dest_x, dest_y)
            
            self.frame_count += 1
            self.fps_frames += 1
            if time.time() - self.fps_start > 1.0:
                m_name = self.mode_names[self.render_mode]
                p_name = self.palette_names[self.palette_mode]
                bg_s = "ON" if self.draw_bg else "OFF"
                bw_s = "BW" if self.black_and_white else "COL"
                # Updated Title
                w32.set_console_title(f"Hybrid Player | {cols}x{rows} | {m_name} | Pal: {p_name} | {bg_s} | {bw_s} | FPS: {self.fps_frames}")
                self.fps_frames = 0; self.fps_start = time.time()

    def stop(self):
        self.running = False

def run():
    freeze_support()
    w32.set_dpi_awareness()
    w32.kernel32.SetConsoleMode(w32.hStdOut, 0x0007)
    
    print("=== HYBRID PLAYER (Direct Buffer) ===")
    print("1. File | 2. YouTube | 3. Window")
    c = input("Select: ")
    target = ""; mode = 'file'
    if c == '1': target = input("File: ")
    elif c == '2': mode = 'youtube'; target = input("URL: ")
    elif c == '3': mode = 'window'; target = input("Title: ")
    else: return

    try: source = AsyncCapture(mode, target)
    except Exception as e: print(e); return
    if not source.running: print("Capture failed."); return

    pipeline = FramePipeline(source)
    w32.set_font_size(2)
    os.system('cls') 
    
    sys.stdout.buffer.write(b"\x1b[?25l"); sys.stdout.flush()
    
    try:
        while True: 
            if msvcrt.kbhit():
                key = msvcrt.getch().lower()
                
                if key == b'u': pipeline.adjust_fx('b', 10)
                elif key == b'j': pipeline.adjust_fx('b', -10)
                elif key == b'i': pipeline.adjust_fx('c', 0.1)
                elif key == b'k': pipeline.adjust_fx('c', -0.1)
                elif key == b'o': pipeline.adjust_fx('d', 5)
                elif key == b'l': pipeline.adjust_fx('d', -5)
                elif key == b'r': pipeline.reset_defaults()
                elif key == b'b': pipeline.toggle_bg()
                elif key == b'n': pipeline.toggle_bw()
                elif key == b'm': 
                    # Cycle 0->1->2->3->4->5->0
                    new_mode = (pipeline.render_mode + 1) % 6
                    pipeline.set_mode(new_mode)
                elif key == b'p': # NEW: Palette Toggle
                    pipeline.cycle_palette()
                    
            time.sleep(0.01)
    except KeyboardInterrupt:
        pass
    finally:
        pipeline.stop(); source.stop()
        w32.set_font_size(16)
        sys.stdout.buffer.write(b"\x1b[?25h"); sys.stdout.flush()
        print("\nExited.")

if __name__ == "__main__":
    run()