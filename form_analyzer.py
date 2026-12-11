"""Rule-based form analysis for supported exercises."""


class FormAnalyzer:
    """Evaluates joint angles and returns coaching feedback and quality ('good' | 'bad' | 'neutral')."""

    def analyze(self, exercise: str, angles) -> tuple[str, str]:
        """Dispatch form analysis by exercise name."""
        handlers = {
            "squat": self.analyze_squat,
            "pushup": self.analyze_pushup,
            "pullup": self.analyze_pullup,
        }
        handler = handlers.get(exercise)
        if handler is None:
            if exercise == "collecting":
                return "Calibrating movement window...", "neutral"
            return "Ready — start your next set", "neutral"
        return handler(angles)

    def analyze_squat(self, angles) -> tuple[str, str]:
        """Check squat depth (knee angle) and torso posture (shoulder angle)."""
        knee = angles[2]
        shoulder = angles[6]

        feedback = []
        quality = "good"

        if knee > 0.6:
            feedback.append("Go deeper")
            quality = "bad"

        if shoulder < 0.3:
            feedback.append("Chest up")
            quality = "bad"

        if not feedback:
            feedback = ["Good form"]

        return ", ".join(feedback), quality

    def analyze_pushup(self, angles) -> tuple[str, str]:
        """Check pushup elbow depth and hip alignment."""
        elbow = (angles[0] + angles[1]) / 2
        hip = (angles[4] + angles[5]) / 2

        feedback = []
        quality = "good"

        if elbow > 0.68:
            feedback.append("Lower chest further")
            quality = "bad"

        if hip < 0.72:
            feedback.append("Keep hips aligned")
            quality = "bad"

        if not feedback:
            feedback = ["Good form"]

        return ", ".join(feedback), quality

    def analyze_pullup(self, angles) -> tuple[str, str]:
        """Check pullup elbow flexion and shoulder engagement."""
        elbow = (angles[0] + angles[1]) / 2
        shoulder = (angles[6] + angles[7]) / 2

        feedback = []
        quality = "good"

        if elbow > 0.58:
            feedback.append("Pull higher")
            quality = "bad"

        if shoulder > 0.78:
            feedback.append("Control shoulders")
            quality = "bad"

        if not feedback:
            feedback = ["Good form"]

        return ", ".join(feedback), quality
