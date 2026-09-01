let videoStream = null;

async function toggleCamera() {
    const cameraContainer = document.getElementById('cameraContainer');
    const webcam = document.getElementById('webcam');
    const toggleBtn = document.getElementById('cameraToggleBtn');

    if (videoStream) {
        videoStream.getTracks().forEach(track => track.stop());
        videoStream = null;
        webcam.srcObject = null;
        cameraContainer.style.display = 'none';
        toggleBtn.innerText = "Use Camera";
    } else {
        try {
            videoStream = await navigator.mediaDevices.getUserMedia({ 
                video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } } 
            });
            webcam.srcObject = videoStream;
            cameraContainer.style.display = 'flex';
            toggleBtn.innerText = "Close Camera";
        } catch (err) {
            console.error("Camera access error:", err);
            alert("Unable to access camera.");
        }
    }
}

async function captureFromCamera() {
    if (!videoStream) return;
    const webcam = document.getElementById('webcam');
    const canvas = document.getElementById('captureCanvas');
    const context = canvas.getContext('2d');

    canvas.width = webcam.videoWidth;
    canvas.height = webcam.videoHeight;
    context.drawImage(webcam, 0, 0, canvas.width, canvas.height);

    canvas.toBlob((blob) => {
        const file = new File([blob], "camera_capture.jpg", { type: "image/jpeg" });
        sendToBackend(file);
    }, "image/jpeg");
}

async function analyzeImage() {
    const fileInput = document.getElementById('imageInput');
    const statusText = document.getElementById('statusText');

    if (!fileInput.files[0]) {
        statusText.innerText = "Please select an image file first or use the camera.";
        statusText.style.color = "#f87171";
        return;
    }
    sendToBackend(fileInput.files[0]);
}

async function sendToBackend(file) {
    const statusText = document.getElementById('statusText');
    const outputImage = document.getElementById('outputImage');
    const analyzeBtn = document.getElementById('analyzeBtn');
    const featureListContainer = document.getElementById('featureListContainer');
    const featureList = document.getElementById('featureList');

    analyzeBtn.disabled = true;
    analyzeBtn.innerText = "Processing...";
    statusText.innerText = "Analyzing astronomical features...";
    statusText.style.color = "#60a5fa";
    outputImage.style.display = "none";
    featureListContainer.style.display = "none";
    featureList.innerHTML = "";

    const formData = new FormData();
    formData.append("file", file);

    try {
        // Updated port from 8000 to 8001
        const response = await fetch("http://127.0.0.1:8001/api/detect", {
            method: "POST",
            body: formData
        });

        if (!response.ok) throw new Error(`Server returned code ${response.status}`);

        const data = await response.json();

        outputImage.src = data.image;
        outputImage.style.display = "block";

        if (data.status === "success") {
            statusText.innerText = `Analysis Complete: ${data.message}`;
            statusText.style.color = "#4ade80";

            // Populate side list
            data.features.forEach(item => {
                const li = document.createElement('li');
                li.className = 'feature-item';
                li.innerHTML = `
                    <span class="feature-id">#${item.id}</span>
                    <div class="feature-details">
                        <strong>${item.name}</strong>
                        <small>Bounding Size: ${item.dimensions}</small>
                    </div>
                `;
                featureList.appendChild(li);
            });
            featureListContainer.style.display = "block";

        } else {
            statusText.innerText = `Error: ${data.message}`;
            statusText.style.color = "#f87171";
        }
    } catch (error) {
        console.error("Error analyzing image:", error);
        statusText.innerText = "Error connecting to Python backend.";
        statusText.style.color = "#f87171";
    } finally {
        analyzeBtn.disabled = false;
        analyzeBtn.innerText = "Analyze Sky";
    }
}