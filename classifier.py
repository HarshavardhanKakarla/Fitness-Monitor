"""TFLite-backed exercise sequence classifier with motion/angle guards and smoothing."""

from collections import deque
import joblib
import numpy as np

try:
    from tflite_runtime.interpreter import Interpreter as TFLiteInterpreter
except ImportError:
    import tensorflow as tf
    TFLiteInterpreter = tf.lite.Interpreter

LABELS = ["squat", "pushup", "pullup", "idle"]
DEFAULT_TFLITE_PATH = "model/exercise_model.tflite"
DEFAULT_SCALER_PATH = "model/scaler.pkl"


class ExerciseClassifier:
    def __init__(self, tflite_bytes: bytes | None = None, scaler=None):
        if tflite_bytes is None:
            with open(DEFAULT_TFLITE_PATH, "rb") as f:
                tflite_bytes = f.read()

        self.interpreter = TFLiteInterpreter(model_content=tflite_bytes)
        self.interpreter.allocate_tensors()
        self._input_details = self.interpreter.get_input_details()[0]
        self._output_details = self.interpreter.get_output_details()[0]

        self.scaler = scaler if scaler is not None else joblib.load(DEFAULT_SCALER_PATH)
        self.seq = []
        self.window = deque(maxlen=12)

    def reset(self):
        """Clear sequence and smoothing buffers for a new session."""
        self.seq.clear()
        self.window.clear()

    def predict(self, f):
        self.seq.append(f)

        if len(self.seq) < 30:
            return "collecting", 0

        if len(self.seq) > 30:
            self.seq.pop(0)

        seq = np.array(self.seq)
        seq = self.scaler.transform(seq)
        seq = np.expand_dims(seq, axis=0).astype(np.float32)

        self.interpreter.set_tensor(self._input_details["index"], seq)
        self.interpreter.invoke()
        pred = self.interpreter.get_tensor(self._output_details["index"])[0]

        cls = int(np.argmax(pred))
        conf = float(pred[cls])
        label = LABELS[cls]

        # Motion gate: prevent idle misclassification on squat
        if label == "squat":
            motion_energy = f[-2]
            if motion_energy < 0.01:
                return "idle", conf

        # Knee guard: fully straight leg is not a squat
        if label == "squat":
            knee = f[-4]
            if knee > 0.85:
                return "idle", conf

        # Motion gate for pushup
        if label == "pushup":
            motion_energy = f[-2]
            if motion_energy < 0.005:
                return "idle", conf

        # Temporal smoothing (weighted voting)
        self.window.append(cls)
        weights = np.arange(1, len(self.window) + 1)
        scores = {}
        for i, c in enumerate(self.window):
            scores[c] = scores.get(c, 0) + weights[i]

        final_cls = max(scores, key=scores.get)
        return LABELS[final_cls], conf
