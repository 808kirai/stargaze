import io
import base64
import numpy as np
import cv2
from PIL import Image
from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def analyze_celestial_features(img_np):
    """Processes image, verifies space background, and collects structured feature metadata."""
    h, w, _ = img_np.shape
    gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)
    hsv = cv2.cvtColor(img_np, cv2.COLOR_RGB2HSV)
    
    # Space background verification
    dark_pixel_ratio = np.sum(gray < 45) / gray.size
    mean_brightness = np.mean(gray)
    
    if dark_pixel_ratio < 0.35 or mean_brightness > 75:
        return img_np, [], 0

    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    
    _, thresh_bright = cv2.threshold(blurred, 210, 255, cv2.THRESH_BINARY)
    _, thresh_diffuse = cv2.threshold(blurred, 75, 255, cv2.THRESH_BINARY)
    
    contours_bright, _ = cv2.findContours(thresh_bright, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours_diffuse, _ = cv2.findContours(thresh_diffuse, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    detected_objects = []
    
    # Process Diffuse Features (Galaxies & Nebulae)
    for cnt in contours_diffuse:
        area = cv2.contourArea(cnt)
        if (h * w * 0.005) < area < (h * w * 0.70):
            x, y, bw, bh = cv2.boundingRect(cnt)
            mask = np.zeros(gray.shape, dtype=np.uint8)
            cv2.drawContours(mask, [cnt], -1, 255, -1)
            mean_val = cv2.mean(gray, mask=mask)[0]
            sat_val = cv2.mean(hsv[:, :, 1], mask=mask)[0]
            
            if area > (h * w * 0.04) and mean_val > 90:
                label = "Galaxy Core / Structure"
                color = (255, 165, 0)
            elif sat_val > 35:
                label = "Emission Nebula"
                color = (255, 0, 255)
            else:
                label = "Stellar Object Cluster"
                color = (0, 255, 255)
                
            detected_objects.append({"x": x, "y": y, "bw": bw, "bh": bh, "label": label, "color": color})

    # Process High-Intensity Point Sources (Stars)
    for cnt in contours_bright:
        area = cv2.contourArea(cnt)
        perimeter = cv2.arcLength(cnt, True)
        if perimeter > 0 and 5 < area <= (h * w * 0.003):
            circularity = 4 * np.pi * (area / (perimeter * perimeter))
            if circularity > 0.55:
                x, y, bw, bh = cv2.boundingRect(cnt)
                detected_objects.append({"x": x, "y": y, "bw": bw, "bh": bh, "label": "Bright Star Source", "color": (0, 255, 0)})

    output_img = img_np.copy()
    feature_list = []

    for idx, obj in enumerate(detected_objects, start=1):
        x, y, bw, bh = obj["x"], obj["y"], obj["bw"], obj["bh"]
        label, color = obj["label"], obj["color"]
        
        # Draw bounding boxes and index tags on image
        cv2.rectangle(output_img, (x, y), (x + bw, y + bh), color, 2)
        badge_text = f"#{idx} {label}"
        cv2.rectangle(output_img, (x, y - 22), (x + len(badge_text) * 10, y), color, -1)
        cv2.putText(output_img, badge_text, (x + 4, y - 6), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)
        
        # Add metadata to output list
        feature_list.append({
            "id": idx,
            "name": label,
            "dimensions": f"{bw}x{bh}px",
            "coords": f"({x}, {y})"
        })

    return output_img, feature_list, len(detected_objects)

@app.post("/api/detect")
async def detect_objects(file: UploadFile = File(...)):
    contents = await file.read()
    image = Image.open(io.BytesIO(contents)).convert("RGB")
    original_img = np.array(image)

    annotated_img, feature_list, count = analyze_celestial_features(original_img)

    res_img = Image.fromarray(annotated_img)
    buffered = io.BytesIO()
    res_img.save(buffered, format="JPEG")
    base64_str = base64.b64encode(buffered.getvalue()).decode("utf-8")

    if count == 0:
        return {
            "status": "error",
            "message": "No astronomical features found in this image.",
            "objects_detected": 0,
            "features": [],
            "image": f"data:image/jpeg;base64,{base64_str}"
        }

    return {
        "status": "success",
        "message": f"Identified {count} astronomical feature(s).",
        "objects_detected": count,
        "features": feature_list,
        "image": f"data:image/jpeg;base64,{base64_str}"
    }

# Inside app.py (e.g., with uvicorn/fastapi)
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8001, reload=True)