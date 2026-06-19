# Waste Classifier Model

This folder is where the optional TensorFlow waste classification model goes.

## The app runs without a model

EcoWatch AI works out of the box with **no model file**. When no model is
present, the classifier in `app/services/classifier.py` uses a keyword based
fallback that reads the report description and filename to decide the waste
category, severity, confidence, and priority. This is enough to run, demo, and
defend the project.

## Adding a real model

If you want real image based classification:

1. Train or obtain a Keras CNN image classifier.
2. The model must output **four classes in this exact order**:
   1. Biodegradable
   2. Recyclable
   3. Hazardous
   4. Residual
3. The expected input size is **224 x 224 x 3** (RGB). If your model uses a
   different size, adjust `IMG_SIZE` in `app/services/classifier.py`.
4. Save the model as:

   ```
   models/waste_classifier.h5
   ```

5. Install the optional AI dependencies. In `requirements.txt`, uncomment:

   ```
   tensorflow==2.16.1
   opencv-python==4.10.0.84
   ```

   then run `pip install -r requirements.txt` again.

6. Restart the app. The classifier detects the file and switches to model mode
   automatically. No other code changes are needed.

## How the app loads the model

The path is read from `config.py` as `MODEL_PATH`, which defaults to
`models/waste_classifier.h5`. The classifier only attempts to load TensorFlow if
both the file exists and the library is importable, so a missing model or a
missing library will never crash the app. It simply falls back to keyword mode.

## Suggested datasets for training

- TrashNet
- TACO (Trash Annotations in Context)
- Kaggle "Waste Classification Data"

Map your dataset's labels onto the four categories above before training so the
output order matches what the app expects.
