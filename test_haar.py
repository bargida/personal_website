import cv2
import easyocr
import traceback

try:
    img = cv2.imread('test_car.jpg')
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    plate_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_russian_plate_number.xml')
    plates = plate_cascade.detectMultiScale(gray, 1.1, 4)
    print("Detected plates (Haar):", plates)
    
    if len(plates) == 0:
        print("No plates detected by Haar cascade.")
        
    reader = easyocr.Reader(['en'], gpu=False)
    for (x, y, w, h) in plates:
        plate_crop = img[y:y+h, x:x+w]
        ocr_res = reader.readtext(plate_crop)
        print("OCR on Haar crop:", ocr_res)
        
except Exception as e:
    print("Error:", e)
    traceback.print_exc()
