"""Extract CLIP embedding from an image file. Called by Go backend.

Usage: python3 extract_embedding.py <image_path>
Output: JSON array of floats (512-dim vector) to stdout.
"""

import sys
import json
import torch
from PIL import Image
from transformers import CLIPProcessor, CLIPModel

MODEL_NAME = "openai/clip-vit-base-patch32"

_model = None
_processor = None

def load_model():
    global _model, _processor
    if _model is None:
        _model = CLIPModel.from_pretrained(MODEL_NAME)
        _processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    return _model, _processor

def extract(image_path: str) -> list[float]:
    model, processor = load_model()
    image = Image.open(image_path).convert("RGB")
    inputs = processor(images=image, return_tensors="pt")
    with torch.no_grad():
        features = model.get_image_features(**inputs)
    features = features / features.norm(p=2, dim=-1, keepdim=True)
    return features[0].tolist()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 extract_embedding.py <image_path>", file=sys.stderr)
        sys.exit(1)
    embedding = extract(sys.argv[1])
    print(json.dumps(embedding))
