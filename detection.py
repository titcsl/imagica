import numpy as np


def compute_fft_magnitude(gray):
    f = np.fft.fft2(gray)
    fshift = np.fft.fftshift(f)
    magnitude = np.log(np.abs(fshift) + 1)
    return magnitude


def radial_band_energy(magnitude):
    h, w = magnitude.shape
    cy, cx = h // 2, w // 2
    y, x = np.ogrid[:h, :w]
    r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    max_r = r.max()
    low_mask = r < max_r * 0.15
    mid_mask = (r >= max_r * 0.15) & (r < max_r * 0.5)
    high_mask = r >= max_r * 0.5
    low_energy = magnitude[low_mask].mean()
    mid_energy = magnitude[mid_mask].mean()
    high_energy = magnitude[high_mask].mean()
    return low_energy, mid_energy, high_energy


def analyze_tamper(image):
    gray = np.array(image.convert("L"), dtype=np.float64)
    magnitude = compute_fft_magnitude(gray)
    low, mid, high = radial_band_energy(magnitude)
    ratio = high / (low + 1e-6)
    deviation = abs(ratio - 0.5) / 0.5
    score = min(deviation, 1.0)
    tampered = score > 0.5
    return {
        "tampered": bool(tampered),
        "confidence_score": round(float(score), 3),
        "low_freq_energy": round(float(low), 3),
        "mid_freq_energy": round(float(mid), 3),
        "high_freq_energy": round(float(high), 3),
    }
