"""TFLite inference wrapper (CPU). Handles INT8 input/output quantisation."""
import time

import numpy as np
import tensorflow as tf

from ml.data import CLASSES


class TFLiteClassifier:
    def __init__(self, model_path_or_bytes):
        if isinstance(model_path_or_bytes, (bytes, bytearray)):
            self.interp = tf.lite.Interpreter(model_content=bytes(model_path_or_bytes))
        else:
            self.interp = tf.lite.Interpreter(model_path=str(model_path_or_bytes))
        self.interp.allocate_tensors()
        self.inp = self.interp.get_input_details()[0]
        self.out = self.interp.get_output_details()[0]

    def _quantise_in(self, x):
        if self.inp["dtype"] == np.int8:
            s, z = self.inp["quantization"]
            return np.clip(np.round(x / s + z), -128, 127).astype(np.int8)
        return x.astype(np.float32)

    def _dequantise_out(self, y):
        if self.out["dtype"] == np.int8:
            s, z = self.out["quantization"]
            return (y.astype(np.float32) - z) * s
        return y.astype(np.float32)

    def predict_one(self, x):
        """Return (class index, probabilities, invoke latency in ms)."""
        xq = self._quantise_in(np.asarray(x, dtype=np.float32).reshape(1, -1))
        self.interp.set_tensor(self.inp["index"], xq)
        t0 = time.perf_counter()
        self.interp.invoke()
        ms = (time.perf_counter() - t0) * 1000.0
        probs = self._dequantise_out(self.interp.get_tensor(self.out["index"])[0])
        return int(np.argmax(probs)), probs, ms

    def predict_many(self, X):
        preds, probs, times = [], [], []
        for x in X:
            i, p, ms = self.predict_one(x)
            preds.append(i)
            probs.append(p)
            times.append(ms)
        return np.array(preds), np.array(probs), float(np.mean(times))


__all__ = ["TFLiteClassifier", "CLASSES"]
