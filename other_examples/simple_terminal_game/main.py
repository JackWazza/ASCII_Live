import core
import entities
import graphics
import win32_api as w32
import random
import math
from entities import ObjectBuilder
import time

# ==========================================
#    ASSETS & COLORS
# ==========================================
FONT_DATA = {
    'A': [0,1,0, 1,0,1, 1,1,1, 1,0,1, 1,0,1],
    'B': [1,1,0, 1,0,1, 1,1,0, 1,0,1, 1,1,0],
    'C': [0,1,1, 1,0,0, 1,0,0, 1,0,0, 0,1,1],
    'D': [1,1,0, 1,0,1, 1,0,1, 1,0,1, 1,1,0],
    'E': [1,1,1, 1,0,0, 1,1,0, 1,0,0, 1,1,1],
    'F': [1,1,1, 1,0,0, 1,1,0, 1,0,0, 1,0,0],
    'G': [0,1,1, 1,0,0, 1,0,1, 1,0,1, 0,1,1],
    'H': [1,0,1, 1,0,1, 1,1,1, 1,0,1, 1,0,1],
    'I': [1,1,1, 0,1,0, 0,1,0, 0,1,0, 1,1,1],
    'J': [0,0,1, 0,0,1, 0,0,1, 1,0,1, 0,1,0],
    'K': [1,0,1, 1,0,1, 1,1,0, 1,0,1, 1,0,1],
    'L': [1,0,0, 1,0,0, 1,0,0, 1,0,0, 1,1,1],
    'M': [1,0,1, 1,1,1, 1,0,1, 1,0,1, 1,0,1],
    'N': [1,1,0, 1,0,1, 1,0,1, 1,0,1, 1,0,1],
    'O': [0,1,0, 1,0,1, 1,0,1, 1,0,1, 0,1,0],
    'P': [1,1,0, 1,0,1, 1,1,0, 1,0,0, 1,0,0],
    'Q': [0,1,0, 1,0,1, 1,0,1, 0,1,0, 0,0,1],
    'R': [1,1,0, 1,0,1, 1,1,0, 1,0,1, 1,0,1],
    'S': [0,1,1, 1,0,0, 0,1,0, 0,0,1, 1,1,0],
    'T': [1,1,1, 0,1,0, 0,1,0, 0,1,0, 0,1,0],
    'U': [1,0,1, 1,0,1, 1,0,1, 1,0,1, 0,1,0],
    'V': [1,0,1, 1,0,1, 1,0,1, 1,0,1, 0,1,0],
    'W': [1,0,1, 1,0,1, 1,0,1, 1,1,1, 1,0,1],
    'X': [1,0,1, 1,0,1, 0,1,0, 1,0,1, 1,0,1],
    'Y': [1,0,1, 1,0,1, 0,1,0, 0,1,0, 0,1,0],
    'Z': [1,1,1, 0,0,1, 0,1,0, 1,0,0, 1,1,1],
    ' ': [0,0,0, 0,0,0, 0,0,0, 0,0,0, 0,0,0],
    '0': [0,1,0, 1,0,1, 1,0,1, 1,0,1, 0,1,0],
    '1': [0,1,0, 1,1,0, 0,1,0, 0,1,0, 1,1,1],
    '2': [1,1,0, 0,0,1, 0,1,0, 1,0,0, 1,1,1],
    '3': [1,1,0, 0,0,1, 0,1,0, 0,0,1, 1,1,0],
    '4': [1,0,1, 1,0,1, 1,1,1, 0,0,1, 0,0,1],
    '5': [1,1,1, 1,0,0, 1,1,0, 0,0,1, 1,1,0],
    '6': [0,1,1, 1,0,0, 1,1,0, 1,0,1, 0,1,0],
    '7': [1,1,1, 0,0,1, 0,1,0, 1,0,0, 1,0,0],
    '8': [0,1,0, 1,0,1, 0,1,0, 1,0,1, 0,1,0],
    '9': [0,1,0, 1,0,1, 0,1,1, 0,0,1, 0,1,0],
    '+': [0,0,0, 0,1,0, 1,1,1, 0,1,0, 0,0,0],
    '-': [0,0,0, 0,0,0, 1,1,1, 0,0,0, 0,0,0],
    ':': [0,0,0, 0,1,0, 0,0,0, 0,1,0, 0,0,0]
}

# UPDATED COLORS: Slightly more saturated to ensure they hit the Green/Brown buckets
C_GRASS_1 = (30, 100, 30)
C_GRASS_2 = (50, 130, 50) # Was (40, 90, 40) - too grey
C_TREE_LIGHT = (60, 200, 80)
C_TREE_DARK  = (20, 120, 40)
C_WOOD = (160, 100, 50) # Brighter Brown
C_BERRY = (255, 60, 100)
C_UI_BG = (20, 20, 30)
C_UI_BORDER = (100, 100, 120)
C_TEXT = (255, 255, 255)

class SurvivalGame(core.Engine):
    def __init__(self):
        super().__init__()
        self.world_w = 2500; self.world_h = 2500
        
        self.mode = "START_SCREEN"
        self.intro_timer = 0.0
        self.shake = 0.0
        
        self.current_font_size = 4
        self.zoom_cooldown = 0.0
        
        self.cooldown = 0.0
        self.damage_timer = 0.0
        
        self.day_timer = 0.0
        self.day_duration = 40.0
        self.day_count = 1
        self.time_of_day = "Day"
        
        # Player (Bright Yellow/Orange)
        self.player = ObjectBuilder().at(1250, 1250) \
            .sprite(color=(255, 180, 40), size=(20, 20)) \
            .physics(speed=180.0, friction=0.82) \
            .stat("health", 100).stat("hunger", 100).stat("cold", 0) \
            .stat("wood", 0).stat("food", 0).tag("player").build()
        self.add(self.player)
        
        self.fireflies = [] 
        for _ in range(60): 
            self.fireflies.append([random.randint(0, self.world_w), random.randint(0, self.world_h), random.random()*10])

        self._gen_world()
        
    def _gen_world(self):
        print("PRESS 'CTRL -' and 'CTRL +' to scale the app to the correct size.")
        time.sleep(3)
        print("Building World...")
        
        # 1. Ground - Patches of Green
        for _ in range(2000):
            x, y = random.randint(0, self.world_w), random.randint(0, self.world_h)
            self.add(ObjectBuilder().at(x, y).sprite(color=C_GRASS_2, size=(12, 12))
                     .flag("immobile").tag("deco").build())
        
        # 2. Rocks - Light Blue/Grey
        for _ in range(80):
            x, y = random.randint(0, self.world_w), random.randint(0, self.world_h)
            self.add(ObjectBuilder().at(x, y).sprite(color=(90, 100, 110), size=(18, 14))
                     .flag("immobile").tag("deco").build())

        # 3. Trees
        for _ in range(300):
            x, y = random.randint(0, self.world_w), random.randint(0, self.world_h)
            # Trunk
            self.add(ObjectBuilder().at(x+10, y+40).sprite(color=C_WOOD, size=(8, 16))
                     .flag("immobile").tag("deco").build())
            # Leaves
            self.add(ObjectBuilder().at(x, y).sprite(color=C_TREE_LIGHT, size=(28, 50))
                .flag("immobile").stat("hp", 4).stat("type", "tree").tag("resource").build())

        # 4. Berries
        for _ in range(120):
            x, y = random.randint(0, self.world_w), random.randint(0, self.world_h)
            self.add(ObjectBuilder().at(x, y).sprite(color=C_BERRY, size=(14, 14))
                .flag("immobile").stat("hp", 1).stat("type", "berry").tag("resource").build())
        
        # 5. Wolves
        for _ in range(15): self.spawn_wolf()

    def spawn_wolf(self):
        x, y = random.randint(0, self.world_w), random.randint(0, self.world_h)
        self.add(ObjectBuilder().at(x, y).sprite(color=(140, 130, 130), size=(24, 16))
            .physics(speed=20.0, friction=0.9).stat("hp", 25).stat("dmg", 5)
            .tag("enemy").tag("wolf").build())

    def update(self, dt):
        if self.zoom_cooldown > 0: self.zoom_cooldown -= dt
        if w32.is_key_pressed(w32.VK_OEM_MINUS) and self.zoom_cooldown <= 0:
            self.current_font_size = max(2, self.current_font_size - 1)
            w32.set_font_size(self.current_font_size)
            self.zoom_cooldown = 0.1
        if w32.is_key_pressed(w32.VK_OEM_PLUS) and self.zoom_cooldown <= 0:
            self.current_font_size = min(32, self.current_font_size + 1)
            w32.set_font_size(self.current_font_size)
            self.zoom_cooldown = 0.1

        if self.mode == "START_SCREEN":
            self.update_start_screen(dt)
        elif self.mode == "INTRO":
            self.update_intro(dt)
        else:
            self.update_game(dt)

        if self.shake > 0:
            self.shake = max(0, self.shake - 10 * dt)
            off_x = random.uniform(-self.shake, self.shake)
            off_y = random.uniform(-self.shake, self.shake)
            self.camera.x += off_x
            self.camera.y += off_y

        for obj in self.objects: obj.update(dt)

    def update_start_screen(self, dt):
        self.camera.x += 15 * dt
        self.camera.y += 8 * dt
        if w32.is_key_pressed(w32.VK_SPACE):
            self.mode = "INTRO"
            self.intro_timer = 0.0

    def update_intro(self, dt):
        self.intro_timer += dt
        t = self.intro_timer
        cx, cy = 1250, 1250
        self.camera.x += (cx - self.camera.x) * 0.1
        self.camera.y += (cy - self.camera.y) * 0.1
        self.darkness = 0.7
        angle = t * 2.5
        self.lights = [
            [cx + math.cos(angle)*250, cy + math.sin(angle)*250, 400.0, 255, 50, 50],
            [cx + math.cos(angle+2)*250, cy + math.sin(angle+2)*250, 400.0, 50, 255, 50],
            [cx + math.cos(angle+4)*250, cy + math.sin(angle+4)*250, 400.0, 50, 50, 255]
        ]
        if t > 4.5:
            self.mode = "GAME"
            self.shake = 8.0
            self.darkness = 0.0

    def update_game(self, dt):
        sw, sh, _, _ = w32.get_console_info()
        self.camera.update(self.player.x, self.player.y, sw*2, sh*4)
        
        prev_day_idx = int(self.day_timer / self.day_duration)
        self.day_timer += dt
        cur_day_idx = int(self.day_timer / self.day_duration)
        
        if cur_day_idx > prev_day_idx:
            self.day_count += 1
            self.player.stats['health'] = min(100, self.player.stats['health'] + 20)
            
        prog = (self.day_timer % self.day_duration) / self.day_duration
        if prog < 0.5: self.time_of_day = "Day"; self.darkness = 0.0
        elif prog < 0.6: self.time_of_day = "Dusk"; self.darkness = (prog-0.5)*5.0
        elif prog < 0.9: self.time_of_day = "Night"; self.darkness = 0.95
        else: self.time_of_day = "Dawn"; self.darkness = 0.95 - ((prog-0.9)*10.0)

        acc = self.player.speed_stat * dt
        if w32.is_key_pressed(w32.VK_W): self.player.vy -= acc
        if w32.is_key_pressed(w32.VK_S): self.player.vy += acc
        if w32.is_key_pressed(w32.VK_A): self.player.vx -= acc
        if w32.is_key_pressed(w32.VK_D): self.player.vx += acc
        
        if self.cooldown > 0: self.cooldown -= dt
        if self.damage_timer > 0: self.damage_timer -= dt
        
        if w32.is_key_pressed(w32.VK_SPACE) and self.cooldown <= 0:
            self.handle_action(); self.cooldown = 0.25

        p = self.player
        p.stats['hunger'] = max(0, p.stats['hunger'] - 0.7 * dt)
        cold_rate = 1.0 if self.darkness < 0.5 else 4.0
        p.stats['cold'] = max(0, p.stats['cold'] + cold_rate * dt)
        
        self.lights = [[p.x, p.y, 380.0, 255, 200, 150]] 
        
        if self.darkness > 0.5:
            for f in self.fireflies:
                f[0] += math.cos(self.day_timer + f[2]) * 20 * dt
                f[1] += math.sin(self.day_timer + f[2]) * 20 * dt
                if f[0] < self.camera.x - sw: f[0] += sw*2
                if f[0] > self.camera.x + sw: f[0] -= sw*2
                if f[1] < self.camera.y - sh: f[1] += sh*2
                if f[1] > self.camera.y + sh: f[1] -= sh*2
                
                intensity = (math.sin(self.day_timer * 4 + f[2]) + 1) * 0.5
                if intensity > 0.4:
                    self.lights.append([f[0], f[1], 45.0, 150, 255, 100])

        near_fire = False
        for obj in self.objects:
            if not obj.active: continue
            
            if "resource" in obj.tags:
                if obj.stats['type'] == 'tree': self.lights.append([obj.x, obj.y, 80.0, 20, 50, 20])
                elif obj.stats['type'] == 'berry': self.lights.append([obj.x, obj.y, 60.0, 80, 20, 50])
            
            if "fire" in obj.tags:
                flicker = random.randint(200, 255)
                self.lights.append([obj.x, obj.y, 350.0, flicker, 140, 40])
                if math.hypot(obj.x - p.x, obj.y - p.y) < 220: near_fire = True
            
            if "wolf" in obj.tags:
                d = math.hypot(obj.x - p.x, obj.y - p.y)
                if d < 350:
                    obj.vx += ((p.x-obj.x)/d)*obj.speed_stat*dt
                    obj.vy += ((p.y-obj.y)/d)*obj.speed_stat*dt
                    if d < 30 and self.damage_timer <= 0:
                        p.stats['health'] -= 10
                        self.shake = 3.0 
                        self.spawn_particles(p.x, p.y, (255, 0, 0), 8)
                        self.damage_timer = 0.5
                        knock = 200
                        p.vx += ((p.x-obj.x)/d)*knock
                        p.vy += ((p.y-obj.y)/d)*knock

        if near_fire: p.stats['cold'] = max(0, p.stats['cold'] - 40 * dt)
        if p.stats['hunger']<=0 or p.stats['cold']>=100: p.stats['health'] -= 3 * dt

    def handle_action(self):
        p = self.player
        hit = False
        for obj in self.objects:
            if "enemy" in obj.tags and obj.active:
                if math.hypot(obj.x-p.x, obj.y-p.y) < 90:
                    obj.stats['hp'] -= 10
                    self.spawn_particles(obj.x, obj.y, (255, 80, 80), 15)
                    self.shake = 2.0 
                    obj.vx += (obj.x-p.x)*8; obj.vy += (obj.y-p.y)*8
                    hit = True
                    if obj.stats['hp'] <= 0:
                        obj.active = False
                        self.shake = 5.0 
                        self.spawn_particles(obj.x, obj.y, (200, 0, 0), 40)
                        p.stats['food'] += 3
        if hit: return
        closest = None; min_d = 80
        for obj in self.objects:
            if "resource" in obj.tags and obj.active:
                d = math.hypot(obj.x - p.x, obj.y - p.y)
                if d < min_d: min_d = d; closest = obj
        if closest:
            closest.stats['hp'] -= 1
            self.spawn_particles(closest.x, closest.y, (200, 200, 180), 5)
            if closest.stats['hp'] <= 0:
                closest.active = False
                self.shake = 1.0
                t = closest.stats['type']
                if t == 'tree': 
                    p.stats['wood'] += 8
                    self.spawn_particles(closest.x, closest.y, C_TREE_LIGHT, 20)
                elif t == 'berry': 
                    p.stats['food'] += 4; p.stats['hunger'] = min(100, p.stats['hunger']+25)
                    self.spawn_particles(closest.x, closest.y, C_BERRY, 15)
        elif p.stats['wood'] >= 5:
            p.stats['wood'] -= 5
            self.add(ObjectBuilder().at(p.x+40, p.y).sprite(color=(255, 140, 0), size=(30, 30))
                .flag("immobile").tag("fire").build())
            self.spawn_particles(p.x+40, p.y, (255, 200, 0), 25)

    def draw_pixel_text(self, canvas, text, start_x, start_y, scale, r, g, b):
        cursor_x = start_x
        for char in text:
            char = char.upper()
            if char in FONT_DATA:
                data = FONT_DATA[char]
                for i in range(15):
                    if data[i] == 1:
                        dx = (i % 3) * scale
                        dy = (i // 3) * scale
                        graphics.draw_rect(canvas, cursor_x + dx, start_y + dy, scale, scale, r, g, b)
            cursor_x += 4 * scale

    def draw_ui(self, canvas):
        sw, sh, _, _ = w32.get_console_info()
        gw = sw * 2; gh = sh * 4
        
        if self.mode == "START_SCREEN":
            cx, cy = gw // 2, gh // 2
            
            t_text = "BLOCKY BLOCKS"
            t_scale = 10
            t_w = len(t_text) * 4 * t_scale
            self.draw_pixel_text(canvas, t_text, cx - t_w//2 + 6, cy - 80 + 6, t_scale, 20, 20, 20)
            self.draw_pixel_text(canvas, t_text, cx - t_w//2, cy - 80, t_scale, 60, 255, 80)
            
            pulse = (math.sin(time.perf_counter() * 5) + 1) * 0.5
            p_col = int(100 + pulse * 155)
            p_text = "PRESS SPACE TO START"
            p_scale = 5
            p_w = len(p_text) * 4 * p_scale
            self.draw_pixel_text(canvas, p_text, cx - p_w//2, cy + 40, p_scale, p_col, p_col, p_col)
            
            panel_w, panel_h = 400, 80
            px, py = cx - panel_w//2, cy + 100
            graphics.draw_box(canvas, px, py, panel_w, panel_h, C_UI_BG, C_UI_BORDER)
            
            i_text = "CTRL - / CTRL + TO RESIZE"
            self.draw_pixel_text(canvas, i_text, px + 20, py + 25, 4, 180, 180, 180)
            return

        if self.mode == "INTRO": return

        graphics.draw_box(canvas, 10, 10, 220, 90, C_UI_BG, C_UI_BORDER)
        
        p = self.player
        y = 25
        
        def draw_bar(val, max_v, r, g, b, label):
            self.draw_pixel_text(canvas, label, 20, y, 2, 200, 200, 200)
            graphics.draw_rect(canvas, 50, y, 160, 8, 40, 40, 40)
            fill = int(160 * (val / max_v))
            if fill > 0: graphics.draw_rect(canvas, 50, y, fill, 8, r, g, b)
        
        hp_col = (220, 40, 40)
        if self.damage_timer > 0.2: hp_col = (255, 255, 255)
        
        draw_bar(p.stats['health'], 100, hp_col[0], hp_col[1], hp_col[2], "HP"); y+=25
        draw_bar(p.stats['hunger'], 100, 220, 160, 40, "FD"); y+=25
        draw_bar(p.stats['cold'], 100, 60, 180, 255, "CL"); y+=25

        panel_w = 200
        dx = gw - panel_w - 20
        graphics.draw_box(canvas, dx, 10, panel_w, 60, C_UI_BG, C_UI_BORDER)
        
        day_str = f"DAY {self.day_count}"
        self.draw_pixel_text(canvas, day_str, dx + 20, 25, 4, 255, 255, 255)
        
        bar_w = 160
        prog = (self.day_timer % self.day_duration) / self.day_duration
        marker_x = int(dx + 20 + (prog * bar_w))
        graphics.draw_rect(canvas, dx + 20, 50, bar_w, 4, 80, 80, 80)
        
        if 0.2 < prog < 0.7:
             graphics.draw_rect(canvas, marker_x, 46, 8, 12, 255, 220, 0)
        else:
             graphics.draw_rect(canvas, marker_x, 46, 8, 12, 100, 100, 255)

        iy = gh - 80
        graphics.draw_box(canvas, 10, iy, 200, 70, C_UI_BG, C_UI_BORDER)
        
        graphics.draw_rect(canvas, 25, iy+15, 15, 15, 160, 100, 50)
        w_txt = f"{p.stats['wood']}"
        self.draw_pixel_text(canvas, w_txt, 50, iy+15, 3, 255, 255, 255)
        
        graphics.draw_rect(canvas, 25, iy+45, 15, 15, 255, 60, 100)
        f_txt = f"{p.stats['food']}"
        self.draw_pixel_text(canvas, f_txt, 50, iy+45, 3, 255, 255, 255)

if __name__ == "__main__":
    game = SurvivalGame()
    game.run()