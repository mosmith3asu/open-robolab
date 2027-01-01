"""Does by hand what the guide asks a person to do: runs the guide's own start command, then sends real key
presses to the window, and takes pictures of the screen. TEMPORARY, for the test of the guide."""
import base64, re, subprocess, sys, threading, time
WIN = sys.platform == "win32"
demo, command, out = sys.argv[1], sys.argv[2], sys.argv[3]
def sh(*a): return subprocess.run(a, capture_output=True, text=True).stdout.strip()

if WIN:
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_void_p]
    u.VkKeyScanW.argtypes = [wintypes.WCHAR]; u.VkKeyScanW.restype = ctypes.c_short
    VK = {"Return": 0x0D, "Escape": 0x1B, "Down": 0x28, "space": 0x20}
    def vk(k): return VK.get(k) or u.VkKeyScanW(k) & 0xFF
    def key(k, down): u.keybd_event(vk(k), u.MapVirtualKeyW(vk(k), 0), (0 if down else 2) | (1 if k == "Down" else 0), None)
    def windows():
        found = []
        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def each(h, _):
            t, c = ctypes.create_unicode_buffer(200), ctypes.create_unicode_buffer(200)
            u.GetWindowTextW(h, t, 200); u.GetClassNameW(h, c, 200)
            if u.IsWindowVisible(h) and t.value: found.append((h, c.value, t.value))
            return True
        u.EnumWindows(each, 0); return found
    def find(): return next((h for h, c, t in windows() if "SDL" in c or "pygame" in c.lower()), None)
    def click(h):  # a real click on the window's title bar
        r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        u.SetForegroundWindow(h); u.SetCursorPos(r.left + 400, r.top + 12)
        u.mouse_event(2, 0, 0, 0, None); u.mouse_event(4, 0, 0, 0, None); time.sleep(.5)
        print("window in front:", u.GetForegroundWindow() == h)
    def aside(h): u.SetWindowPos(h, 0, 0, 0, 0, 0, 1) if demo == 'vla_demo' else u.SetWindowPos(h, 0, -330, 0, 0, 0, 1)
    def close(h): u.PostMessageW(h, 0x10, 0, 0)
    def browser(mode):  # 6 minimizes, 9 restores
        for h, c, t in windows():
            if "Edge" in t: u.ShowWindow(h, mode)
    def shot(name):
        subprocess.run(["powershell", "-c", "Add-Type -A System.Windows.Forms,System.Drawing; $b=[Windows.Forms.Screen]::PrimaryScreen.Bounds; $i=New-Object Drawing.Bitmap $b.Width,$b.Height; [Drawing.Graphics]::FromImage($i).CopyFromScreen(0,0,0,0,$i.Size); $i.Save('%s\\%s.png')" % (out, name)])
else:
    def key(k, down): sh("xdotool", "keydown" if down else "keyup", k)
    def windows(): return sh("wmctrl", "-l").splitlines()
    def find(): return next((l.split()[0] for l in windows() if "Open RoboLab" in l and "robolab.git" not in l), None)
    def click(h): sh("xdotool", "windowraise", h); sh("xdotool", "mousemove", "--window", h, "200", "20", "click", "1"); time.sleep(.5)
    def aside(h): sh("xdotool", "windowmove", h, "0", "0")
    def close(h): sh("wmctrl", "-i", "-c", str(h))
    def shot(name): sh("import", "-window", "root", f"{out}/{name}.png")

def hold(k, seconds):
    key(k, True); time.sleep(seconds); key(k, False); time.sleep(.5)
def typed(text):
    for c in text: k = {" ": "space"}.get(c, c); key(k, True); time.sleep(.03); key(k, False); time.sleep(.03)
    key("Return", True); time.sleep(.05); key("Return", False)

print(">", command, flush=True)
began = time.time()
p = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
lines = []
def pump():
    for line in p.stdout: lines.append(line); print(f"{time.time() - began:6.1f} | {line}", end="", flush=True)
reader = threading.Thread(target=pump); reader.start()
def wait(text, seconds, count=1):
    end = time.time() + seconds
    while time.time() < end and p.poll() is None:
        if sum(bool(re.search(text, l)) for l in lines) >= count: return True
        time.sleep(.2)
    print(f"NEVER SEEN: {text}", flush=True); return False

ok = wait("Click the controls window", 600)
time.sleep(12)  # the browser opens
h = find(); print("windows:", windows(), "ours:", h, flush=True)
shot(demo + "-1-start")
if h and demo == "teleoperation":
    aside(h); click(h)
    def look(name):
        if WIN: browser(9); time.sleep(8)
        else: time.sleep(1)
        shot(demo + name)
        if WIN: browser(6); time.sleep(2); click(h)
    if WIN: browser(6); time.sleep(2); click(h)  # drawing the page takes this machine's whole processor
    for k, t in (("a", .51), ("w", .40), ("f", 1.6), ("c", 1.0), ("r", .6)): hold(k, t)
    look("-2-lifted")
    for k, t in (("w", .5), ("f", 1.2), ("o", 1.0), ("r", .8)): hold(k, t)
    look("-3-placed")
elif h:
    aside(h); click(h)
    if WIN: browser(6); click(h)  # this machine draws the page with the processor, which leaves nothing for the model
    ok &= wait("^Ready", 600)
    for i, text in enumerate(("put the red block on the yellow square", "put the blue cylinder on the yellow square"), 1):
        typed(text)
        ok &= wait("^Scene", 10, i)
        
        ok &= wait("^(Done|Gave up|Not done)", 500, i)
        if WIN: browser(9); time.sleep(6); aside(h)
        time.sleep(1); shot(f"{demo}-{2 * i + 1}-end")
        if WIN: browser(6); click(h)
if h: close(h)
try: p.wait(60 if h else 1)
except subprocess.TimeoutExpired: p.kill(); print("KILLED"); ok = False
reader.join(10)
print("exit", p.returncode, "operator ok:", bool(ok and h))
sys.stdout.flush(); import os
os._exit(0 if ok and h and p.returncode == 0 else 1)  # the browser may still hold the output open
