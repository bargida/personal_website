import torch
import cv2

try:
    model = torch.hub.load('ultralytics/yolov5', 'custom', path='license_plate_detector.pt')
    print("YOLOv5 Model loaded successfully.")
    
    # Test on test_car.jpg
    img = cv2.imread('test_car.jpg')
    results = model(img)
    print("Boxes:", results.xyxy[0])
except Exception as e:
    print("Error loading model:", e)
    import traceback
    traceback.print_exc()
