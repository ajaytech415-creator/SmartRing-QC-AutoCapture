import cv2
import os
import time
import numpy as np
from datetime import datetime

# Adjust import scope for runtime
try:
    from app import db_handler, excel_writer
except ImportError:
    import db_handler
    import excel_writer

# ── Image quality constants ───────────────────────────────────────────────────
CAP_WIDTH    = 3840          # 4K horizontal
CAP_HEIGHT   = 2160          # 4K vertical
# ─────────────────────────────────────────────────────────────────────────────


class CaptureEngine:
    def __init__(self):
        self.camera_id = 0
        try:
            from app.paths import get_captures_dir
        except ImportError:
            from paths import get_captures_dir
        self.wait_dir = os.path.join(get_captures_dir(), 'WAITING')
        os.makedirs(self.wait_dir, exist_ok=True)
        
    def start(self):
        # ── Open camera with DirectShow for MJPEG 4K support ─────────────────
        # Use MSMF — confirmed by camera_diag.py to deliver 3840x2160
        cap = cv2.VideoCapture(self.camera_id, cv2.CAP_MSMF)

        if not cap.isOpened():
            print("[CaptureEngine] ERROR: Could not open camera.")
            return

        # ⚠ ORDER IS CRITICAL: set FOURCC first, THEN width/height
        # Without MJPEG the USB capture card falls back to raw YUYV → 1080p cap
        cap.set(cv2.CAP_PROP_FOURCC,      cv2.VideoWriter_fourcc(*'MJPG'))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAP_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAP_HEIGHT)
        cap.set(cv2.CAP_PROP_FPS,          30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)   # always read freshest frame

        # Flush warm-up frames — capture cards send low-res init frames first
        print("[CaptureEngine] Flushing warm-up frames…")
        for _ in range(10):
            cap.read()

        # Report the ACTUAL negotiated resolution from the real frame
        ret, probe = cap.read()
        if ret:
            real_h, real_w = probe.shape[:2]
            print(f"[CaptureEngine] ✅ Live feed: {real_w}×{real_h}")
            if real_w < 3840:
                print(f"[CaptureEngine] ⚠  WARNING: Driver negotiated {real_w}×{real_h}, not 4K.")
                print("                   Check capture card USB port (use USB 3.0) and driver.")
        else:
            print("[CaptureEngine] ⚠  Could not read probe frame.")

        print("Capture Engine started. Focus on the 'Live Feed' window and press SPACE to capture.")
        
        while True:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.1)
                continue
                
            cv2.imshow('Live Microscope Feed', frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == 32:  # Spacebar → capture
                now              = datetime.now()
                timestamp        = now.strftime('%Y%m%d_%H%M%S')
                db_timestamp_str = now.strftime('%Y-%m-%d %H:%M:%S')

                # ── PNG — lossless, full 4K, perfect for QC zooming, smaller size ─────────
                image_name = f"capture_{timestamp}.png"
                image_path = os.path.join(self.wait_dir, image_name)

                # ── Computational Photography: Multi-Frame Averaging ──────────
                print("[CaptureEngine] Capturing 10-frame burst for noise reduction...")
                frames = [frame.astype(np.float32)]
                for _ in range(9):
                    r, f = cap.read()
                    if r:
                        frames.append(f.astype(np.float32))
                
                # Average all 10 frames to cancel out sensor noise and MJPEG artifacts
                avg_frame = np.mean(frames, axis=0).astype(np.uint8)

                # ── Smart Edge-Preserving Denoising ───────────────────────────
                # Bilateral filter removes remaining noise but keeps PCB edges sharp
                denoised = cv2.bilateralFilter(avg_frame, d=9, sigmaColor=75, sigmaSpace=75)

                # ── Advanced Unsharp Masking ──────────────────────────────────
                # Instead of a harsh kernel, we blur the image slightly and subtract 
                # it from the original to boost high-frequency details cleanly.
                gaussian = cv2.GaussianBlur(denoised, (0, 0), 2.0)
                sharp_frame = cv2.addWeighted(denoised, 1.5, gaussian, -0.5, 0)

                # Save as lossless PNG (Compression level 1 for speed)
                cv2.imwrite(image_path, sharp_frame, [cv2.IMWRITE_PNG_COMPRESSION, 1])

                actual_h, actual_w = sharp_frame.shape[:2]
                print(f"[Captured] {image_name}  |  {actual_w}×{actual_h}  |  PNG lossless")

                # Add to DB and Excel
                db_handler.insert_capture(image_name, image_path)
                excel_writer.add_capture(db_timestamp_str, image_name, image_path)
                
                # Flash effect to indicate capture success
                flash_frame = cv2.bitwise_not(frame)
                cv2.imshow('Live Microscope Feed', flash_frame)
                cv2.waitKey(100)
                
            elif key == 27: # ESC to quit
                break
                
        cap.release()
        cv2.destroyAllWindows()

def run_capture_engine():
    db_handler.init_db()
    engine = CaptureEngine()
    engine.start()

if __name__ == "__main__":
    run_capture_engine()
