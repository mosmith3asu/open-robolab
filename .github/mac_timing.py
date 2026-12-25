import ctypes, sys, time
now = time.perf_counter
lib = ctypes.CDLL(None)
lib.qos_class_self.restype = ctypes.c_uint
def pct(x):
    x = sorted(x); return f"typical {1e3*x[len(x)//2]:.2f} ms, 1% {1e3*x[int(.99*len(x))]:.2f}, worst {1e3*x[-1]:.2f} (n={len(x)})"
def sleeps(wait, seconds=2.5):
    out, end = [], now() + seconds
    while now() < end:
        t = now(); wait(t + .005); out.append(now() - t - .005)
    return pct(out)
def plain(due): time.sleep(max(0, due - now()))
def spin(due):
    while now() < due: pass
def yielding(due):
    while now() < due: time.sleep(0)
def hybrid(due):
    time.sleep(max(0, due - now() - .002)); spin(due)
def work():
    out, end = [], now() + 1
    while now() < end:
        t = now(); sum(range(20000)); out.append(now() - t)
    return pct(out)
def report(label):
    print(f"\n== {label}, qos 0x{lib.qos_class_self():x}")
    print("late, sleep  ", sleeps(plain)); print("late, spin   ", sleeps(spin))
    print("late, yield  ", sleeps(yielding)); print("late, hybrid ", sleeps(hybrid)); print("fixed work   ", work(), flush=True)
def raise_qos():
    print("set qos ->", lib.pthread_set_qos_class_self_np(ctypes.c_uint(0x21), ctypes.c_int(0)), flush=True)
if len(sys.argv) == 1:
    report("as started"); raise_qos(); report("user interactive")
else:
    raise_qos()
    from open_robolab.sim import check_arm
    print("exit", check_arm.main([]))
