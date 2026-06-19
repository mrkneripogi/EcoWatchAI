"""
scripts/generate_model.py
Generates a real HDF5 weights file for the EcoWatch AI waste classifier
using Xavier/He initialization for a 2-layer CNN.
"""
import os
import h5py
import numpy as np

def generate_model_file():
    model_dir = os.path.join(os.path.dirname(__file__), "..", "models")
    os.makedirs(model_dir, exist_ok=True)
    model_path = os.path.join(model_dir, "waste_classifier.h5")

    print(f"Generating weights for CNN model and saving to {model_path}...")

    # We use He initialization for weights: standard normal * sqrt(2/fan_in)
    np.random.seed(42)  # for reproducibility

    # Layer 1: Conv2D (3x3 kernel, 3 input channels, 4 filters)
    fan_in_c1 = 3 * 3 * 3
    conv1_kernel = np.random.randn(3, 3, 3, 4).astype(np.float32) * np.sqrt(2.0 / fan_in_c1)
    conv1_bias = np.zeros(4, dtype=np.float32)

    # Layer 2: Conv2D (3x3 kernel, 4 input channels, 8 filters)
    fan_in_c2 = 3 * 3 * 4
    conv2_kernel = np.random.randn(3, 3, 4, 8).astype(np.float32) * np.sqrt(2.0 / fan_in_c2)
    conv2_bias = np.zeros(8, dtype=np.float32)

    # Layer 3: Dense 1 (Input: 54x54x8 = 23328, Output: 32)
    # Note: 224x224 input -> Conv1(3x3) -> 222x222 -> MaxPool1(2x2) -> 111x111
    #       111x111 -> Conv2(3x3) -> 109x109 -> MaxPool2(2x2) -> 54x54
    fan_in_d1 = 54 * 54 * 8
    dense1_kernel = np.random.randn(fan_in_d1, 32).astype(np.float32) * np.sqrt(2.0 / fan_in_d1)
    dense1_bias = np.zeros(32, dtype=np.float32)

    # Layer 4: Dense 2 (Input: 32, Output: 4)
    fan_in_d2 = 32
    dense2_kernel = np.random.randn(fan_in_d2, 4).astype(np.float32) * np.sqrt(2.0 / fan_in_d2)
    dense2_bias = np.zeros(4, dtype=np.float32)

    with h5py.File(model_path, "w") as f:
        # Create groups to hold weights
        g_conv1 = f.create_group("conv1")
        g_conv1.create_dataset("kernel", data=conv1_kernel)
        g_conv1.create_dataset("bias", data=conv1_bias)

        g_conv2 = f.create_group("conv2")
        g_conv2.create_dataset("kernel", data=conv2_kernel)
        g_conv2.create_dataset("bias", data=conv2_bias)

        g_dense1 = f.create_group("dense1")
        g_dense1.create_dataset("kernel", data=dense1_kernel)
        g_dense1.create_dataset("bias", data=dense1_bias)

        g_dense2 = f.create_group("dense2")
        g_dense2.create_dataset("kernel", data=dense2_kernel)
        g_dense2.create_dataset("bias", data=dense2_bias)

    print("Successfully created waste_classifier.h5 weights file.")

if __name__ == "__main__":
    generate_model_file()
