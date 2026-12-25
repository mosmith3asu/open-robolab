import ctypes, subprocess, sys, time
from PIL import ImageGrab
u = ctypes.windll.user32
p = subprocess.Popen([sys.executable, "-m", "open_robolab.teleoperation"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(25)
found = []
@ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
def each(h, _):
    pid = ctypes.c_ulong(); u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(pid))
    t = ctypes.create_unicode_buffer(200); u.GetWindowTextW(ctypes.c_void_p(h), t, 200)
    if u.IsWindowVisible(ctypes.c_void_p(h)): print("window", pid.value, repr(t.value))
    cls = ctypes.create_unicode_buffer(200); u.GetClassNameW(ctypes.c_void_p(h), cls, 200)
    if "SDL" in cls.value or "pygame" in cls.value.lower(): found.append(h)
    return True
u.EnumWindows(each, None)
print("demo", p.pid, "SDL windows", found, "in front:", u.GetForegroundWindow())
ImageGrab.grab().save("shot1.png")
if found:
    h = ctypes.c_void_p(found[0]); u.SetForegroundWindow(h); time.sleep(1)
    print("in front now:", u.GetForegroundWindow())
    u.keybd_event(0x41, 0x1E, 0, 0); time.sleep(1.5); u.keybd_event(0x41, 0x1E, 2, 0); time.sleep(.5)
    ImageGrab.grab().save("shot2.png")
    u.PostMessageW(h, 0x0010, None, None)
try: out, _ = p.communicate(timeout=20)
except subprocess.TimeoutExpired: p.kill(); out, _ = p.communicate(); print("KILLED")
print(out, "exit", p.returncode)

import base64
from PIL import Image
for name in ("shot1", "shot2"):
    image = Image.open(name + ".png").convert("RGB"); image.thumbnail((1100, 1100)); image.save(name + ".jpg", quality=60)
    data = base64.b64encode(open(name + ".jpg", "rb").read()).decode()
    for i in range(0, len(data), 4000): print("IMG", name, data[i:i + 4000])
