import base64, glob, sys
from PIL import Image
for f in sorted(glob.glob(sys.argv[1] + "/*.png")):
    i = Image.open(f).convert("RGB"); i.thumbnail((1000, 1000)); i.save("t.jpg", quality=55)
    d = base64.b64encode(open("t.jpg", "rb").read()).decode(); n = f.replace("\\", "/").split("/")[-1][:-4]
    for k in range(0, len(d), 4000): print("IMG", n, d[k:k + 4000])
