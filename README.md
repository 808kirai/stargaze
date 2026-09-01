Celestial Image AI Detector

A full-stack computer vision Model designed to detect and catalog space and sky targets in real time. Built with a custom Python backend using (FastAPI/OpenCV) and a lightweight, space-themed frontend.


Overview

I built this project to experiment with combining computer vision with an interactive web UI. The app lets users either upload static deep-space imagery or stream their webcam feed to run object detection. The backend processes the frames, draws precise bounding boxes around target bright sources (like stars, nebulae, or clusters), and returns structured coordinate data to a side panel in the frontend.


Below are the features

1;Dual Capture Pipeline - Supports both direct image file uploads (`.png`, `.jpg`) and live webcam captures via the browser.
2;Computer Vision target Identification - Identifies bright astronomical sources, draws visual bounding boxes, and calculates feature dimensions.
3;Interactive side Catalog - Displays cataloged target IDs, target names, and bounding dimensions in real-time alongside the processed output.
4;Custom Design Interface - UI styled with an iOS SF Pro design language, dark celestial theme (deep space blue, black, slate), and CSS space animations.


Tech Stack

FrontEnd - HTML5, CSS3 (Flexbox/Grid, Animations), JavaScript (Fetch API, HTML5 Canvas, MediaDevices API)
BackEnd - Python 3, FastAPI, Uvicorn (ASGI Server), OpenCV, NumPy
CORS MiddleWare - Configured for cross-origin frontend/backend integration


Project Structure

text
├── app.py              - FastAPI server & image processing logic (OpenCV)
├── index.html          - Web application UI structure
├── style.css           - Custom celestial theme & CSS animations
├── script.js           - Async API fetch logic, webcam streaming & canvas handling
├── requirements.txt    - Python backend dependencies
└── README.md           - Project documentation