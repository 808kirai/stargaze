from ultralytics import YOLO

def build_engine():
    # Load YOLOv8 nano model
    model = YOLO("yolov8n.pt") 
    
    # Export to ONNX format for ultra-fast local inference
    model.export(format="onnx", imgsz=640, dynamic=False)
    print("Model ready: yolov8n.onnx created successfully.")

if __name__ == "__main__":
      build_engine()