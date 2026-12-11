# Gym Analyse

**Real-time AI exercise recognition, repetition counting, and form telemetry for squats, pushups, and pullups.**

Gym Analyse combines MediaPipe Pose estimation and a Bidirectional LSTM classifier inside a FastAPI + WebSocket backend with a browser-based Midnight Navy & Emerald/Teal single-page interface. Users can stream from their browser webcam (`getUserMedia`) or upload recorded workout clips, track live reps and form cues, and review workout history persisted in SQLite.

## Features

- **Real-Time Pose & Sequence Classification**: Extracts normalized pose landmarks and joint angles with MediaPipe and classifies `squat`, `pushup`, `pullup`, and `idle` via a TensorFlow/Keras Bidirectional LSTM.
- **Browser Webcam & Video Upload**: Supports live browser webcam streaming (`WS /ws/stream`) and recorded video analysis (`.mp4`, `.mov`, `.avi`, `.mkv` via `WS /ws/upload/{upload_id}`).
- **Multi-Exercise Form Analysis**: Evaluates form quality for squats, pushups, and pullups (`form_analyzer.py`), tracks clean-rep Form Score % (`rep_counter.py`), and renders dynamic quality-colored skeleton overlays (`pose_draw.py`).
- **Live Telemetry Cockpit**: Displays detected movement, confidence bar, per-exercise rep counters, real-time coaching cues, elapsed timer, Form Score %, and target rep goal progress.
- **Analytics & Persistent History**: Stores sessions in SQLite (`data/gym_analyse.db`, with automatic one-time migration from legacy `sessions.csv`), with Chart.js trend/breakdown charts, empty-row cleanup, and CSV export.

## Architecture

![Gym exercise analysis architecture](Black%20and%20white%20arch.png)

1. The browser (`static/app.js`) captures webcam frames via `getUserMedia` (or uploads a video file) and streams frames over WebSocket to `server.py`.
2. Each connection runs an isolated `WorkoutSession` with MediaPipe Pose, `FeatureExtractor`, `ExerciseClassifier`, `FormAnalyzer`, `RepCounter`, and `draw_pose`.
3. Annotated frames and telemetry JSON are streamed back to the client in real time; completed sessions are persisted in SQLite via `session_manager.py`.

## Technology Stack

- **Backend**: Python 3.10, FastAPI, Uvicorn, WebSockets
- **ML & Vision**: TensorFlow/Keras, MediaPipe, OpenCV, NumPy, pandas, scikit-learn, joblib
- **Frontend**: HTML5, CSS3, Vanilla JS, Chart.js
- **Deployment**: Docker, Render (`render.yaml`)

## Getting Started

### Prerequisites

- Python 3.10
- Trained model files in `model/`:
  - `model/exercise_model.h5`
  - `model/scaler.pkl`

### Install

On Windows, run `setup.bat` to create `minorenv` and install dependencies, or install manually:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Run Locally

Start the FastAPI server:

```powershell
uvicorn server:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser.

### Training (Optional)

To retrain the classifier from `X.npy`, `y.npy`, `train_idx.npy`, and `test_idx.npy`, run:

```bash
python train_model.py
```

## Docker & Render Deployment

The repository includes a production [Dockerfile](Dockerfile) and [render.yaml](render.yaml) Blueprint:

```powershell
docker build -t gym-analyse .
docker run -p 8000:8000 -v "${PWD}/data:/app/data" gym-analyse
```

For Render deployment, push the repository to GitHub and create a **Blueprint** or **Web Service** (`runtime: docker`, health check `/api/health`, persistent disk mounted at `/app/data` with `GYM_DB_PATH=/app/data/gym_analyse.db`).

## Project Structure

- `server.py`: FastAPI application, per-connection `WorkoutSession`, WebSocket streams (`/ws/stream`, `/ws/upload/{upload_id}`), and REST endpoints
- `static/`: Browser SPA (`index.html`, `styles.css`, `app.js`)
- `feature_extractor.py`: Pose landmark normalization, joint angles, and motion energy features
- `classifier.py`: LSTM model inference, motion/angle guards, and temporal smoothing
- `rep_counter.py`: Repetition cycle state machine and clean-form `form_score()` tracking
- `form_analyzer.py`: Form evaluation and coaching cues for squats, pushups, and pullups
- `pose_draw.py`: Anti-aliased skeleton rendering colored by form quality
- `session_manager.py`: SQLite session persistence, legacy `sessions.csv` migration, and summary stats
- `train_model.py`: Bidirectional LSTM training pipeline
- `Dockerfile` / `.dockerignore` / `render.yaml`: Container and Render deployment configuration
- `app.py` / `analytics.py` / `ui_theme.py`: Legacy Streamlit interface (superseded by `server.py` + `static/`)

## Data and Limitations

Session history is stored locally in SQLite (`data/gym_analyse.db` or `GYM_DB_PATH`). Exercise recognition and rep counts depend on the trained model and camera framing. This project is an academic/portfolio prototype, not a medical or professional coaching tool.

## License

This project is available under the MIT License. See [LICENSE](LICENSE) for details.
