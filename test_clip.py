from transformers import pipeline
from PIL import Image
import warnings

warnings.filterwarnings('ignore')

try:
    classifier = pipeline("zero-shot-image-classification", model="openai/clip-vit-base-patch32")
    labels = ["VAZ 2106 or Jiguli (Lada)", "Chevrolet Cobalt", "Chevrolet Spark", "Daewoo Nexia", "Chevrolet Malibu", "Lada Largus", "Hyundai", "Kia", "Toyota", "Truck", "Bus", "Mercedes Benz", "BMW"]
    
    img_path = 'uploads/3_20260311110829860696_orig.jpg' 
    image = Image.open(img_path)
    
    res = classifier(image, candidate_labels=labels)
    for r in res:
        print(f"{r['label']}: {r['score']:.4f}")
except Exception as e:
    print("Error:", e)
