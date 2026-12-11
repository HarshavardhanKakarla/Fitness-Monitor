"""Anti-aliased pose skeleton rendering aligned with the Midnight Navy & Emerald/Teal palette."""

import cv2

IMPORTANT = (11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28)

CONNECTIONS = (
    (11, 13), (13, 15), (12, 14), (14, 16),
    (11, 12), (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (24, 26), (26, 28),
)

# OpenCV BGR colors matching Option A UI palette
_COLOR_GOOD = (129, 185, 16)      # Emerald #10B981
_COLOR_ADJUST = (11, 158, 245)    # Amber #F59E0B
_COLOR_NEUTRAL = (212, 182, 6)    # Cyan #06B6D4
_COLOR_NODE_FILL = (249, 245, 241)
_COLOR_NODE_RING = (32, 18, 11)
_COLOR_BADGE_BG = (32, 18, 11)


def _line_color_for_quality(quality: str) -> tuple[int, int, int]:
    if quality == "bad":
        return _COLOR_ADJUST
    if quality == "good":
        return _COLOR_GOOD
    return _COLOR_NEUTRAL


def draw_pose(frame, lm, angles=None, quality: str = "neutral"):
    """Draw anti-aliased pose skeleton and optional knee-angle badge on a BGR frame."""
    h, w, _ = frame.shape
    line_color = _line_color_for_quality(quality)

    for a, b in CONNECTIONS:
        x1, y1 = int(lm[a].x * w), int(lm[a].y * h)
        x2, y2 = int(lm[b].x * w), int(lm[b].y * h)
        cv2.line(frame, (x1, y1), (x2, y2), line_color, 2, cv2.LINE_AA)

    for i in IMPORTANT:
        x, y = int(lm[i].x * w), int(lm[i].y * h)
        cv2.circle(frame, (x, y), 5, _COLOR_NODE_RING, -1, cv2.LINE_AA)
        cv2.circle(frame, (x, y), 3, _COLOR_NODE_FILL, -1, cv2.LINE_AA)

    if angles is not None:
        xk, yk = int(lm[25].x * w), int(lm[25].y * h)
        label = f"{int(angles[2] * 180)} deg"
        tx = max(8, min(w - 75, xk + 10))
        ty = max(24, min(h - 10, yk - 8))
        cv2.rectangle(frame, (tx - 4, ty - 16), (tx + 64, ty + 5), _COLOR_BADGE_BG, -1)
        cv2.putText(
            frame,
            label,
            (tx, ty),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            _COLOR_NODE_FILL,
            1,
            cv2.LINE_AA,
        )

    return frame
