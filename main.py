import io
import cv2
import numpy as np
from datetime import datetime, timedelta
import bcrypt
from jose import JWTError, jwt
from fastapi import FastAPI, File, UploadFile, Depends, HTTPException, status, Form
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.responses import Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import torch
from sqlalchemy.orm import Session
import os
from pydantic import BaseModel
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from ultralytics import YOLO
import easyocr
import ssl
import re
from transformers import pipeline
from PIL import Image
import warnings

warnings.filterwarnings('ignore')

# Workaround for SSL certificate verification issue on macOS (for PyTorch/EasyOCR downloads)
ssl._create_default_https_context = ssl._create_unverified_context

# Initialize zero-shot classifier for car makes and models
clip_classifier = pipeline("zero-shot-image-classification", model="openai/clip-vit-base-patch32")
clip_labels = ["VAZ 2106 or Jiguli (Lada)", "Chevrolet Cobalt", "Chevrolet Spark", "Daewoo Nexia", "Chevrolet Malibu", "Lada Largus", "Hyundai", "Kia", "Toyota", "Mercedes Benz", "BMW", "Audi", "Truck", "Bus", "Minivan", "Car"]


# Initialize EasyOCR reader (this will download models on first run if needed)
reader = easyocr.Reader(['en'], gpu=False)

# Initialize Haar Cascade for Russian License Plates
plate_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_russian_plate_number.xml')

# Workaround for PyTorch 2.6+ where weights_only=True is the default
# YOLOv8 relies on pickling custom classes, so we need to override this
_original_torch_load = torch.load
def _patched_torch_load(*args, **kwargs):
    kwargs['weights_only'] = False
    return _original_torch_load(*args, **kwargs)
torch.load = _patched_torch_load

from database import engine, get_db
import database_models as models

# Create database tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Car License Plate Detection API")

# Ensure upload/result directories exist
os.makedirs("uploads", exist_ok=True)
os.makedirs("results", exist_ok=True)

# Allow CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Authentication Config ---
SECRET_KEY = "supersecretkey_change_in_production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

def verify_password(plain_password, hashed_password):
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def get_password_hash(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None:
        raise credentials_exception
        
    return user

@app.post("/register")
async def register(
    username: str = Form(...), 
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    # Check if user exists
    user = db.query(models.User).filter(models.User.username == username).first()
    if user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    # Create new user
    hashed_password = get_password_hash(password)
    new_user = models.User(username=username, hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return {"message": "User registered successfully"}

@app.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    print(f"DEBUG LOGIN: username='{form_data.username}', password='{form_data.password}'")
    
    user = db.query(models.User).filter(models.User.username == form_data.username).first()
    
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

# --- Google Sign-In Config ---
GOOGLE_CLIENT_ID = "YOUR_GOOGLE_CLIENT_ID"

class GoogleLoginRequest(BaseModel):
    credential: str

@app.post("/google-login")
async def google_login(request: GoogleLoginRequest, db: Session = Depends(get_db)):
    try:
        # Verify the token with Google
        # Note: If you have a real client ID, it enforces that the token was minted for your app.
        # Since this is a placeholder, we won't strictly verify the AUDIENCE if the client ID is placeholder,
        # but the library expects a real ID to verify audience. 
        # For testing purposes without a real client ID, token verification will fail.
        # The user must replace GOOGLE_CLIENT_ID with a real one for this to work.
        idinfo = id_token.verify_oauth2_token(
            request.credential, google_requests.Request(), GOOGLE_CLIENT_ID
        )
        email = idinfo.get("email")
        if not email:
            raise HTTPException(status_code=400, detail="Invalid Google token: No email found")
            
        # Check if user exists, else create
        user = db.query(models.User).filter(models.User.username == email).first()
        if not user:
            # Create user with a dummy password
            hashed_password = get_password_hash("google_sso_dummy_pwd")
            user = models.User(username=email, hashed_password=hashed_password)
            db.add(user)
            db.commit()
            db.refresh(user)
            
        # Generate our app's JWT access token
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.username}, expires_delta=access_token_expires
        )
        return {"access_token": access_token, "token_type": "bearer"}
    except ValueError as e:
        print(f"Google Token Verification Error: {e}")
        raise HTTPException(status_code=401, detail="Invalid Google credential")

# Standard YOLOv8 fallback since custom YOLOv5 is broken
model = YOLO('yolov8n.pt')

@app.post("/detect")
async def detect_plate(
    file: UploadFile = File(...), 
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Read image bytes
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    # 1. Run YOLOv8 detection (classes=[2, 3, 5, 7] filters for car, motorcycle, bus, truck)
    results = model(img, classes=[2, 3, 5, 7])
    
    detected_info_overall = []

    # 2. Draw bounding boxes based on YOLO results and read text
    for r in results:
        boxes = r.boxes
        for box in boxes:
            # We assume the model is trained to detect cars/license plates
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            conf = float(box.conf[0])
            cls_id = int(box.cls[0])
            class_name = model.names[cls_id]
            
            # --- OCR Pipeline ---
            # 1. Crop the bounding box (ensure coordinates are within image bounds)
            h, w = img.shape[:2]
            cx1, cy1, cx2, cy2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
            
            # Only process if crop is valid
            plate_text = ""
            if cx2 > cx1 and cy2 > cy1:
                cropped_plate = img[cy1:cy2, cx1:cx2]
                
                # 2. Extract plate using Haar Cascade
                gray_plate = cv2.cvtColor(cropped_plate, cv2.COLOR_BGR2GRAY)
                plates = plate_cascade.detectMultiScale(gray_plate, scaleFactor=1.1, minNeighbors=4, minSize=(30, 10))
                
                if len(plates) > 0:
                    for (px, py, pw, ph) in plates:
                        plate_region = gray_plate[py:py+ph, px:px+pw]
                        
                        # Preprocess plate region
                        bfilter = cv2.bilateralFilter(plate_region, 11, 17, 17)
                        _, thresh = cv2.threshold(bfilter, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
                        
                        # Read text using EasyOCR
                        ocr_result = reader.readtext(thresh, allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
                        if ocr_result:
                            raw_text = " ".join([res[1] for res in ocr_result])
                            clean_text = re.sub(r'[^A-Z0-9 ]', '', raw_text.upper())
                            plate_text += " " + clean_text
                else:
                    # Fallback if Haar Cascade doesn't detect a plate, run OCR on the bottom half of the car
                    car_h = gray_plate.shape[0]
                    bottom_half = gray_plate[int(car_h * 0.5):, :]
                    
                    bfilter_bottom = cv2.bilateralFilter(bottom_half, 11, 17, 17)
                    _, thresh_bottom = cv2.threshold(bfilter_bottom, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
                    
                    ocr_result_bottom = reader.readtext(thresh_bottom, allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
                    if ocr_result_bottom:
                        raw_text = " ".join([res[1] for res in ocr_result_bottom])
                        clean_text = re.sub(r'[^A-Z0-9 ]', '', raw_text.upper())
                        plate_text = clean_text

            # 4. Clarify Car Model using Zero-Shot classifier
            # Crop the whole car for classification
            cropped_car = img[max(0, y1):min(img.shape[0], y2), max(0, x1):min(img.shape[1], x2)]
            
            # Use CLIP classifier if crop is valid
            if cropped_car.shape[0] > 0 and cropped_car.shape[1] > 0:
                pil_car = Image.fromarray(cv2.cvtColor(cropped_car, cv2.COLOR_BGR2RGB))
                clip_res = clip_classifier(pil_car, candidate_labels=clip_labels)
                
                # Take the highest confidence label
                best_label = clip_res[0]['label']
                best_score = clip_res[0]['score']
                
                # Format string
                class_desc = best_label
                if best_label in ["Truck", "Bus", "Minivan", "Car"]:
                    # If it just predicts generic Truck/Bus, maybe append it
                    class_desc = best_label
            else:
                class_desc = class_name.capitalize()
                best_score = conf

            # Keep track of info for JSON
            info_str = f"{class_desc} ({best_score:.2f})"
            if plate_text.strip():
                info_str += f" | Plate: {plate_text.strip()}"
            detected_info_overall.append(info_str)

            # Draw a thick green bounding box around the detected object.
            cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), 4)
            
            # Draw the label with OCR text if available, else just "Detection"
            label_text = info_str
            cv2.putText(img, label_text, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)

    # Join multiple plates if multiple detected
    final_detected_text = "\n".join(detected_info_overall) if detected_info_overall else None

    # 3. Save images to disk
    # Generate unique filenames based on timestamp
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
    original_filename = f"uploads/{current_user.id}_{timestamp}_orig.jpg"
    result_filename = f"results/{current_user.id}_{timestamp}_res.jpg"
    
    # Write original image
    with open(original_filename, "wb") as f:
        f.write(contents)
    
    # Write result image
    cv2.imwrite(result_filename, img)

    # 4. Save to Database History
    history_entry = models.DetectionHistory(
        user_id=current_user.id,
        original_image_path=original_filename,
        result_image_path=result_filename,
        detected_plate_text=final_detected_text
    )
    db.add(history_entry)
    db.commit()

    # Convert image to URL instead of pure bytes so frontend can use JSON
    return JSONResponse(status_code=200, content={
        "message": "Detection complete",
        "original_image": f"/{original_filename}",
        "result_image": f"/{result_filename}",
        "detected_text": final_detected_text
    })

@app.get("/history")
async def get_history(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    histories = db.query(models.DetectionHistory)\
                  .filter(models.DetectionHistory.user_id == current_user.id)\
                  .order_by(models.DetectionHistory.created_at.desc())\
                  .all()
    
    result = []
    for h in histories:
        result.append({
            "id": h.id,
            "original_image_path": h.original_image_path,
            "result_image_path": h.result_image_path,
            "detected_plate_text": h.detected_plate_text,
            "created_at": h.created_at.isoformat()
        })
        
    return JSONResponse(content=result)

@app.delete("/history")
async def clear_all_history(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    histories = db.query(models.DetectionHistory).filter(models.DetectionHistory.user_id == current_user.id).all()
    for h in histories:
        if os.path.exists(h.original_image_path):
            os.remove(h.original_image_path)
        if os.path.exists(h.result_image_path):
            os.remove(h.result_image_path)
    db.query(models.DetectionHistory).filter(models.DetectionHistory.user_id == current_user.id).delete()
    db.commit()
    return {"message": "All history cleared"}

@app.delete("/history/{history_id}")
async def delete_history(
    history_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    history = db.query(models.DetectionHistory).filter(
        models.DetectionHistory.id == history_id, 
        models.DetectionHistory.user_id == current_user.id
    ).first()
    if not history:
        raise HTTPException(status_code=404, detail="History not found")
    if os.path.exists(history.original_image_path):
        os.remove(history.original_image_path)
    if os.path.exists(history.result_image_path):
        os.remove(history.result_image_path)
    db.delete(history)
    db.commit()
    return {"message": "History deleted"}

# Mount the static files to serve the frontend directly from FastAPI
# This should be mounted last so it doesn't intercept the /detect API route
app.mount("/", StaticFiles(directory=".", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
