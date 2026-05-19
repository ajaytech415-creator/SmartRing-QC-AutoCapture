# -*- coding: utf-8 -*-
"""
SmartRingQC -- Full Camera Diagnostic v2
Probes MSMF + DSHOW backends and lists DirectShow device names.
Run:  python camera_diag.py
"""
import sys, cv2, time, subprocess

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

TARGET_W, TARGET_H = 3840, 2160
FOURCC_MJPG = cv2.VideoWriter_fourcc(*'MJPG')

SEP = "=" * 64

def probe_camera(idx, backend, backend_name):
    cap = cv2.VideoCapture(idx, backend)
    if not cap.isOpened():
        cap.release()
        return None

    # FOURCC before width/height — DirectShow/MSMF requirement
    cap.set(cv2.CAP_PROP_FOURCC,      FOURCC_MJPG)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  TARGET_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, TARGET_H)
    cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)
    time.sleep(0.4)

    drv_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    drv_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    # flush warm-up frames
    for _ in range(10):
        cap.read()

    real_w, real_h = 0, 0
    ret, frame = cap.read()
    if ret:
        real_h, real_w = frame.shape[:2]
    cap.release()

    return (idx, backend_name, drv_w, drv_h, real_w, real_h)


def list_dshow_devices():
    """Use PowerShell to list all DirectShow video device friendly names."""
    ps_cmd = (
        "Get-PnpDevice -Class Camera -Status OK | "
        "Select-Object -ExpandProperty FriendlyName"
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-Command", ps_cmd],
            stderr=subprocess.DEVNULL,
            timeout=8
        ).decode('utf-8', errors='replace').strip()
        return [l.strip() for l in out.splitlines() if l.strip()]
    except Exception:
        return []


def probe_by_name(name):
    cap = cv2.VideoCapture(f"video={name}", cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap.release()
        return None
    cap.set(cv2.CAP_PROP_FOURCC,      FOURCC_MJPG)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  TARGET_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, TARGET_H)
    cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)
    for _ in range(10):
        cap.read()
    real_w, real_h = 0, 0
    ret, frame = cap.read()
    if ret:
        real_h, real_w = frame.shape[:2]
    cap.release()
    return (real_w, real_h)


# ── 1. Index probe ─────────────────────────────────────────────────────────────
print(SEP)
print("  SmartRingQC  |  Camera Diagnostic v2")
print(SEP)
print("\n[1] Probing by INDEX — MSMF + DSHOW backends\n")

all_results = []
for idx in range(8):
    for backend, bname in [(cv2.CAP_MSMF, "MSMF"), (cv2.CAP_DSHOW, "DSHOW")]:
        r = probe_camera(idx, backend, bname)
        if r:
            idx_, bn, dw, dh, rw, rh = r
            tag = "[4K OK!]" if rw == 3840 else f"[{rw}x{rh}]"
            print(f"  idx={idx_}  {bn:<6}  driver={dw}x{dh}  actual={rw}x{rh}  {tag}")
            all_results.append(r)

if not all_results:
    print("  No cameras found by index.")

# ── 2. Device name probe ────────────────────────────────────────────────────────
print(f"\n[2] DirectShow device names (via PowerShell)\n")
names = list_dshow_devices()
if names:
    for n in names:
        r = probe_by_name(n)
        if r:
            rw, rh = r
            tag = "[4K OK!]" if rw == 3840 else f"[{rw}x{rh}]"
            print(f"  Name: \"{n}\"  actual={rw}x{rh}  {tag}")
        else:
            print(f"  Name: \"{n}\"  [could not open]")
else:
    print("  (PowerShell returned no devices)")

# ── 3. Summary ─────────────────────────────────────────────────────────────────
print(f"\n{SEP}")
print("  SUMMARY")
print(SEP)

best = [(r, n) for r in all_results if r[4] > 0 for n in [f"idx={r[0]} {r[1]}"]]
if best:
    best_sorted = sorted(best, key=lambda x: x[0][4]*x[0][5], reverse=True)
    top = best_sorted[0]
    r = top[0]
    print(f"  Best camera: idx={r[0]}  backend={r[1]}  {r[4]}x{r[5]}")
    if r[4] == 3840:
        print("  4K CONFIRMED -- use this index & backend in dashboard.py")
    else:
        print("  WARNING: No camera delivered 4K frames.")
        print("  Check: USB 3.0 port, capture card driver, 4K cable")
else:
    print("  No usable camera found.")

print(SEP)
input("\nPress ENTER to exit...")
