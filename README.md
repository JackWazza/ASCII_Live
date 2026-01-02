# ASCII_Live!

> **"Why watch videos in crisp 4K when the *`Terminal`* exists?"**

*Note: For optimal frame rates, use the new Windows Terminal or a GPU-accelerated console.*

Not just an ASCII converter. A high-performance, real-time video engine built to exploit the Windows Console Host. Shrinks the terminal font to microscopic sizes (2 pixels high), hijacks the output buffer, and renders video streams using Braille patterns, ANSI blocks, and 3D color quantization.

Can run at **60+ FPS** at resolutions nearing standard definition video. Supports live window capture, YouTube streaming, and local files. Transforms the terminal into a mid-fidelity crappy CRT.

---

## The Philosophy of Fidelity

Working with limited bandwidth (text characters) requires visual trickery to perceive a high-quality image. Three pillars of perception are prioritized:

1.  **Character Density (Spatial Resolution):**
    Since standard ASCII is clunky, **Braille Unicode characters (U+2800)** are utilized instead. A single terminal cell typically represents 1 "pixel." Braille transforms 1 cell into a **2x4 grid of sub-pixels**, effectively doubling horizontal resolution and quadrupling vertical resolution.

2.  **Motion (Temporal Smoothing):**
    Static ASCII usually resembles noise. At 30-60 frames per second, the visual cortex smooths jagged edges, so "Noise" can become "texture." Framerate is prioritized above all else to maintain this illusion of continuity.

3.  **Color (Depth & Contrast):**
    Color mapping provides depth cues even at low resolution. 24-bit RGB video data is mapped to the 4-bit (16-color) Windows console palette using a custom 3D lookup cube to add extra contrast.

---

## Under the Hood: Technical Architecture

Standard Python `print()` calls are orders of magnitude too slow, and can cause flickering.. so a better solution was required.

### 1. The "Shrink" (Win32 API)
This calls `SetCurrentConsoleFontEx` via `ctypes` to force terminal font size down to **2px height**. Turns the console window into a high-density canvas, enabling hundreds of columns and lines on a standard terminal window.

### 2. JIT Compilation (via Numba)
Python loops stink at pixel manipulation. **Numba (@jit)** compiles the rendering kernel into optimized machine code (utilizing SIMD instructions). This enables:
* Iteration over ~900,000 source pixels per frame.
* Calculation of luminance and bitwise shifts for Braille masking.
* Data packing into C-structs in milliseconds.

### 3. Raw Buffer Injection (The "64KB+" Payload)
Bypasses standard output streams (`stdout`) entirely.
* Constructs a massive `numpy` buffer of `uint32` integers.
* Uses "type punning" to cast this buffer directly to a pointer compatible with the Windows `CHAR_INFO` structure.
* Blasts the **entire frame buffer**—often exceeding **100KB-300KB of raw data**—directly into video memory in a **single system call** via `WriteConsoleOutputW`. This minimizes kernel-mode context switching overhead.

### 4. O(1) Color Quantization
Calculating the Eeuclidean color distance for every pixel in every frame would make the CPU commit seppuku. To prevent this the program, utilizes a pre-calculated **64x64x64 lookup table (The Color Cube)**.
* **Input:** 24-bit RGB pixel.
* **Process:** Bit-shift RGB values to 6-bit integers.
* **Output:** Instant O(1) retrieval of the nearest 4-bit ANSI color attribute.

---

## Controls

Interactive rendering allows mixing visuals live to find the balance between "Noise" and "Recognizable Video."

| Key | Function | Description |
| :--- | :--- | :--- |
| **M** | **Cycle Modes** | Switch between Hybrid, Braille, ASCII, Visual, ColorO, and Blocks. |
| **P** | **Cycle Palette** | **256** (Full), **16** (Standard), **8** (Retro/Reduced). |
| **B** | **Toggle BG** | Turn background rendering on/off (Transparency mode). |
| **N** | **Toggle B/W** | Force grayscale mode (often looks cleaner/sharper). |
| **U / J** | Brightness | Increase / Decrease brightness. |
| **I / K** | Contrast | Increase / Decrease contrast (essential for ASCII). |
| **O / L** | Detail Thresh | Adjust aggressiveness of "Hybrid" mode switch to Braille. |
| **R** | Reset | Reset all FX to default. |

---

## Render Modes

* **Hybrid (Default):** Smartest mode. Uses solid blocks for low-variance areas (skies, walls) and switches to Braille characters for high-detail areas (edges, text).
* **Braille:** Forces the 2x4 sub-pixel grid everywhere. Highest "perceived" resolution.
* **Visual:** Analyzes the 8 pixels in a cell to recreate shape using foreground/background color combinations.
* **ASCII:** Classic. Maps brightness to a density ramp (`$@B%8&WM#*...`). Lower fidelity, classic aesthetic.
* **ColorO:** Renders image using bubbles ('O'). Purely stylistic.
* **Blocks:** Uses full `\u2588` blocks. Reduces resolution to grid size, but provides solid color representation.

---

## Usage

1.  **Install Requirements:**
    ```bash
    .\Install_Requirements.bat
    ```

    ```bash
    pip install -r requirements.txt
    ```
2.  **Run:**
    ```bash
    python main.py
    ```
3.  **Select Source:**
    * **1. File:** Local video path.
    * **2. YouTube:** Paste a URL (requires `yt-dlp`).
    * **3. Window:** Type exact title of an open window for live capture.

---
*Key Words: Ascii, image to ascii, video to ascii, fast console text rendering, command prompt, powershell, terminal, realtime video conversion*