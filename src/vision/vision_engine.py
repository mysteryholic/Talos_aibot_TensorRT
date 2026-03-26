import cv2
import numpy as np
import time
import threading
import logging
import urllib.request
import os

HAS_OPENCV = True

try:
    from zenoh_ros2_sdk import ROS2Publisher
    HAS_ZENOH = True
except ImportError:
    HAS_ZENOH = False

try:
    from flask import Flask, Response
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

_log = logging.getLogger(__name__)

# [설정값]
GREETING_COOLDOWN_SEC = 15.0
EYE_CONTACT_THRESHOLD = 0.90
GAZE_DURATION_THRESHOLD_SEC = 3.0
GAZE_LOST_TOLERANCE_SEC = 1.0
FACE_CONFIDENCE_MIN = 0.8
FACE_MIN_HEIGHT_RATIO = 0.05
GAZE_YAW_THRESHOLD = 0.80
KALMAN_PROCESS_NOISE = 0.01
KALMAN_MEASURE_NOISE = 0.02
KALMAN_PREDICTION_STEPS = 5

class KalmanFilter2D:
    def __init__(self, dt=1.0/30.0):
        self.dt = dt
        self.x = np.zeros((4, 1))
        self.P = np.eye(4) * 1.0
        self.F = np.array([[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, 1, 0], [0, 0, 0, 1]])
        self.H = np.array([[1, 0, 0, 0], [0, 1, 0, 0]])
        self.Q = np.eye(4) * KALMAN_PROCESS_NOISE
        self.R = np.eye(2) * KALMAN_MEASURE_NOISE
        self._initialized = False

    def update(self, z):
        z = np.array(z).reshape(2, 1)
        if not self._initialized:
            self.x[0:2] = z
            self._initialized = True
            return self.x[0:2].flatten()
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        y = z - (self.H @ self.x)
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + (K @ y)
        self.P = (np.eye(4) - (K @ self.H)) @ self.P
        return self.x[0:2].flatten()

    def predict_future(self, steps=5):
        future_x = self.x.copy()
        for _ in range(steps):
            future_x = self.F @ future_x
        return future_x[0:2].flatten()

GREETING_TEXT=(".")

class EyeTrackerNode:
    def __init__(self, model_path=None, device=None):
        self.is_idle = True
        self.running = False
        self.thread = None
        self.flask_thread = None
        self.publisher = None
        self.latest_frame = None
        self._fps_start_time = time.time()
        self._fps_frames = 0
        self._current_fps = 0.0
        self.active_track_id = None
        self.track_lost_frames = 0
        self._last_eye_center = (0, 0)
        self._last_greeting_time = 0.0
        self._gaze_start_time = 0.0
        self._last_gaze_time = 0.0
        self._greeting_lock = threading.Lock()
        self._filters = {}

        if HAS_FLASK:
            self.app = Flask(__name__)
            @self.app.route('/')
            def index():
                return "<html><body style='background:black;text-align:center;'><h2 style='color:white;font-family:sans-serif;'>Talos AIBot - Vision Stream</h2><img src='/video_feed'></body></html>"
            @self.app.route('/video_feed')
            def video_feed():
                return Response(self._generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

        if not HAS_OPENCV:
            return

        if model_path is None:
            model_path = os.path.join(os.path.dirname(__file__), '../../../models/face_detection_yunet_2023mar.onnx')
            model_path = os.path.abspath(model_path)
        
        os.makedirs(os.path.dirname(model_path), exist_ok=True)
        if not os.path.exists(model_path):
            url = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
            urllib.request.urlretrieve(url, model_path)

        try:
            self.model = cv2.FaceDetectorYN.create(
                model=model_path, config="", input_size=(320, 320),
                score_threshold=FACE_CONFIDENCE_MIN, nms_threshold=0.3, top_k=5000
            )
            _log.info("  [Vision] Eye Tracking Engine Loaded (YuNet)")
        except Exception as e:
            _log.error(f"  [Vision] Error loading YuNet: {e}")
            self.model = None

        if HAS_ZENOH:
            try:
                self.publisher = ROS2Publisher(topic="/vision/eye_tracking/target", msg_type="geometry_msgs/msg/Point")
            except Exception: pass

    def find_camera(self, max_index=10):
        # 1. .env에서 CAMERA_INDEX가 강제 지정되어 있으면 그 번호만 사용
        cam_idx_str = os.environ.get("CAMERA_INDEX", "auto")
        if cam_idx_str.isdigit():
            i = int(cam_idx_str)
            cap = cv2.VideoCapture(i, cv2.CAP_V4L2)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret:
                    _log.info(f"  [Vision] Opened camera from CAMERA_INDEX={i}")
                    return cap
            cap.release()

        # 2. Auto-detect: 더미(녹색/검정 화면) 카메라를 건너뛰며 실제 카메라를 찾음
        for i in range(max_index):
            cap = cv2.VideoCapture(i, cv2.CAP_V4L2)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret:
                    # 색상 표준편차(Standard Deviation)가 매우 낮으면 더미 장치로 간주
                    if np.std(frame[:, :, 0]) < 5.0 and np.std(frame[:, :, 1]) < 5.0 and np.std(frame[:, :, 2]) < 5.0:
                        _log.warning(f"  [Vision] Camera {i} seems to be a dummy (solid color). Skipping...")
                        cap.release()
                        continue
                    _log.info(f"  [Vision] Successfully opened camera at index {i}")
                    return cap
            cap.release()
        return None

    def get_eye_coordinates(self, frame):
        if self.model is None:
            self.latest_frame = frame.copy()
            return None
        h, w, _ = frame.shape
        self.model.setInputSize((w, h))
        _, faces = self.model.detect(frame)
        center_x, center_y = w / 2, h / 2
        candidates = []
        draw_frame = frame.copy()
        if faces is not None:
            for idx, face in enumerate(faces):
                bx1, by1, face_w, face_h = map(int, face[0:4])
                bx2, by2 = bx1 + face_w, by1 + face_h
                r_eye, l_eye, nose = (int(face[4]), int(face[5])), (int(face[6]), int(face[7])), (int(face[8]), int(face[9]))
                score = float(face[-1])
                eye_center_x, eye_center_y = (r_eye[0] + l_eye[0]) / 2.0, (r_eye[1] + l_eye[1]) / 2.0
                eye_dist = abs(l_eye[0] - r_eye[0])
                is_fwd = False
                if eye_dist > 0:
                    yaw_dev = abs(((nose[0] - min(r_eye[0], l_eye[0])) / eye_dist) - 0.5)
                    if yaw_dev < GAZE_YAW_THRESHOLD: is_fwd = True
                norm_x, norm_y = (eye_center_x - center_x) / (w / 2.0), (eye_center_y - center_y) / (h / 2.0)
                cand_score = (face_h / h) - abs(norm_x)*0.3 + score*0.1
                candidates.append({
                    "id": idx, "score": cand_score, "target": (float(norm_x), float(norm_y), float(face_h/h), is_fwd),
                    "box": (bx1, by1, bx2, by2), "eye_center": (int(eye_center_x), int(eye_center_y)),
                    "landmarks": {"r_eye": r_eye, "l_eye": l_eye, "nose": nose}
                })
        if not candidates:
            self.track_lost_frames += 1
            if self.track_lost_frames > 5: self.active_track_id = None
            self.latest_frame = draw_frame
            return None
        self.track_lost_frames = 0
        if self.active_track_id is None:
            best_cand = max(candidates, key=lambda x: x["score"])
            best_cand["id"] = int(time.time() * 1000) % 10000
            self.active_track_id, self._last_eye_center = best_cand["id"], best_cand["eye_center"]
        else:
            best_cand = min(candidates, key=lambda c: (c["eye_center"][0]-self._last_eye_center[0])**2 + (c["eye_center"][1]-self._last_eye_center[1])**2)
            if ((best_cand["eye_center"][0]-self._last_eye_center[0])**2 + (best_cand["eye_center"][1]-self._last_eye_center[1])**2) > (w * 0.2)**2:
                best_cand = max(candidates, key=lambda x: x["score"])
                self.active_track_id = int(time.time() * 1000) % 10000
            best_cand["id"], self._last_eye_center = self.active_track_id, best_cand["eye_center"]

        # Draw annotations
        for cand in candidates:
            box = cand["box"]
            bx1, by1, bx2, by2 = int(box[0]), int(box[1]), int(box[2]), int(box[3])
            tr_id = cand["id"]
            is_fwd = cand["target"][3]
            
            if cand == best_cand: # Target
                color = (0, 0, 255) if not is_fwd else (0, 255, 0) # Green if looking front
                cv2.rectangle(draw_frame, (bx1, by1), (bx2, by2), color, 3)
                cv2.putText(draw_frame, f"Target ID: {tr_id}", (bx1, by1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                cv2.circle(draw_frame, cand["eye_center"], 5, (0, 255, 255), -1)
                
                # Draw Landmarks (Eyes & Nose)
                lm = cand["landmarks"]
                cv2.circle(draw_frame, lm["r_eye"], 3, (0, 255, 0) if is_fwd else (0, 0, 255), -1)
                cv2.circle(draw_frame, lm["l_eye"], 3, (0, 255, 0) if is_fwd else (0, 0, 255), -1)
                cv2.circle(draw_frame, lm["nose"], 4, (255, 255, 0), -1)
            else:
                color = (255, 100, 100) # Blue
                cv2.rectangle(draw_frame, (bx1, by1), (bx2, by2), color, 1)
                cv2.putText(draw_frame, f"ID: {tr_id}", (bx1, by1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        
        self.latest_frame = draw_frame
        return tuple(best_cand["target"])

    def _is_eye_contact(self, coords):
        if coords is None: return False
        nx, ny, h_r, is_fwd = coords
        return abs(nx) < EYE_CONTACT_THRESHOLD and h_r >= FACE_MIN_HEIGHT_RATIO and is_fwd

    def _generate_frames(self):
        while self.running:
            if self.latest_frame is None:
                time.sleep(0.1); continue
            display_frame = self.latest_frame.copy()
            cv2.putText(display_frame, f"FPS: {self._current_fps:.1f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            ret, buffer = cv2.imencode('.jpg', display_frame)
            if not ret: time.sleep(0.1); continue
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            time.sleep(0.05)

    def _loop(self):
        cap = self.find_camera()
        if not cap: self.running = False; return
        while self.running:
            ret, frame = cap.read()
            if not ret: time.sleep(0.1); continue
            
            # [ADD] 스테레오 카메라 대응: 가로가 매우 길면 (ZED 등) 왼쪽 절반만 사용
            h_orig, w_orig = frame.shape[:2]
            if w_orig > h_orig * 1.6: # 16:9 보다 더 가로로 길면 스테레오로 간주
                frame = frame[:, :w_orig//2]
                
            self._fps_frames += 1
            now = time.time()
            if now - self._fps_start_time >= 1.0:
                self._current_fps = self._fps_frames / (now - self._fps_start_time)
                self._fps_start_time, self._fps_frames = now, 0
            if not self.is_idle:
                self.latest_frame = frame.copy(); time.sleep(0.03); continue
            try:
                coords = self.get_eye_coordinates(frame)
                if coords and self.publisher:
                    tx, ty, _, _ = coords
                    self.publisher.publish(x=tx, y=ty, z=0.0)
            except Exception: pass
        cap.release()

    def start(self):
        if self.running: return
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        if HAS_FLASK:
            flask_port = 5006
            self.flask_thread = threading.Thread(target=lambda: self.app.run(host='0.0.0.0', port=flask_port, debug=False, use_reloader=False), daemon=True)
            self.flask_thread.start()

    def stop(self):
        self.running = False
        if self.thread: self.thread.join(timeout=1.0)

_engine = None
def get_vision_engine():
    global _engine
    if _engine is None:
        _engine = EyeTrackerNode()
        _engine.start()
    return _engine

if __name__ == "__main__":
    engine = get_vision_engine()
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        engine.stop()
