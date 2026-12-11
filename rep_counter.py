"""Repetition state machine and form-quality tracking."""

from typing import Optional


class RepCounter:
    """Counts completed repetitions and tracks clean-form rep ratio."""

    def __init__(self):
        self.stage: dict[str, Optional[str]] = {
            "squat": None,
            "pushup": None,
            "pullup": None,
        }
        self.reps: dict[str, int] = {"squat": 0, "pushup": 0, "pullup": 0}
        self.good_reps: dict[str, int] = {"squat": 0, "pushup": 0, "pullup": 0}
        self.last_frame: dict[str, Optional[int]] = {
            "squat": None,
            "pushup": None,
            "pullup": None,
        }
        self._had_bad_form: dict[str, bool] = {
            "squat": False,
            "pushup": False,
            "pullup": False,
        }

    def _record_rep(self, exercise: str, frame_id: int) -> None:
        self.reps[exercise] += 1
        if not self._had_bad_form[exercise]:
            self.good_reps[exercise] += 1
        self._had_bad_form[exercise] = False
        self.last_frame[exercise] = frame_id

    def update(self, exercise: str, angles, frame_id: int, quality: str) -> dict[str, int]:
        """Update rep state for the current frame and return rep counts."""
        if exercise in self._had_bad_form and quality == "bad":
            self._had_bad_form[exercise] = True

        if exercise == "squat":
            knee = (angles[2] + angles[3]) / 2
            if knee < 0.75:
                self.stage["squat"] = "down"
            if knee > 0.92 and self.stage["squat"] == "down":
                if self.last_frame["squat"] is None or frame_id - self.last_frame["squat"] > 8:
                    self._record_rep("squat", frame_id)
                    self.stage["squat"] = "up"

        elif exercise == "pushup":
            elbow = (angles[0] + angles[1]) / 2
            if elbow < 0.6:
                self.stage["pushup"] = "down"
            if elbow > 0.80 and self.stage["pushup"] == "down":
                if self.last_frame["pushup"] is None or frame_id - self.last_frame["pushup"] > 10:
                    self._record_rep("pushup", frame_id)
                    self.stage["pushup"] = "up"

        elif exercise == "pullup":
            elbow = angles[0]
            if elbow < 0.5:
                self.stage["pullup"] = "up"
            if elbow > 0.85 and self.stage["pullup"] == "up":
                if self.last_frame["pullup"] is None or frame_id - self.last_frame["pullup"] > 10:
                    self._record_rep("pullup", frame_id)
                    self.stage["pullup"] = "down"

        return self.reps

    def form_score(self) -> float:
        """Return percentage of clean-form reps across all exercises."""
        total = sum(self.reps.values())
        if total == 0:
            return 100.0
        good = sum(self.good_reps.values())
        return round((good / total) * 100.0, 1)
