import numpy as np
from numba import jit, prange
import renderer # Your existing renderer.py

# ==========================================
#    PIXEL COMPOSITING
# ==========================================
@jit(nopython=True, fastmath=True, parallel=True)
def composite_canvas(canvas, sprite_pixels, sprite_alpha, x, y):
    """
    Blits a sprite onto the canvas with alpha blending.
    """
    ch, cw, _ = canvas.shape
    sh, sw, _ = sprite_pixels.shape
    
    start_y = max(0, y); end_y = min(ch, y + sh)
    start_x = max(0, x); end_x = min(cw, x + sw)
    off_y = start_y - y; off_x = start_x - x
    
    for i in prange(start_y, end_y):
        sy = i - start_y + off_y
        for j in range(start_x, end_x):
            sx = j - start_x + off_x
            alpha = sprite_alpha[sy, sx]
            
            if alpha > 0.0:
                inv = 1.0 - alpha
                canvas[i, j, 0] = sprite_pixels[sy, sx, 0] * alpha + canvas[i, j, 0] * inv
                canvas[i, j, 1] = sprite_pixels[sy, sx, 1] * alpha + canvas[i, j, 1] * inv
                canvas[i, j, 2] = sprite_pixels[sy, sx, 2] * alpha + canvas[i, j, 2] * inv

# ==========================================
#    LIGHTING ENGINE
# ==========================================
@jit(nopython=True, fastmath=True, parallel=True)
def apply_lighting(canvas, darkness_level, light_sources):
    """
    Applies atmospheric lighting.
    """
    if darkness_level <= 0.05: return
    
    h, w, _ = canvas.shape
    num_lights = light_sources.shape[0]
    
    for y in prange(h):
        for x in range(w):
            # Base Ambient (Dark Blue/Purple for Night)
            lr = 1.0 - darkness_level
            lg = 1.0 - darkness_level
            lb = 1.0 - (darkness_level * 0.6) # Keep some blue channel for "Moonlight" look
            
            # Add dynamic lights
            for l in range(num_lights):
                lx, ly, rad, r, g, b = light_sources[l]
                dist = np.sqrt((x - lx)**2 + (y - ly)**2)
                
                if dist < rad:
                    intensity = (1.0 - (dist / rad)) ** 2
                    lr += intensity * (r / 255.0)
                    lg += intensity * (g / 255.0)
                    lb += intensity * (b / 255.0)

            canvas[y, x, 0] = min(255, canvas[y, x, 0] * min(1.0, lr))
            canvas[y, x, 1] = min(255, canvas[y, x, 1] * min(1.0, lg))
            canvas[y, x, 2] = min(255, canvas[y, x, 2] * min(1.0, lb))

# ==========================================
#    SHAPE PRIMITIVES
# ==========================================
@jit(nopython=True, fastmath=True, parallel=True)
def draw_rect(canvas, x, y, w, h, r, g, b):
    ch, cw, _ = canvas.shape
    x1 = max(0, x); y1 = max(0, y)
    x2 = min(cw, x + w); y2 = min(ch, y + h)
    for i in prange(y1, y2):
        for j in range(x1, x2):
            canvas[i, j, 0] = r; canvas[i, j, 1] = g; canvas[i, j, 2] = b

@jit(nopython=True, fastmath=True, parallel=True)
def draw_box(canvas, x, y, w, h, bg_color, border_color):
    """ Draws a filled rectangle with a 1px border. """
    ch, cw, _ = canvas.shape
    
    # Border
    x1 = max(0, x); y1 = max(0, y)
    x2 = min(cw, x + w); y2 = min(ch, y + h)
    
    br, bg, bb = border_color
    fr, fg, fb = bg_color
    
    for i in prange(y1, y2):
        for j in range(x1, x2):
            # Check if edge pixel
            is_border = (i == y1 or i == y2-1 or j == x1 or j == x2-1)
            if is_border:
                canvas[i, j, 0] = br; canvas[i, j, 1] = bg; canvas[i, j, 2] = bb
            else:
                canvas[i, j, 0] = fr; canvas[i, j, 1] = fg; canvas[i, j, 2] = fb