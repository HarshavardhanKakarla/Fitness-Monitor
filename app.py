"""Gym Analyse — Real-time AI Exercise Recognition, Rep Counting & Form Telemetry."""

import os
import tempfile
import time

import cv2
import joblib
import mediapipe as mp
import streamlit as st
from tensorflow.keras.models import load_model

from analytics import show_analytics
from classifier import ExerciseClassifier
from feature_extractor import FeatureExtractor
from form_analyzer import FormAnalyzer
from pose_draw import draw_pose
from rep_counter import RepCounter
from session_manager import append_session
from ui_theme import (
    inject_theme,
    render_form_cue,
    render_header,
    render_kpi_card,
    render_rep_grid,
)

st.set_page_config(
    page_title="Gym Analyse | AI Form & Rep Telemetry",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_theme()


@st.cache_resource(show_spinner="Loading exercise recognition model...")
def load_model_assets():
    """Load and cache the Keras LSTM model and feature scaler."""
    model = load_model("model/exercise_model.h5", compile=False)
    scaler = joblib.load("model/scaler.pkl")
    return model, scaler


@st.cache_resource(show_spinner=False)
def load_pose_estimator():
    """Load and cache the MediaPipe Pose estimator."""
    return mp.solutions.pose.Pose(
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )


def _init_session_state() -> None:
    """Initialize required Streamlit session state keys."""
    defaults = {
        "running": False,
        "start_time": None,
        "end_time": None,
        "reps": {"squat": 0, "pushup": 0, "pullup": 0},
        "form_score": 100.0,
        "session_done": False,
        "exercise_counts": {"squat": 0, "pushup": 0, "pullup": 0},
        "last_exercise": "idle",
        "last_conf": 0.0,
        "last_feedback": "Ready — start your session when in frame",
        "last_quality": "neutral",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _reset_session_metrics() -> None:
    """Reset per-session counters and telemetry state."""
    st.session_state.reps = {"squat": 0, "pushup": 0, "pullup": 0}
    st.session_state.exercise_counts = {"squat": 0, "pushup": 0, "pullup": 0}
    st.session_state.form_score = 100.0
    st.session_state.last_exercise = "idle"
    st.session_state.last_conf = 0.0
    st.session_state.last_feedback = "Calibrating movement window..."
    st.session_state.last_quality = "neutral"


def _process_frame(
    frame,
    pose,
    extractor: FeatureExtractor,
    classifier: ExerciseClassifier,
    counter: RepCounter,
    analyzer: FormAnalyzer,
    frame_id: int,
):
    """Run pose estimation, classification, form analysis, and rep counting on one frame."""
    resized = cv2.resize(frame, (640, 480))
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    res = pose.process(rgb)

    exercise = "idle"
    conf = 0.0
    feedback = "No pose detected — step fully into frame"
    quality = "neutral"

    if res.pose_landmarks:
        features, _, angles = extractor.extract(res.pose_landmarks.landmark)
        exercise, conf = classifier.predict(features)

        if exercise in st.session_state.exercise_counts:
            st.session_state.exercise_counts[exercise] += 1

        feedback, quality = analyzer.analyze(exercise, angles)
        reps = counter.update(exercise, angles, frame_id, quality)
        st.session_state.reps = dict(reps)
        st.session_state.form_score = counter.form_score()

        resized = draw_pose(resized, res.pose_landmarks.landmark, angles, quality=quality)

    return resized, exercise, float(conf), feedback, quality


def _render_telemetry_panel(
    exercise_ph,
    conf_ph,
    reps_ph,
    cue_ph,
    timer_ph,
    goal_ph,
    exercise: str,
    conf: float,
    reps: dict[str, int],
    feedback: str,
    quality: str,
    elapsed_sec: int,
    target_reps: int,
) -> None:
    """Update all live telemetry placeholders in the right-hand cockpit."""
    with exercise_ph.container():
        label = exercise.upper() if exercise else "IDLE"
        render_kpi_card("Detected Exercise", label, f"Confidence: {conf * 100:.0f}%")

    conf_ph.progress(min(max(float(conf), 0.0), 1.0))

    with reps_ph.container():
        render_rep_grid(reps, exercise)

    with cue_ph.container():
        render_form_cue(feedback, quality)

    total_reps = sum(reps.values())
    with timer_ph.container():
        t1, t2 = st.columns(2, gap="small")
        with t1:
            render_kpi_card("Elapsed", f"{elapsed_sec}s")
        with t2:
            render_kpi_card("Form Score", f"{st.session_state.form_score:.0f}%")

    if target_reps > 0:
        progress = min(total_reps / target_reps, 1.0)
        with goal_ph.container():
            st.caption(f"Session Goal: {total_reps} / {target_reps} reps")
            st.progress(progress)


def _run_capture_session(
    source_mode: str,
    uploaded_bytes: bytes | None,
    target_reps: int,
    frame_ph,
    telemetry_phs: tuple,
) -> None:
    """Execute the video processing loop for either webcam or uploaded video."""
    model, scaler = load_model_assets()
    pose = load_pose_estimator()

    extractor = FeatureExtractor()
    classifier = ExerciseClassifier(model=model, scaler=scaler)
    counter = RepCounter()
    analyzer = FormAnalyzer()

    temp_path = None
    cap = None

    try:
        if source_mode == "Upload Video":
            if not uploaded_bytes:
                st.warning("Upload a video file (.mp4, .mov, .avi) before starting.")
                st.session_state.running = False
                return
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
                tmp.write(uploaded_bytes)
                temp_path = tmp.name
            cap = cv2.VideoCapture(temp_path)
        else:
            cap = cv2.VideoCapture(0)

        if not cap.isOpened():
            st.error("Unable to open video source. Check camera permissions or try Upload Video.")
            st.session_state.running = False
            return

        frame_id = 0
        while st.session_state.running:
            ret, frame = cap.read()
            if not ret:
                break

            frame_id += 1
            annotated, exercise, conf, feedback, quality = _process_frame(
                frame, pose, extractor, classifier, counter, analyzer, frame_id
            )

            st.session_state.last_exercise = exercise
            st.session_state.last_conf = conf
            st.session_state.last_feedback = feedback
            st.session_state.last_quality = quality

            frame_ph.image(annotated, channels="BGR", use_column_width=True)

            elapsed = int(time.time() - (st.session_state.start_time or time.time()))
            _render_telemetry_panel(
                *telemetry_phs,
                exercise=exercise,
                conf=conf,
                reps=st.session_state.reps,
                feedback=feedback,
                quality=quality,
                elapsed_sec=elapsed,
                target_reps=target_reps,
            )

        if st.session_state.running and source_mode == "Upload Video":
            st.session_state.running = False
            st.session_state.end_time = time.time()
            st.session_state.session_done = True
            st.rerun()

    finally:
        if cap is not None:
            cap.release()
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


def _render_session_summary() -> None:
    """Render post-session summary with Save and Discard actions."""
    duration = max(1, int((st.session_state.end_time or time.time()) - (st.session_state.start_time or time.time())))
    counts = st.session_state.exercise_counts
    dominant = max(counts, key=counts.get) if any(counts.values()) else "mixed"
    total_reps = sum(st.session_state.reps.values())

    st.markdown("---")
    st.markdown("### Session Summary")

    s1, s2, s3, s4 = st.columns(4, gap="medium")
    with s1:
        render_kpi_card("Duration", f"{duration}s")
    with s2:
        render_kpi_card("Total Reps", str(total_reps))
    with s3:
        render_kpi_card("Form Score", f"{st.session_state.form_score:.1f}%")
    with s4:
        render_kpi_card("Primary Movement", dominant.title())

    render_rep_grid(st.session_state.reps, dominant)

    b1, b2, _ = st.columns([1.2, 1.2, 3.6])
    with b1:
        if st.button("Save Session", type="primary", use_container_width=True):
            append_session(
                duration=duration,
                reps=st.session_state.reps,
                form_score=st.session_state.form_score,
                dominant_exercise=dominant,
            )
            st.session_state.session_done = False
            st.toast("Session saved to history.")
            st.rerun()

    with b2:
        if st.button("Discard", use_container_width=True):
            st.session_state.session_done = False
            _reset_session_metrics()
            st.rerun()


def main() -> None:
    _init_session_state()

    status_text = "Live Tracking" if st.session_state.running else "Standby"
    render_header(st.session_state.running, status_text)

    tab_session, tab_analytics = st.tabs(["Live Session", "Analytics & History"])

    with tab_session:
        ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([1.4, 1.1, 1.0, 1.0], gap="medium")
        with ctrl1:
            source_mode = st.radio(
                "Input Source",
                ["Live Webcam", "Upload Video"],
                horizontal=True,
                label_visibility="collapsed",
                disabled=st.session_state.running,
            )
        with ctrl2:
            target_reps = st.number_input(
                "Target Reps",
                min_value=0,
                max_value=500,
                value=20,
                step=5,
                label_visibility="collapsed",
                help="Set a repetition goal for this session (0 to disable).",
                disabled=st.session_state.running,
            )
        with ctrl3:
            if st.button(
                "Start Session",
                type="primary",
                use_container_width=True,
                disabled=st.session_state.running,
            ):
                st.session_state.running = True
                st.session_state.start_time = time.time()
                st.session_state.session_done = False
                _reset_session_metrics()
                st.rerun()
        with ctrl4:
            if st.session_state.running:
                if st.button("Finish Session", use_container_width=True):
                    st.session_state.running = False
                    st.session_state.end_time = time.time()
                    st.session_state.session_done = True
                    st.rerun()
            else:
                if st.button("Reset", use_container_width=True):
                    st.session_state.running = False
                    st.session_state.session_done = False
                    _reset_session_metrics()
                    st.rerun()

        uploaded_bytes = None
        if source_mode == "Upload Video" and not st.session_state.running:
            uploaded = st.file_uploader(
                "Upload workout clip",
                type=["mp4", "mov", "avi"],
                label_visibility="collapsed",
            )
            if uploaded is not None:
                uploaded_bytes = uploaded.getvalue()
                st.session_state["uploaded_bytes"] = uploaded_bytes
        elif source_mode == "Upload Video":
            uploaded_bytes = st.session_state.get("uploaded_bytes")

        video_col, telemetry_col = st.columns([1.65, 1.0], gap="large")

        with video_col:
            frame_ph = st.empty()
            if not st.session_state.running:
                frame_ph.markdown(
                    """
                    <div class="video-placeholder">
                        <h3>Camera Feed Standby</h3>
                        <p>Select <strong>Live Webcam</strong> or <strong>Upload Video</strong>, then press <strong>Start Session</strong>.</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        with telemetry_col:
            exercise_ph = st.empty()
            conf_ph = st.empty()
            reps_ph = st.empty()
            cue_ph = st.empty()
            timer_ph = st.empty()
            goal_ph = st.empty()

            telemetry_phs = (
                exercise_ph,
                conf_ph,
                reps_ph,
                cue_ph,
                timer_ph,
                goal_ph,
            )

            if not st.session_state.running:
                _render_telemetry_panel(
                    *telemetry_phs,
                    exercise=st.session_state.last_exercise,
                    conf=st.session_state.last_conf,
                    reps=st.session_state.reps,
                    feedback=st.session_state.last_feedback,
                    quality=st.session_state.last_quality,
                    elapsed_sec=0,
                    target_reps=int(target_reps),
                )

        if st.session_state.running:
            _run_capture_session(
                source_mode=source_mode,
                uploaded_bytes=uploaded_bytes,
                target_reps=int(target_reps),
                frame_ph=frame_ph,
                telemetry_phs=telemetry_phs,
            )

        if st.session_state.session_done and not st.session_state.running:
            _render_session_summary()

    with tab_analytics:
        show_analytics()


if __name__ == "__main__":
    main()
