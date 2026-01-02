import time
import numpy as np
import shutil
import win32_api as w32
import renderer
import graphics
from entities import Particle

class Camera:
    """ A simple camera that follows a target smoothly. """
    def __init__(self): self.x = 0; self.y = 0
    def update(self, tx, ty, sw, sh):
        # We use a lerp (linear interpolation) of 0.1 for a smooth, lazy follow effect.
        self.x += (tx - (sw//2) - self.x) * 0.1
        self.y += (ty - (sh//2) - self.y) * 0.1

class Engine:
    """
    The heart of the operation. 
    Manages the game loop, render buffers, and the connection to the Windows Console.
    """
    def __init__(self):
        # Tell Windows we are a "High DPI" aware app so text looks crisp
        w32.set_dpi_awareness()
        # Enable VT100 mode (though we mostly use direct buffer writing)
        w32.kernel32.SetConsoleMode(w32.hStdOut, 0x0007)
        # Start small
        w32.set_font_size(4)
        
        self.running = True
        self.objects = []
        self.particles = []
        self.lights = [] # List of [x, y, radius, r, g, b]
        self.camera = Camera()
        self.darkness = 0.0
        
        # --- BUFFER INIT ---
        # We hold previous frames to optimize rendering diffs (delta compression)
        self.buf_w = 0; self.buf_h = 0
        self._init_buffers(10, 10)

    def _init_buffers(self, w, h):
        self.buf_w, self.buf_h = w, h
        # Foreground, Background, and Char buffers for the current frame
        self.out_fg = np.zeros((h, w), dtype=np.int16)
        self.out_bg = np.zeros((h, w), dtype=np.int16)
        self.out_char = np.zeros((h, w), dtype=np.int16)
        # Buffers for the previous frame (so we can see what changed)
        self.prev_fg = np.zeros((h, w), dtype=np.int16)
        self.prev_bg = np.zeros((h, w), dtype=np.int16)
        self.prev_char = np.zeros((h, w), dtype=np.int16)
        # Mask showing which pixels actually need redrawing
        self.diff_mask = np.zeros((h, w), dtype=np.int8)
        # Final packed buffer sent to Windows API
        self.win_buffer = np.zeros((h, w), dtype=np.uint32)

    def add(self, obj): self.objects.append(obj)
    
    def spawn_particles(self, x, y, color, count=5):
        import random
        for _ in range(count):
            self.particles.append(Particle(x, y, color, random.uniform(0.3, 0.8)))

    # Placeholder methods intended to be overridden by the Game class
    def update(self, dt): pass
    def draw_ui(self, canvas): pass

    def run(self):
        print("Engine Started.")
        t_start = time.perf_counter()
        
        while self.running:
            # Time delta calculation
            now = time.perf_counter(); dt = now - t_start; t_start = now
            
            if w32.is_key_pressed(w32.VK_ESCAPE): self.running = False
            
            # --- 1. GAMEPLAY UPDATE ---
            self.update(dt)
            
            # Update particle physics (move them, kill them if old)
            self.particles = [p for p in self.particles if p.life > 0]
            for p in self.particles:
                p.x += p.vx * dt; p.y += p.vy * dt; p.life -= dt

            # --- 2. RENDER SETUP ---
            # Get current console dimensions
            sw, sh, font_w, font_h = w32.get_console_info()
            
            # Virtual resolution: Width x 2, Height x 4 (because of Braille encoding)
            sw_dots, sh_dots = sw * 2, sh * 4
            if sw_dots < 10: continue
            
            # Resize buffers if the user resized the window
            gw, gh = sw_dots // 2, sh_dots // 4
            if self.buf_w != gw or self.buf_h != gh: self._init_buffers(gw, gh)
            
            # Initialize the canvas (Grass Green BG)
            canvas = np.full((sh_dots, sw_dots, 3), 20, dtype=np.uint8)
            canvas[:, :, 1] = 40 
            
            # Sort objects by Y for rudimentary "Depth" handling (draw lower items last)
            self.objects.sort(key=lambda o: o.y)
            cx, cy = int(self.camera.x), int(self.camera.y)
            
            # Draw Objects
            for obj in self.objects:
                if not obj.active: continue
                # Calculate screen position
                sx = int(obj.x) - cx - (obj.sprite.w//2)
                sy = int(obj.y) - cy - (obj.sprite.h//2)
                
                # Culling: Don't draw if it's completely off-screen
                if sx > sw_dots or sy > sh_dots or sx + obj.sprite.w < 0 or sy + obj.sprite.h < 0: continue
                
                # Blit sprite to canvas
                graphics.composite_canvas(canvas, obj.sprite.pixels, obj.sprite.alpha, sx, sy)

            # Draw Particles
            for p in self.particles:
                sx = int(p.x) - cx; sy = int(p.y) - cy
                if 0 <= sx < sw_dots and 0 <= sy < sh_dots:
                    canvas[sy, sx] = p.color

            # --- 3. LIGHTING PASS ---
            if self.lights:
                # Filter lights to only those visible on screen to save performance
                vis_lights = []
                for l in self.lights:
                    lx = l[0] - cx; ly = l[1] - cy
                    if lx + l[2] > 0 and lx - l[2] < sw_dots and ly + l[2] > 0 and ly - l[2] < sh_dots:
                        vis_lights.append([lx, ly, l[2], l[3], l[4], l[5]])
                
                if vis_lights:
                    graphics.apply_lighting(canvas, self.darkness, np.array(vis_lights, dtype=np.float32))
                elif self.darkness > 0.05:
                    # Apply global darkness even if no local lights exist
                    graphics.apply_lighting(canvas, self.darkness, np.zeros((0,6), dtype=np.float32))

            # Draw UI on top of everything
            self.draw_ui(canvas)

            # --- 4. OUTPUT TO CONSOLE ---
            # Convert the RGB canvas into Braille characters and ANSI colors
            renderer.jit_process_hybrid(
                canvas, renderer.COLOR_CUBE, renderer.BRAILLE_CHARS, renderer.DENSITY_CHARS,
                self.prev_fg, self.prev_bg, self.prev_char, self.out_fg, self.out_bg, self.out_char,
                0, self.diff_mask, False, True, 0, 1.0, 15, False
            )
            
            # Pack the results into a format Windows `WriteConsoleOutput` understands
            renderer.pack_to_buffer(self.out_fg, self.out_bg, self.out_char, self.win_buffer, 
                                    renderer.BRAILLE_CHARS, renderer.DENSITY_CHARS_INT, renderer.ANSI_TO_WIN)
            
            # Blast the buffer to the screen
            term = shutil.get_terminal_size()
            dx = (term.columns - gw) // 2; dy = (term.lines - gh) // 2
            w32.write_console_output(self.win_buffer, gw, gh, dx, dy)
            
            # Swap buffers for the next frame
            np.copyto(self.prev_fg, self.out_fg)
            np.copyto(self.prev_bg, self.out_bg)
            np.copyto(self.prev_char, self.out_char)
            
            # Frame cap (approx 60 FPS) to stop CPU melting
            if (time.perf_counter() - now) < 0.016: time.sleep(0.001)
        
        # Reset font on exit
        w32.set_font_size(16)