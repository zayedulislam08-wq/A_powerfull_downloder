import ctypes
from PIL import Image, ImageDraw, ImageFont

def make_icon():
    # Make a 256x256 image
    # A sleek dark rounded background with a green neon "PD" or Lightning motif
    img = Image.new('RGBA', (256, 256), color=(25, 30, 40, 255))
    d = ImageDraw.Draw(img)
    
    # Outer bright border
    d.rounded_rectangle([(10, 10), (246, 246)], radius=40, outline=(0, 255, 136, 255), width=8)
    
    # Inner shape (Abstract Lightning / Down arrow mix)
    # Bright neon green
    fill_color = (0, 255, 136, 255)
    
    # Draw a stylized lightning-bolt / fast download arrow
    poly = [
        (130, 40),   # top center-right
        (70, 140),   # mid left
        (120, 140),  # mid inner
        (110, 220),  # bottom tip
        (180, 110),  # mid right
        (130, 110)   # mid inner right
    ]
    d.polygon(poly, fill=fill_color)

    # Save as ICO
    img.save("icon.ico", format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)])
    print("New unique icon.ico generated.")

try:
    make_icon()
except ImportError:
    import subprocess
    import sys
    print("Installing Pillow...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
    make_icon()
