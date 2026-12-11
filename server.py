"""Cloud-ready FastAPI backend with per-user WebSocket sessions and SQLite persistence."""

from contextlib import asynccontextmanager
import asyncio
import base64
import os
import tempfile
import time
import uuid
from typing import Optional

import cv2
import joblib
import mediapipe as mp
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from classifier import DEFAULT_SCALER_PATH, DEFAULT_TFLITE_PATH, ExerciseClassifier
from feature_extractor import FeatureExtractor
from form_analyzer import FormAnalyzer
from pose_draw import draw_pose
from rep_counter import RepCounter
from session_manager import (
    SESSIONS_FILE,
    append_session,
    compute_summary_stats,
    delete_empty_sessions,
    load_sessions,
)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


class SaveSessionRequest(BaseModel):
    duration: int
    reps: dict[str, int]
    form_score: float = 100.0
    dominant_exercise: str = "mixed"


class WorkoutSession:
    """Isolated per-connection pose inference, rep counting, and form telemetry state."""

    def __init__(self, tflite_bytes: bytes, scaler, target_reps: int = 20):
        self.extractor = FeatureExtractor()
        self.classifier = ExerciseClassifier(tflite_bytes=tflite_bytes, scaler=scaler)
        self.counter = RepCounter()
        self.analyzer = FormAnalyzer()
        self.pose = mp.solutions.pose.Pose(
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        self.target_reps = max(0, int(target_reps))
        self.start_time = time.time()
        self.end_time: Optional[float] = None
        self.frame_id = 0
        self.exercise_counts = {"squat": 0, "pushup": 0, "pullup": 0}
        self.last_exercise = "idle"
        self.last_conf = 0.0
        self.last_feedback = "Ready — position yourself in frame"
        self.last_quality = "neutral"

    def close(self) -> None:
        self.pose.close()

    def process_bgr_frame(self, frame: np.ndarray) -> tuple[bytes, dict]:
        """Run pose estimation, classification, form analysis, and rep counting on a BGR frame."""
        self.frame_id += 1
        resized = cv2.resize(frame, (640, 480))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        res = self.pose.process(rgb)

        exercise = "idle"
        conf = 0.0
        feedback = "No pose detected — step fully into frame"
        quality = "neutral"

        if res.pose_landmarks:
            features, _, angles = self.extractor.extract(res.pose_landmarks.landmark)
            exercise, conf = self.classifier.predict(features)
            if exercise in self.exercise_counts:
                self.exercise_counts[exercise] += 1

            feedback, quality = self.analyzer.analyze(exercise, angles)
            self.counter.update(exercise, angles, self.frame_id, quality)
            resized = draw_pose(resized, res.pose_landmarks.landmark, angles, quality=quality)

        self.last_exercise = exercise
        self.last_conf = float(conf)
        self.last_feedback = feedback
        self.last_quality = quality

        ok, buf = cv2.imencode(".jpg", resized, [int(cv2.IMWRITE_JPEG_QUALITY), 78])
        jpeg_bytes = buf.tobytes() if ok else b""
        return jpeg_bytes, self.snapshot(running=True)

    def process_jpeg_bytes(self, jpeg_bytes: bytes) -> tuple[bytes, dict]:
        """Decode client-sent JPEG bytes and process the frame."""
        arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            return b"", self.snapshot(running=True)
        return self.process_bgr_frame(frame)

    def finish(self) -> dict:
        self.end_time = time.time()
        return self.snapshot(running=False, session_done=True)

    def snapshot(self, running: bool, session_done: bool = False) -> dict:
        elapsed = (
            max(1, int((self.end_time or time.time()) - self.start_time))
            if session_done
            else int(time.time() - self.start_time)
        )
        dominant = (
            max(self.exercise_counts, key=self.exercise_counts.get)
            if any(self.exercise_counts.values())
            else "mixed"
        )
        return {
            "type": "telemetry",
            "running": running,
            "session_done": session_done,
            "target_reps": self.target_reps,
            "elapsed": elapsed,
            "reps": dict(self.counter.reps),
            "total_reps": sum(self.counter.reps.values()),
            "form_score": self.counter.form_score(),
            "exercise": self.last_exercise,
            "confidence": round(self.last_conf, 3),
            "feedback": self.last_feedback,
            "quality": self.last_quality,
            "dominant_exercise": dominant,
        }


@asynccontextmanager
async def lifespan(app: FastAPI):
    with open(DEFAULT_TFLITE_PATH, "rb") as f:
        app.state.tflite_bytes = f.read()
    app.state.scaler = joblib.load(DEFAULT_SCALER_PATH)
    app.state.uploads = {}
    try:
        yield
    finally:
        for path in list(app.state.uploads.values()):
            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
        app.state.uploads.clear()


app = FastAPI(title="Gym Analyse API", lifespan=lifespan)

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.post("/api/session/upload")
async def upload_video(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in {".mp4", ".mov", ".avi", ".mkv"}:
        raise HTTPException(status_code=400, detail="Unsupported video format. Use .mp4, .mov, or .avi.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    upload_id = uuid.uuid4().hex
    app.state.uploads[upload_id] = tmp_path
    return {"upload_id": upload_id, "filename": file.filename}


@app.post("/api/sessions")
async def save_session(req: SaveSessionRequest):
    append_session(
        duration=req.duration,
        reps=req.reps,
        form_score=req.form_score,
        dominant_exercise=req.dominant_exercise,
    )
    return {"saved": True}


@app.get("/api/sessions")
async def list_sessions():
    df = load_sessions()
    stats = compute_summary_stats(df)
    return {"stats": stats, "sessions": df.to_dict(orient="records")}


@app.delete("/api/sessions/empty")
async def clean_empty_sessions():
    removed = delete_empty_sessions()
    return {"removed": removed}


@app.get("/api/sessions/export")
async def export_sessions():
    df = load_sessions()
    return Response(
        content=df.to_csv(index=False),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{SESSIONS_FILE}"'},
    )


@app.websocket("/ws/stream")
async def stream_webcam_ws(websocket: WebSocket, target_reps: int = 20):
    await websocket.accept()
    session = WorkoutSession(app.state.tflite_bytes, app.state.scaler, target_reps=target_reps)
    try:
        while True:
            msg = await websocket.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("bytes"):
                annotated, telemetry = await asyncio.to_thread(
                    session.process_jpeg_bytes, msg["bytes"]
                )
                if annotated:
                    telemetry["frame"] = base64.b64encode(annotated).decode("ascii")
                await websocket.send_json(telemetry)
            elif msg.get("text") == "stop":
                await websocket.send_json(session.finish())
                break
    except WebSocketDisconnect:
        pass
    finally:
        session.close()


@app.websocket("/ws/upload/{upload_id}")
async def stream_upload_ws(websocket: WebSocket, upload_id: str, target_reps: int = 20):
    await websocket.accept()
    video_path = app.state.uploads.pop(upload_id, None)
    if not video_path or not os.path.exists(video_path):
        await websocket.send_json({"type": "error", "detail": "Uploaded video not found."})
        await websocket.close()
        return

    session = WorkoutSession(app.state.tflite_bytes, app.state.scaler, target_reps=target_reps)
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    frame_delay = 1.0 / min(max(fps, 15.0), 30.0)

    try:
        while cap.isOpened():
            loop_start = time.time()
            ret, frame = cap.read()
            if not ret:
                break

            annotated, telemetry = await asyncio.to_thread(session.process_bgr_frame, frame)
            if annotated:
                telemetry["frame"] = base64.b64encode(annotated).decode("ascii")
            await websocket.send_json(telemetry)

            # Allow client to interrupt early
            try:
                ctrl = await asyncio.wait_for(websocket.receive_text(), timeout=0.001)
                if ctrl == "stop":
                    break
            except asyncio.TimeoutError:
                pass

            spent = time.time() - loop_start
            if spent < frame_delay:
                await asyncio.sleep(frame_delay - spent)

        await websocket.send_json(session.finish())
    except WebSocketDisconnect:
        pass
    finally:
        cap.release()
        session.close()
        if os.path.exists(video_path):
            try:
                os.remove(video_path)
            except OSError:
                pass
