"""
app/services/classifier.py
Real TensorFlow/Keras or NumPy CNN waste classification service with caching.
"""
import os
import time
import hashlib
import threading
import numpy as np
import h5py
from PIL import Image, ImageFilter
from flask import current_app

CATEGORIES = ["Biodegradable", "Recyclable", "Hazardous", "Residual"]

# Prediction cache
_PREDICTION_CACHE = {}
_CACHE_LOCK = threading.Lock()

class NumpyCNNModel:
    """Pure NumPy implementation of a 2-layer CNN matching the HDF5 structure."""
    def __init__(self, model_path):
        self.weights = {}
        with h5py.File(model_path, "r") as f:
            for layer in ["conv1", "conv2", "dense1", "dense2"]:
                self.weights[f"{layer}_kernel"] = np.array(f[layer]["kernel"])
                self.weights[f"{layer}_bias"] = np.array(f[layer]["bias"])

    def _conv2d(self, x, kernel, bias):
        # x shape: (1, H, W, C_in)
        # kernel shape: (kh, kw, C_in, C_out)
        # bias shape: (C_out,)
        _, H, W, C_in = x.shape
        kh, kw, _, C_out = kernel.shape
        H_out = H - kh + 1
        W_out = W - kw + 1
        out = np.zeros((1, H_out, W_out, C_out), dtype=np.float32)
        for i in range(kh):
            for j in range(kw):
                x_slice = x[:, i : i + H_out, j : j + W_out, :]
                out += np.tensordot(x_slice, kernel[i, j], axes=([-1], [0]))
        out += bias
        return out

    def _maxpool2d(self, x, pool_size=(2, 2)):
        _, H, W, C = x.shape
        ph, pw = pool_size
        H_out = H // ph
        W_out = W // pw
        reshaped = x[:, : H_out * ph, : W_out * pw, :].reshape(
            1, H_out, ph, W_out, pw, C
        )
        return np.max(reshaped, axis=(2, 4))

    def _relu(self, x):
        return np.maximum(x, 0.0)

    def _softmax(self, x):
        e = np.exp(x - np.max(x, axis=-1, keepdims=True))
        return e / np.sum(e, axis=-1, keepdims=True)

    def predict(self, x):
        # x: (1, 224, 224, 3)
        # Layer 1: Conv1 + ReLU + MaxPool1
        out = self._conv2d(x, self.weights["conv1_kernel"], self.weights["conv1_bias"])
        out = self._relu(out)
        out = self._maxpool2d(out)  # Shape: (1, 111, 111, 4)

        # Layer 2: Conv2 + ReLU + MaxPool2
        out = self._conv2d(out, self.weights["conv2_kernel"], self.weights["conv2_bias"])
        out = self._relu(out)
        out = self._maxpool2d(out)  # Shape: (1, 54, 54, 8)

        # Flatten
        out = out.reshape(1, -1)  # Shape: (1, 23328)

        # Layer 3: Dense1 + ReLU
        out = np.dot(out, self.weights["dense1_kernel"]) + self.weights["dense1_bias"]
        out = self._relu(out)  # Shape: (1, 32)

        # Layer 4: Dense2 + Softmax
        out = np.dot(out, self.weights["dense2_kernel"]) + self.weights["dense2_bias"]
        probs = self._softmax(out)[0]  # Shape: (4,)
        return probs

class WasteClassifierService:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(WasteClassifierService, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self, model_path=None):
        if self._initialized:
            return
        self.model_path = model_path or os.path.join("models", "waste_classifier.h5")
        self.tf_model = None
        self.numpy_model = None
        self.mode = "uninitialized"
        self._initialized = True

    def load_model(self):
        """Thread-safe lazy loader for the CNN model."""
        if self.mode != "uninitialized":
            return

        with self._lock:
            # Check again inside lock
            if self.mode != "uninitialized":
                return

            if not os.path.exists(self.model_path):
                raise FileNotFoundError(f"Model weights file not found at: {self.model_path}")

            # 1. Try TensorFlow first
            try:
                import tensorflow as tf
                self.tf_model = tf.keras.models.load_model(self.model_path)
                self.mode = "tensorflow"
                print("  [Classifier] Loaded standard TensorFlow model.")
            except Exception:
                # 2. Fall back to pure NumPy CNN Engine
                try:
                    self.numpy_model = NumpyCNNModel(self.model_path)
                    self.mode = "numpy_cnn"
                    print("  [Classifier] Loaded weights into pure NumPy CNN Engine.")
                except Exception as e:
                    self.mode = "failed"
                    raise RuntimeError(f"Failed to load weights into NumPy CNN Engine: {e}")

    def preprocess_image(self, image_path):
        """Image Preprocessing: Resize, Normalize, RGB conversion, Noise reduction."""
        try:
            # 1. Load image and validate basic properties
            img = Image.open(image_path)
            img.verify()  # verification check

            # Re-open after verify() since verify() closes the file pointer or invalidates the state
            img = Image.open(image_path)
            
            # 2. RGB conversion (handles PNG transparency / grayscale)
            if img.mode != "RGB":
                img = img.convert("RGB")

            # 3. Noise Reduction (Gaussian blur with radius=1)
            img = img.filter(ImageFilter.GaussianBlur(radius=1))

            # 4. Resize to 224x224
            img = img.resize((224, 224))

            # 5. Normalize pixel values to [0, 1]
            x = np.array(img, dtype=np.float32) / 255.0

            # 6. Data validation: Check dimensions and value bounds
            if x.shape != (224, 224, 3):
                raise ValueError(f"Unexpected preprocessed shape: {x.shape}")
            if np.isnan(x).any() or np.isinf(x).any():
                raise ValueError("Preprocessed image contains NaN or Inf values")

            # 7. Add batch dimension
            x = np.expand_dims(x, axis=0)
            return x
        except Exception as e:
            raise ValueError(f"Image preprocessing failed (possibly corrupted or invalid image): {e}")

    def predict(self, image_path):
        """Executes inference on preprocessed image."""
        self.load_model()
        t_start = time.perf_counter()

        # 1. Preprocess
        x = self.preprocess_image(image_path)

        # 2. Run inference
        if self.mode == "tensorflow":
            preds = self.tf_model.predict(x, verbose=0)[0]
        elif self.mode == "numpy_cnn":
            preds = self.numpy_model.predict(x)
        else:
            raise RuntimeError("Classifier model is not loaded correctly")

        t_end = time.perf_counter()
        prediction_time_ms = round((t_end - t_start) * 1000, 2)

        # 3. Get results
        idx = int(np.argmax(preds))
        category = CATEGORIES[idx]
        confidence = round(float(preds[idx]) * 100, 2)

        return {
            "category": category,
            "confidence": confidence,
            "prediction_time": prediction_time_ms,
            "mode": self.mode
        }

def classify_waste(image_path=None, description="", filename="", model_path=None):
    """
    Main entry point for classification.
    Implements SHA256 image content caching, validation, and execution.
    """
    if not image_path:
        # If no image is provided, default to Residual with low confidence (50%)
        return {
            "category": "Residual",
            "confidence": 50.0,
            "prediction_time": 0.0,
            "mode": "no_image",
            "explanation": "No image uploaded. Defaulted to Residual category."
        }

    # 1. Prediction Caching (Phase 9)
    try:
        hasher = hashlib.sha256()
        with open(image_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                hasher.update(chunk)
        img_hash = hasher.hexdigest()
    except Exception as e:
        print(f"Error computing file hash: {e}")
        img_hash = None

    if img_hash:
        with _CACHE_LOCK:
            if img_hash in _PREDICTION_CACHE:
                cached_res = _PREDICTION_CACHE[img_hash].copy()
                cached_res["explanation"] = f"Retrieved from prediction cache. Classified as {cached_res['category']} with {cached_res['confidence']}% confidence."
                return cached_res

    # 2. Perform actual classification
    service = WasteClassifierService(model_path=model_path)
    try:
        res = service.predict(image_path)
        
        # Add explanation
        res["explanation"] = f"AI classified image as {res['category']} with {res['confidence']}% confidence (Inference: {res['prediction_time']}ms via {res['mode']})."

        # Cache it
        if img_hash:
            with _CACHE_LOCK:
                _PREDICTION_CACHE[img_hash] = res.copy()

        return res
    except Exception as e:
        print(f"Error during AI classification: {e}")
        # Graceful error details fallback
        return {
            "category": "Residual",
            "confidence": 50.0,
            "prediction_time": 0.0,
            "mode": "error_fallback",
            "explanation": f"AI classification failed ({e}). Defaulted to Residual category."
        }
