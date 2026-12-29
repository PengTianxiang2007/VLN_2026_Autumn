"""Use the existing grayscale motion frame to nominate places for geometric checks."""
import cv2
import numpy as np


def local_view(gray: np.ndarray) -> np.ndarray:
    """Centered correlation descriptor. A textureless view nominates no match.

    The bank still requires intervening travel and an independent ORB/RANSAC
    match. A descriptor score alone cannot merge places or raise an alarm.
    """
    if gray.ndim != 2 or gray.size == 0:
        raise ValueError("Expected a grayscale image")
    pixels = cv2.resize(gray, (20, 15), interpolation=cv2.INTER_AREA)
    feature = pixels.astype(np.float32).ravel()
    feature -= feature.mean()
    length = np.linalg.norm(feature)
    if length:
        feature /= length
    return feature
