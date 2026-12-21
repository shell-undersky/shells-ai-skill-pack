"""Wait for the PNGs of h.shots() and glue them into one sheet (one Read instead of N).
Usage: python shots_sheet.py <shots_dir> <count> [sheet.png] [timeout_s]   (needs Pillow; empty the dir before h.shots)"""
import glob, os, sys, time
from PIL import Image

d, n = sys.argv[1], int(sys.argv[2])
out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(d, '..', 'sheet.png')
limit = float(sys.argv[4]) if len(sys.argv) > 4 else 150
t = time.time()
while len(glob.glob(os.path.join(d, '*.png'))) < n and time.time() - t < limit:
    time.sleep(1)
time.sleep(1.5)  # let the last file finish writing
files = sorted(glob.glob(os.path.join(d, '*.png')))
print(len(files), 'of', n, [os.path.basename(f) for f in files])
if not files:
    sys.exit(1)
sheet = Image.new('RGB', (1600, 450 * ((len(files) + 1) // 2)))
for i, f in enumerate(files):
    sheet.paste(Image.open(f).convert('RGB').resize((800, 450)), (800 * (i % 2), 450 * (i // 2)))
sheet.save(out)
print(os.path.abspath(out))
