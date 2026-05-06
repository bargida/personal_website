document.addEventListener('DOMContentLoaded', () => {
    // Authentication Check
    const token = localStorage.getItem('token');
    if (!token) {
        window.location.href = '/login.html';
        return;
    }

    const logoutBtn = document.getElementById('logout-btn');
    logoutBtn.addEventListener('click', () => {
        localStorage.removeItem('token');
        window.location.href = '/login.html';
    });

    const dropArea = document.getElementById('drop-area');
    const fileElem = document.getElementById('fileElem');
    const previewContainer = document.getElementById('preview-container');
    const previewImage = document.getElementById('preview-image');
    const resultContainer = document.getElementById('result-container');
    const resultImage = document.getElementById('result-image');
    
    const detectBtn = document.getElementById('detect-btn');
    const resetBtn = document.getElementById('reset-btn');
    const newScanBtn = document.getElementById('new-scan-btn');
    const scanLine = document.getElementById('scan-line');

    let currentFile = null;

    // Prevent default drag behaviors
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropArea.addEventListener(eventName, preventDefaults, false);
        document.body.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    // Highlight drop area when item is dragged over it
    ['dragenter', 'dragover'].forEach(eventName => {
        dropArea.addEventListener(eventName, () => dropArea.classList.add('highlight'), false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropArea.addEventListener(eventName, () => dropArea.classList.remove('highlight'), false);
    });

    // Handle dropped files
    dropArea.addEventListener('drop', handleDrop, false);

    function handleDrop(e) {
        let dt = e.dataTransfer;
        let files = dt.files;
        handleFiles(files);
    }

    // Handle selected files
    fileElem.addEventListener('change', function() {
        handleFiles(this.files);
    });

    function handleFiles(files) {
        if (files.length > 0) {
            const file = files[0];
            if (file.type.startsWith('image/')) {
                currentFile = file;
                previewFile(file);
            } else {
                alert('Please upload an image file (e.g., .jpg, .png).');
            }
        }
    }

    function previewFile(file) {
        let reader = new FileReader();
        reader.readAsDataURL(file);
        reader.onloadend = function() {
            previewImage.src = reader.result;
            dropArea.classList.add('hidden');
            previewContainer.classList.remove('hidden');
            resultContainer.classList.add('hidden');
        }
    }

    // Reset workflow
    function resetUI() {
        currentFile = null;
        fileElem.value = '';
        previewImage.src = '';
        resultImage.src = '';
        dropArea.classList.remove('hidden');
        previewContainer.classList.add('hidden');
        resultContainer.classList.add('hidden');
        scanLine.classList.add('hidden');
        detectBtn.disabled = false;
        detectBtn.innerHTML = '<i class="fa-solid fa-microchip"></i> Detect Plate';
        
        const detectedTextContainer = document.getElementById('detected-text-container');
        if (detectedTextContainer) {
            detectedTextContainer.style.display = 'none';
        }
    }

    resetBtn.addEventListener('click', resetUI);
    newScanBtn.addEventListener('click', resetUI);

    // Detect Plate API Call
    detectBtn.addEventListener('click', async () => {
        if (!currentFile) return;

        // UI Scanning State
        detectBtn.disabled = true;
        detectBtn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Processing...';
        scanLine.classList.remove('hidden');

        try {
            // Create FormData to send the file
            const formData = new FormData();
            formData.append('file', currentFile);

            // Fetch to backend with Authorization header
            const response = await fetch('http://localhost:8000/detect', {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`
                },
                body: formData
            });

            if (response.status === 401) {
                // Token expired or invalid
                localStorage.removeItem('token');
                window.location.href = '/login.html';
                return;
            }

            if (!response.ok) {
                // If the backend returns an error message JSON (e.g. 500 Internal Server error)
                let errorMsg = 'Detection failed';
                try {
                    const errorJson = await response.json();
                    errorMsg = errorJson.detail || errorMsg;
                } catch(e) {}
                throw new Error(errorMsg);
            }

            // Expecting the backend to return JSON with processed image URL and OCR text
            const data = await response.json();
            
            // Show result image
            resultImage.src = data.result_image;
            
            // Show OCR text if found
            const detectedTextContainer = document.getElementById('detected-text-container');
            const detectedTextSpan = document.getElementById('detected-text');
            if (detectedTextContainer && detectedTextSpan) {
                if (data.detected_text) {
                    detectedTextSpan.textContent = data.detected_text;
                    detectedTextContainer.style.display = 'block';
                } else {
                    detectedTextSpan.textContent = "No plates detected";
                    detectedTextContainer.style.display = 'none';
                }
            }

            previewContainer.classList.add('hidden');
            resultContainer.classList.remove('hidden');

        } catch (error) {
            console.error('Error:', error);
            alert(`Error processing image. Make sure the backend API is running on http://localhost:8000.\n\nDetails: ${error.message}`);
        } finally {
            // Restore UI state
            detectBtn.disabled = false;
            detectBtn.innerHTML = '<i class="fa-solid fa-microchip"></i> Detect Plate';
            scanLine.classList.add('hidden');
        }
    });
});
