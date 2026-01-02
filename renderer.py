import numpy as np
from numba import jit, prange

# Spinning up all the Braille characters (starting at 0x2800)
BRAILLE_CHARS = np.array([chr(0x2800 + i) for i in range(256)], dtype='U1')

# The good old ASCII gradient, dark to light.
RAMP_STR = "$@B%8&WM#*oahkbdpqwmZO0QLCJUYXzcvunxrjft/\\|()1{}[]?-_+~<>i!lI;:,\"^`'. "

# NEW INT ARRAY (Required for Buffer Packing optimization)
_ramp_list = list(RAMP_STR[::-1])
DENSITY_CHARS_INT = np.array([ord(c) for c in _ramp_list], dtype=np.int32)

BLOCK_CHAR = "\u2588"

# A giant 3D lookup table (64x64x64) to instantly turn RGB into a color index.
COLOR_CUBE = np.zeros((64, 64, 64), dtype=np.uint16)
ANSI_16_RGB = np.array([[0,0,0], [170,0,0], [0,170,0], [170,85,0], [0,0,170], [170,0,170], [0,170,170], [170,170,170], [85,85,85], [255,85,85], [85,255,85], [255,255,85], [85,85,255], [255,85,255], [85,255,255], [255,255,255]], dtype=np.int32)

def _init_cube():
    # We pre-calculate the best ANSI color for every RGB value once at startup. 
    q_lut = np.array([(i * 6) // 256 for i in range(256)], dtype=np.int32)
    for r in range(64):
        real_r = r * 4
        for g in range(64):
            real_g = g * 4
            for b in range(64):
                real_b = b * 4
                best_16 = -1; min_dist = 2000
                for i in range(16):
                    d = (real_r-ANSI_16_RGB[i,0])**2 + (real_g-ANSI_16_RGB[i,1])**2 + (real_b-ANSI_16_RGB[i,2])**2
                    if d < min_dist: min_dist = d; best_16 = i
                if best_16 != -1: COLOR_CUBE[r, g, b] = 512 + best_16
                else: COLOR_CUBE[r, g, b] = 16 + (q_lut[real_r]*36) + (q_lut[real_g]*6) + q_lut[real_b]
_init_cube()

ANSI_TO_WIN = np.zeros(256, dtype=np.uint8)
# Manually mapping colors to match what the Windows console expects
ANSI_TO_WIN[0]=0; ANSI_TO_WIN[1]=4; ANSI_TO_WIN[2]=2; ANSI_TO_WIN[3]=6
ANSI_TO_WIN[4]=1; ANSI_TO_WIN[5]=5; ANSI_TO_WIN[6]=3; ANSI_TO_WIN[7]=7
ANSI_TO_WIN[8]=8; ANSI_TO_WIN[9]=12; ANSI_TO_WIN[10]=10; ANSI_TO_WIN[11]=14
ANSI_TO_WIN[12]=9; ANSI_TO_WIN[13]=13; ANSI_TO_WIN[14]=11; ANSI_TO_WIN[15]=15

# NEW: 8-Color Map (Strips the Intensity bit, mapping 0-15 down to 0-7)
ANSI_TO_WIN_8 = np.zeros(256, dtype=np.uint8)

def _init_fast_map():
    # Figure out which Windows 16-color attribute best matches our 256-color palette.
    for i in range(16, 256):
        r, g, b = 0, 0, 0
        if i < 232: # Color Cube
            val = i - 16
            b_idx = val % 6; val //= 6
            g_idx = val % 6; val //= 6
            r_idx = val
            r = r_idx * 51; g = g_idx * 51; b = b_idx * 51
        else: # Grayscale
            val = i - 232
            gray = val * 10 + 8
            r, g, b = gray, gray, gray
            
        best_ansi = 0
        min_dist = 999999
        for j in range(16):
            tr = ANSI_16_RGB[j, 0]; tg = ANSI_16_RGB[j, 1]; tb = ANSI_16_RGB[j, 2]
            dist = (r-tr)**2 + (g-tg)**2 + (b-tb)**2
            if dist < min_dist:
                min_dist = dist
                best_ansi = j
        ANSI_TO_WIN[i] = ANSI_TO_WIN[best_ansi]
    
    # Initialize 8-color map (Mask out bit 3: 0b1000)
    for i in range(256):
        ANSI_TO_WIN_8[i] = ANSI_TO_WIN[i] & 0x07

_init_fast_map()

# --- THE SUPER KERNEL ---
# Added 'palette_mode' to arguments
@jit(nopython=True, fastmath=True, cache=True, parallel=True, nogil=True)
def jit_process_and_pack(frame, win_buffer, color_cube, braille_chars, density_chars, 
                       ansi_map, ansi_map_8, render_mode, draw_bg, fx_lut, 
                       detail_thresh, black_and_white, palette_mode):
    
    h, w, _ = frame.shape
    grid_h = h // 4
    grid_w = w // 2
    
    for y in prange(grid_h):
        by = y * 4
        for x in range(grid_w):
            bx = x * 2
            
            # --- 1. GRAB PIXELS ---
            r0=frame[by,bx,0]; g0=frame[by,bx,1]; b0=frame[by,bx,2]
            r1=frame[by+1,bx,0]; g1=frame[by+1,bx,1]; b1=frame[by+1,bx,2]
            r2=frame[by+2,bx,0]; g2=frame[by+2,bx,1]; b2=frame[by+2,bx,2]
            r3=frame[by,bx+1,0]; g3=frame[by,bx+1,1]; b3=frame[by,bx+1,2]
            r4=frame[by+1,bx+1,0]; g4=frame[by+1,bx+1,1]; b4=frame[by+1,bx+1,2]
            r5=frame[by+2,bx+1,0]; g5=frame[by+2,bx+1,1]; b5=frame[by+2,bx+1,2]
            r6=frame[by+3,bx,0]; g6=frame[by+3,bx,1]; b6=frame[by+3,bx,2]
            r7=frame[by+3,bx+1,0]; g7=frame[by+3,bx+1,1]; b7=frame[by+3,bx+1,2]

            # --- APPLY FX (LOOKUP TABLE) ---
            r0=fx_lut[r0]; g0=fx_lut[g0]; b0=fx_lut[b0]
            r1=fx_lut[r1]; g1=fx_lut[g1]; b1=fx_lut[b1]
            r2=fx_lut[r2]; g2=fx_lut[g2]; b2=fx_lut[b2]
            r3=fx_lut[r3]; g3=fx_lut[g3]; b3=fx_lut[b3]
            r4=fx_lut[r4]; g4=fx_lut[g4]; b4=fx_lut[b4]
            r5=fx_lut[r5]; g5=fx_lut[g5]; b5=fx_lut[b5]
            r6=fx_lut[r6]; g6=fx_lut[g6]; b6=fx_lut[b6]
            r7=fx_lut[r7]; g7=fx_lut[g7]; b7=fx_lut[b7]

            # Luminance calc
            l0=(r0*30+g0*59+b0*11)//100; l1=(r1*30+g1*59+b1*11)//100
            l2=(r2*30+g2*59+b2*11)//100; l3=(r3*30+g3*59+b3*11)//100
            l4=(r4*30+g4*59+b4*11)//100; l5=(r5*30+g5*59+b5*11)//100
            l6=(r6*30+g6*59+b6*11)//100; l7=(r7*30+g7*59+b7*11)//100

            if black_and_white:
                fg_idx = 232 + (l4 * 23 // 255); bg_idx = 232 + (l0 * 23 // 255)
            else:
                fg_idx = color_cube[r4>>2, g4>>2, b4>>2]; bg_idx = color_cube[r0>>2, g0>>2, b0>>2]
            
            final_char_idx = 0

            # --- RENDER MODE LOGIC ---
            
            if render_mode == 4: # Visual Mode
                min_l = min(l0, l1, l2, l3, l4, l5, l6, l7)
                max_l = max(l0, l1, l2, l3, l4, l5, l6, l7)
                threshold = (min_l + max_l) >> 1
                b_idx = 0
                
                fg_r_acc=0; fg_g_acc=0; fg_b_acc=0; fg_cnt=0
                bg_r_acc=0; bg_g_acc=0; bg_b_acc=0; bg_cnt=0

                if l0 > threshold: b_idx |= 1; fg_r_acc+=r0; fg_g_acc+=g0; fg_b_acc+=b0; fg_cnt+=1
                else: bg_r_acc+=r0; bg_g_acc+=g0; bg_b_acc+=b0; bg_cnt+=1
                if l1 > threshold: b_idx |= 2; fg_r_acc+=r1; fg_g_acc+=g1; fg_b_acc+=b1; fg_cnt+=1
                else: bg_r_acc+=r1; bg_g_acc+=g1; bg_b_acc+=b1; bg_cnt+=1
                if l2 > threshold: b_idx |= 4; fg_r_acc+=r2; fg_g_acc+=g2; fg_b_acc+=b2; fg_cnt+=1
                else: bg_r_acc+=r2; bg_g_acc+=g2; bg_b_acc+=b2; bg_cnt+=1
                if l3 > threshold: b_idx |= 8; fg_r_acc+=r3; fg_g_acc+=g3; fg_b_acc+=b3; fg_cnt+=1
                else: bg_r_acc+=r3; bg_g_acc+=g3; bg_b_acc+=b3; bg_cnt+=1
                if l4 > threshold: b_idx |= 16; fg_r_acc+=r4; fg_g_acc+=g4; fg_b_acc+=b4; fg_cnt+=1
                else: bg_r_acc+=r4; bg_g_acc+=g4; bg_b_acc+=b4; bg_cnt+=1
                if l5 > threshold: b_idx |= 32; fg_r_acc+=r5; fg_g_acc+=g5; fg_b_acc+=b5; fg_cnt+=1
                else: bg_r_acc+=r5; bg_g_acc+=g5; bg_b_acc+=b5; bg_cnt+=1
                if l6 > threshold: b_idx |= 64; fg_r_acc+=r6; fg_g_acc+=g6; fg_b_acc+=b6; fg_cnt+=1
                else: bg_r_acc+=r6; bg_g_acc+=g6; bg_b_acc+=b6; bg_cnt+=1
                if l7 > threshold: b_idx |= 128; fg_r_acc+=r7; fg_g_acc+=g7; fg_b_acc+=b7; fg_cnt+=1
                else: bg_r_acc+=r7; bg_g_acc+=g7; bg_b_acc+=b7; bg_cnt+=1

                final_char_idx = b_idx

                if fg_cnt > 0:
                    r_avg = fg_r_acc // fg_cnt; g_avg = fg_g_acc // fg_cnt; b_avg = fg_b_acc // fg_cnt
                    if black_and_white: fg_idx = 232 + (((r_avg*30+g_avg*59+b_avg*11)//100) * 23 // 255)
                    else: fg_idx = color_cube[r_avg>>2, g_avg>>2, b_avg>>2]
                
                if bg_cnt > 0:
                    r_avg = bg_r_acc // bg_cnt; g_avg = bg_g_acc // bg_cnt; b_avg = bg_b_acc // bg_cnt
                    if black_and_white: bg_idx = 232 + (((r_avg*30+g_avg*59+b_avg*11)//100) * 23 // 255)
                    else: bg_idx = color_cube[r_avg>>2, g_avg>>2, b_avg>>2]

            elif render_mode == 5: # NEW: Color 'O' Mode
                # Calculate average color for the whole block
                r_avg = (r0+r1+r2+r3+r4+r5+r6+r7) >> 3
                g_avg = (g0+g1+g2+g3+g4+g5+g6+g7) >> 3
                b_avg = (b0+b1+b2+b3+b4+b5+b6+b7) >> 3
                
                # Set Foreground to that average color
                if black_and_white: fg_idx = 232 + (((r_avg*30+g_avg*59+b_avg*11)//100) * 23 // 255)
                else: fg_idx = color_cube[r_avg>>2, g_avg>>2, b_avg>>2]
                
                # Special flag for 'O'
                final_char_idx = -101

            elif render_mode == 3: # Blocks
                final_char_idx = -100 # Solid block
            
            elif render_mode == 2: # ASCII
                ramp_idx = int(((l0+l1+l2+l3+l4+l5+l6+l7) >> 3) / 255.0 * 69)
                final_char_idx = -(ramp_idx + 1)
            
            else: # Hybrid (0) or Braille (1)
                min_l = min(l0, l1, l2, l3, l4, l5, l6, l7)
                max_l = max(l0, l1, l2, l3, l4, l5, l6, l7)
                use_braille = (render_mode == 1)
                
                if not use_braille:
                    variance = max_l - min_l
                    if variance < detail_thresh:
                        ramp_idx = int(((l0+l1+l2+l3+l4+l5+l6+l7) >> 3) / 255.0 * 69)
                        final_char_idx = -(ramp_idx + 1)
                    else: use_braille = True
                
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
                bg_idx = 512 # Transparent

            # --- DIRECT PACKING ---
            char_code = 32
            
            if final_char_idx >= 0:
                char_code = 0x2800 + final_char_idx
            elif final_char_idx == -100:
                char_code = 0x2588
            elif final_char_idx == -101: # Handle 'O' mode
                char_code = 0x004F # 'O'
            else:
                ramp_idx = (-final_char_idx) - 1
                if ramp_idx < len(density_chars):
                     char_code = density_chars[ramp_idx]

            # --- PALETTE SELECTION ---
            # Mode 0 (256/16) and Mode 1 (16) use the standard high-quality reduction
            # Mode 2 (8) uses the 3-bit reduction
            if palette_mode == 2: # 8-Color (3-bit)
                w_fg = ansi_map_8[fg_idx & 255]
                w_bg = ansi_map_8[bg_idx & 255]
            else: # 256/16 Color (Standard 4-bit)
                w_fg = ansi_map[fg_idx & 255]
                w_bg = ansi_map[bg_idx & 255]
            
            attr = (w_bg << 4) | w_fg
            win_buffer[y, x] = (attr << 16) | char_code