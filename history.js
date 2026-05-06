document.addEventListener('DOMContentLoaded', () => {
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

    const loadingIndicator = document.getElementById('loading-indicator');
    const emptyState = document.getElementById('empty-state');
    const historyContainer = document.getElementById('history-container');
    const clearAllBtn = document.getElementById('clear-all-btn');

    if (clearAllBtn) {
        clearAllBtn.addEventListener('click', async () => {
            if (confirm("Are you sure you want to clear all history? This action cannot be undone.")) {
                try {
                    const response = await fetch('http://localhost:8000/history', {
                        method: 'DELETE',
                        headers: {
                            'Authorization': `Bearer ${token}`
                        }
                    });

                    if (response.ok) {
                        historyContainer.innerHTML = '';
                        historyContainer.classList.add('hidden');
                        emptyState.classList.remove('hidden');
                        clearAllBtn.classList.add('hidden');
                    } else {
                        alert("Failed to clear history.");
                    }
                } catch (e) {
                    console.error('Error clearing history:', e);
                }
            }
        });
    }

    async function fetchHistory() {
        try {
            const response = await fetch('http://localhost:8000/history', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });

            if (response.status === 401) {
                localStorage.removeItem('token');
                window.location.href = '/login.html';
                return;
            }

            if (!response.ok) {
                throw new Error('Failed to fetch history');
            }

            const data = await response.json();
            
            loadingIndicator.classList.add('hidden');

            if (data.length === 0) {
                emptyState.classList.remove('hidden');
            } else {
                renderHistory(data);
                historyContainer.classList.remove('hidden');
                if (clearAllBtn) clearAllBtn.classList.remove('hidden');
            }

        } catch (error) {
            console.error('Error fetching history:', error);
            loadingIndicator.innerHTML = `
                <i class="fa-solid fa-triangle-exclamation fa-2x" style="color: #e74c3c;"></i>
                <p style="margin-top: 15px; color: #e74c3c;">Error loading history. Please try again.</p>
            `;
        }
    }

    function renderHistory(historyData) {
        historyContainer.innerHTML = '';
        
        historyData.forEach(item => {
            const date = new Date(item.created_at);
            const formattedDate = date.toLocaleDateString() + ' ' + date.toLocaleTimeString();
            
            // Generate paths that FastAPI can serve statically
            const resPath = `/${item.result_image_path}`;
            const origPath = `/${item.original_image_path}`;
            
            const plateTextHtml = item.detected_plate_text 
                ? `<div class="history-plate" style="margin-top: 10px; font-weight: 500; font-size: 1.05rem;"><i class="fa-solid fa-car-side" style="color: var(--primary-light);"></i> Plate: <span style="color: var(--primary-light);">${item.detected_plate_text}</span></div>`
                : `<div class="history-plate" style="margin-top: 10px; font-weight: 400; font-size: 0.95rem; color: var(--text-muted);"><i class="fa-solid fa-car-side"></i> No Plate Text</div>`;

            const card = document.createElement('div');
            card.className = 'history-card';
            card.innerHTML = `
                <img src="${resPath}" class="history-image" id="img-${item.id}" alt="Detection Result" loading="lazy">
                <div class="history-details">
                    <div class="history-date">
                        <i class="fa-regular fa-clock"></i> ${formattedDate}
                    </div>
                    ${plateTextHtml}
                    <div class="history-controls" style="margin-top: 15px;">
                        <button class="toggle-btn toggle-img-btn" data-id="${item.id}" data-res="${resPath}" data-orig="${origPath}" data-showing="result">
                            <i class="fa-solid fa-eye"></i> Show Original
                        </button>
                        <button class="toggle-btn delete-btn" data-id="${item.id}" style="color: #e74c3c; border-color: #e74c3c;">
                            <i class="fa-solid fa-trash"></i> Delete
                        </button>
                    </div>
                </div>
            `;
            historyContainer.appendChild(card);
        });

        // Add event listeners for toggling image views
        document.querySelectorAll('.toggle-img-btn').forEach(btn => {
            btn.addEventListener('click', function() {
                const id = this.getAttribute('data-id');
                const resPath = this.getAttribute('data-res');
                const origPath = this.getAttribute('data-orig');
                const isShowingResult = this.getAttribute('data-showing') === 'result';
                
                const imgElement = document.getElementById(`img-${id}`);
                
                if (isShowingResult) {
                    imgElement.src = origPath;
                    this.setAttribute('data-showing', 'original');
                    this.innerHTML = '<i class="fa-solid fa-eye"></i> Show Result';
                } else {
                    imgElement.src = resPath;
                    this.setAttribute('data-showing', 'result');
                    this.innerHTML = '<i class="fa-solid fa-eye"></i> Show Original';
                }
            });
        });

        // Add event listeners for deleting specific history items
        document.querySelectorAll('.delete-btn').forEach(btn => {
            btn.addEventListener('click', async function() {
                if (confirm("Delete this history record?")) {
                    const id = this.getAttribute('data-id');
                    try {
                        const response = await fetch(`http://localhost:8000/history/${id}`, {
                            method: 'DELETE',
                            headers: {
                                'Authorization': `Bearer ${token}`
                            }
                        });

                        if (response.ok) {
                            // Remove element from DOM
                            this.closest('.history-card').remove();
                            // Check if history is empty
                            if (historyContainer.children.length === 0) {
                                historyContainer.classList.add('hidden');
                                emptyState.classList.remove('hidden');
                                if (clearAllBtn) clearAllBtn.classList.add('hidden');
                            }
                        } else {
                            alert("Failed to delete the record.");
                        }
                    } catch (e) {
                        console.error('Error deleting history item:', e);
                    }
                }
            });
        });
    }

    fetchHistory();
});
