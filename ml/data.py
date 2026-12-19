"""Synthetic IoT traffic generator.

SYNTHETIC DATA: the N-BaIoT host (archive.ics.uci.edu) was unreachable from the
build environment, so features here are generated, not captured traffic.
Metrics computed on this data demonstrate the pipeline only and do not
describe real-world detection performance.
"""
import numpy as np

N_FEATURES = 16
CLASSES = ["benign", "scan", "flood", "c2_beacon"]

_MEANS = np.random.default_rng(1234).normal(0.0, 0.6, (len(CLASSES), N_FEATURES)).astype(np.float32)
_MEANS[0] = 0.0


def make_dataset(n: int = 4000, seed: int = 0):
    """Return (X float32 [n, 16], y int64 [n]) with labels indexing CLASSES."""
    rng = np.random.default_rng(seed)
    y = rng.integers(0, len(CLASSES), n)
    X = _MEANS[y] + rng.normal(0.0, 1.0, (n, N_FEATURES)).astype(np.float32)
    return X.astype(np.float32), y.astype(np.int64)


def sample_event(rng=None):
    """Simulated event: returns (features list, simulated label)."""
    rng = rng or np.random.default_rng()
    y = int(rng.integers(0, len(CLASSES)))
    x = _MEANS[y] + rng.normal(0.0, 1.0, N_FEATURES).astype(np.float32)
    return x.tolist(), CLASSES[y]
