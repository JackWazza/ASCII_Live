import numpy as np
from numba import jit, prange

# ==========================================
#    ASSETS & LOOKUP TABLES
# ==========================================
BRAILLE_CHARS = np.array([chr(0x2800 + i) for i in range(256)], dtype='U1')
RAMP_STR = "$@B%8&WM#*oahkbdpqwmZO0QLCJUYXzcvunxrjft/\\|()1{}[]?-_+~<>i!lI;:,\"^`'. "

DENSITY_CHARS = np.array(list(RAMP_STR[::-1]), dtype='U1')
_ramp_list = list(RAMP_STR[::-1])
DENSITY_CHARS_INT = np.array([ord(c) for c in _ramp_list], dtype=np.int32)

BLOCK_CHAR = "\u2588"

FG_256_STR = [f"\x1b[38;5;{i}m" for i in range(256)]
BG_256_STR = [f"\x1b[48;5;{i}m" for i in range(256)]

# --- COLOR CUBE ---
COLOR_CUBE = np.zeros((64, 64, 64), dtype=np.uint16)

# FIXED PALETTE: Biased values to help map dark earth tones correctly.
# Standard Windows colors are brighter (e.g., Green is 0,170,0), but if we use
# those values, dark grass (0,80,0) maps to Grey (85,85,85) instead of Green.
# By lowering these values, we force dark colors to snap to the colored attributes.
ANSI_16_RGB = np.array([
    [0,0,0],       # 0: Black
    [100,0,0],     # 1: Dark Red (Biased low)
    [0,100,0],     # 2: Dark Green (Biased low - Fixes Grass)
    [100,80,0],    # 3: Dark Yellow/Brown (Biased low - Fixes Wood)
    [0,0,100],     # 4: Dark Blue
    [100,0,100],   # 5: Dark Magenta
    [0,100,100],   # 6: Dark Cyan
    [180,180,180], # 7: Light Grey (Biased high to push darks away)
    [60,60,60],    # 8: Dark Grey (Biased low, but kept distinct)
    [255,85,85],   # 9: Bright Red
    [85,255,85],   # 10: Bright Green
    [255,255,85],  # 11: Bright Yellow
    [85,85,255],   # 12: Bright Blue
    [255,85,255],  # 13: Bright Magenta
    [85,255,255],  # 14: Bright Cyan
    [255,255,255]  # 15: White
], dtype=np.int32)

def _init_cube():
    q_lut = np.array([(i * 6) // 256 for i in range(256)], dtype=np.int32)
    for r in range(64):
        real_r = r * 4
        for g in range(64):
            real_g = g * 4
            for b in range(64):
                real_b = b * 4
                best_16 = -1; min_dist = 200000
                for i in range(16):
                    d = (real_r-ANSI_16_RGB[i,0])**2 + (real_g-ANSI_16_RGB[i,1])**2 + (real_b-ANSI_16_RGB[i,2])**2
                    if d < min_dist: min_dist = d; best_16 = i
                
                if best_16 != -1: COLOR_CUBE[r, g, b] = 512 + best_16
                else: COLOR_CUBE[r, g, b] = 16 + (q_lut[real_r]*36) + (q_lut[real_g]*6) + q_lut[real_b]
_init_cube()

# ==========================================
#    RENDERER KERNEL
# ==========================================
@jit(nopython=True, fastmath=True, cache=True, parallel=True, nogil=True)
def jit_process_hybrid(frame, color_cube, braille_chars, density_chars, 
                       prev_fg, prev_bg, prev_char, out_fg, out_bg, out_char, 
                       render_mode, out_diff_mask, force_redraw, 
                       draw_bg, brightness, contrast, detail_thresh, black_and_white):
    
    h, w, _ = frame.shape
    grid_h = h // 4
    grid_w = w // 2
    
    for y in prange(grid_h):
        by = y * 4
        for x in range(grid_w):
            bx = x * 2
            
            r0=frame[by,bx,0]; g0=frame[by,bx,1]; b0=frame[by,bx,2]
            r1=frame[by+1,bx,0]; g1=frame[by+1,bx,1]; b1=frame[by+1,bx,2]
            r2=frame[by+2,bx,0]; g2=frame[by+2,bx,1]; b2=frame[by+2,bx,2]
            r3=frame[by,bx+1,0]; g3=frame[by,bx+1,1]; b3=frame[by,bx+1,2]
            r4=frame[by+1,bx+1,0]; g4=frame[by+1,bx+1,1]; b4=frame[by+1,bx+1,2]
            r5=frame[by+2,bx+1,0]; g5=frame[by+2,bx+1,1]; b5=frame[by+2,bx+1,2]
            r6=frame[by+3,bx,0]; g6=frame[by+3,bx,1]; b6=frame[by+3,bx,2]
            r7=frame[by+3,bx+1,0]; g7=frame[by+3,bx+1,1]; b7=frame[by+3,bx+1,2]

            if contrast != 1.0 or brightness != 0:
                r0=min(255,max(0,int(r0*contrast+brightness))); g0=min(255,max(0,int(g0*contrast+brightness))); b0=min(255,max(0,int(b0*contrast+brightness)))
                r1=min(255,max(0,int(r1*contrast+brightness))); g1=min(255,max(0,int(g1*contrast+brightness))); b1=min(255,max(0,int(b1*contrast+brightness)))
                r2=min(255,max(0,int(r2*contrast+brightness))); g2=min(255,max(0,int(g2*contrast+brightness))); b2=min(255,max(0,int(b2*contrast+brightness)))
                r3=min(255,max(0,int(r3*contrast+brightness))); g3=min(255,max(0,int(g3*contrast+brightness))); b3=min(255,max(0,int(b3*contrast+brightness)))
                r4=min(255,max(0,int(r4*contrast+brightness))); g4=min(255,max(0,int(g4*contrast+brightness))); b4=min(255,max(0,int(b4*contrast+brightness)))
                r5=min(255,max(0,int(r5*contrast+brightness))); g5=min(255,max(0,int(g5*contrast+brightness))); b5=min(255,max(0,int(b5*contrast+brightness)))
                r6=min(255,max(0,int(r6*contrast+brightness))); g6=min(255,max(0,int(g6*contrast+brightness))); b6=min(255,max(0,int(b6*contrast+brightness)))
                r7=min(255,max(0,int(r7*contrast+brightness))); g7=min(255,max(0,int(g7*contrast+brightness))); b7=min(255,max(0,int(b7*contrast+brightness)))

            l0=(r0*30+g0*59+b0*11)//100; l1=(r1*30+g1*59+b1*11)//100
            l2=(r2*30+g2*59+b2*11)//100; l3=(r3*30+g3*59+b3*11)//100
            l4=(r4*30+g4*59+b4*11)//100; l5=(r5*30+g5*59+b5*11)//100
            l6=(r6*30+g6*59+b6*11)//100; l7=(r7*30+g7*59+b7*11)//100

            if black_and_white:
                fg_idx = 232 + (l4 * 23 // 255); bg_idx = 232 + (l0 * 23 // 255)
            else:
                fg_idx = color_cube[r4>>2, g4>>2, b4>>2]; bg_idx = color_cube[r0>>2, g0>>2, b0>>2]
            
            final_char_idx = 0
            
            # Hybrid / Braille Logic
            min_l = min(l0, l1, l2, l3, l4, l5, l6, l7)
            max_l = max(l0, l1, l2, l3, l4, l5, l6, l7)
            use_braille = (render_mode == 1) or (render_mode == 0)
            
            if render_mode == 0:
                variance = max_l - min_l
                if variance < detail_thresh:
                    ramp_idx = int(((l0+l1+l2+l3+l4+l5+l6+l7) >> 3) / 255.0 * 69)
                    final_char_idx = -(ramp_idx + 1)
                    use_braille = False
            
            if use_braille:
                threshold = (min_l + max_l) >> 1
                b_idx = 0
                if l0 > threshold: b_idx |= 1
                if l1 > threshold: b_idx |= 2
                if l2 > threshold: b_idx |= 4
                if l3 > threshold: b_idx |= 8
                if l4 > threshold: b_idx |= 16
                if l5 > threshold: b_idx |= 32
                if l6 > threshold: b_idx |= 64
                if l7 > threshold: b_idx |= 128
                final_char_idx = b_idx 

            if not draw_bg:
                bg_idx = 512

            if force_redraw or (out_fg[y, x] != fg_idx) or (out_bg[y, x] != bg_idx) or (out_char[y, x] != final_char_idx):
                out_fg[y, x] = fg_idx
                out_bg[y, x] = bg_idx
                out_char[y, x] = final_char_idx
                out_diff_mask[y, x] = 1 
            else:
                out_diff_mask[y, x] = 0 

    return 0, grid_w-1, 0, grid_h-1

# ==========================================
#    WIN32 API PACKING
# ==========================================
ANSI_TO_WIN = np.zeros(256, dtype=np.uint8)
ANSI_TO_WIN[0]=0; ANSI_TO_WIN[1]=4; ANSI_TO_WIN[2]=2; ANSI_TO_WIN[3]=6
ANSI_TO_WIN[4]=1; ANSI_TO_WIN[5]=5; ANSI_TO_WIN[6]=3; ANSI_TO_WIN[7]=7
ANSI_TO_WIN[8]=8; ANSI_TO_WIN[9]=12; ANSI_TO_WIN[10]=10; ANSI_TO_WIN[11]=14
ANSI_TO_WIN[12]=9; ANSI_TO_WIN[13]=13; ANSI_TO_WIN[14]=11; ANSI_TO_WIN[15]=15

def _init_fast_map():
    for i in range(16, 256):
        r, g, b = 0, 0, 0
        if i < 232:
            val = i - 16; b_idx = val % 6; val //= 6
            g_idx = val % 6; val //= 6; r_idx = val
            r = r_idx * 51; g = g_idx * 51; b = b_idx * 51
        else:
            val = i - 232; gray = val * 10 + 8
            r, g, b = gray, gray, gray
            
        best_ansi = 0; min_dist = 999999
        for j in range(16):
            tr = ANSI_16_RGB[j, 0]; tg = ANSI_16_RGB[j, 1]; tb = ANSI_16_RGB[j, 2]
            dist = (r-tr)**2 + (g-tg)**2 + (b-tb)**2
            if dist < min_dist: min_dist = dist; best_ansi = j
        ANSI_TO_WIN[i] = ANSI_TO_WIN[best_ansi]
_init_fast_map()

@jit(nopython=True, fastmath=True, parallel=True)
def pack_to_buffer(out_fg, out_bg, out_char, target_buffer, braille_chars, density_chars, ansi_map):
    h, w = out_fg.shape
    for y in prange(h):
        for x in range(w):
            fg = out_fg[y, x]; bg = out_bg[y, x]; char_idx = out_char[y, x]
            char_code = 32
            if char_idx >= 0: char_code = 0x2800 + char_idx
            elif char_idx == -100: char_code = 0x2588
            else:
                ramp_idx = (-char_idx) - 1
                if ramp_idx < len(density_chars): char_code = density_chars[ramp_idx]
            w_fg = ansi_map[fg & 255]; w_bg = ansi_map[bg & 255]
            target_buffer[y, x] = ((w_bg << 4) | w_fg) << 16 | char_code