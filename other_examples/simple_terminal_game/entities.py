import numpy as np
import cv2
import random

class Sprite:
    """ Holds the pixel data for game objects. """
    def __init__(self, path=None, color=(0, 255, 0), size=(32, 32), scale=1.0):
        img = None
        # Try to load image from disk
        if path: img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        
        # Fallback: If no image found (or none provided), just make a colored rectangle.
        if img is None:
            w, h = size
            img = np.zeros((h, w, 4), dtype=np.uint8)
            img[:] = [color[0], color[1], color[2], 255] # BGR format because OpenCV is quirky
            
        # Resize if needed
        if scale != 1.0:
            w = int(img.shape[1] * scale); h = int(img.shape[0] * scale)
            img = cv2.resize(img, (w, h), interpolation=cv2.INTER_NEAREST)

        # Convert to float32 RGB for faster blending math later
        if img.shape[2] == 4:
            self.pixels = img[..., :3].astype(np.float32)[..., ::-1] # BGR->RGB
            self.alpha = img[..., 3].astype(np.float32) / 255.0
        else:
            self.pixels = img.astype(np.float32)[..., ::-1]
            self.alpha = np.ones((img.shape[0], img.shape[1]), dtype=np.float32)
        self.w = img.shape[1]; self.h = img.shape[0]

class GameObject:
    """ The generic thing that exists in the world. """
    def __init__(self, x=0, y=0):
        self.x = x; self.y = y
        self.sprite = None; self.active = True; self.tags = set()
        self.vx = 0.0; self.vy = 0.0
        self.friction = 0.0; self.speed_stat = 0.0
        self.immobile = False; self.invulnerable = False
        self.stats = {} # Generic bag of data (HP, Type, etc.)

    def update(self, dt):
        if self.immobile: return
        # Apply friction if it has any (slows down over time)
        if self.friction > 0: self.vx *= self.friction; self.vy *= self.friction
        # Move
        self.x += self.vx; self.y += self.vy

class Particle:
    """ Tiny bits of visual flair that fly around and die quickly. """
    def __init__(self, x, y, color, life):
        self.x = x; self.y = y
        self.vx = random.uniform(-50, 50); self.vy = random.uniform(-50, 50)
        self.life = life; self.color = color

class ObjectBuilder:
    """ 
    Builder Pattern.
    Instead of `GameObject(x, y, sprite, speed, friction, hp, ...)` 
    we can write legible code like `ObjectBuilder().at(x,y).sprite(...).build()`
    """
    def __init__(self): self.obj = GameObject()
    def at(self, x, y): self.obj.x = x; self.obj.y = y; return self
    def sprite(self, path=None, color=(255,255,255), size=(32,32), scale=1.0):
        self.obj.sprite = Sprite(path, color, size, scale); return self
    def physics(self, speed=0.0, friction=0.0):
        self.obj.speed_stat = speed; self.obj.friction = friction; return self
    def flag(self, name, value=True):
        if name == 'immobile': self.obj.immobile = value
        elif name == 'invulnerable': self.obj.invulnerable = value
        return self
    def stat(self, name, value): self.obj.stats[name] = value; return self
    def tag(self, tag_name): self.obj.tags.add(tag_name); return self
    def build(self): return self.obj