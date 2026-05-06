document.addEventListener('DOMContentLoaded', () => {
    if (localStorage.getItem('token')) {
        window.location.href = '/index.html';
        return;
    }

    const registerForm = document.getElementById('register-form');
    const registerError = document.getElementById('register-error');
    const registerSuccess = document.getElementById('register-success');
    const registerBtn = document.getElementById('register-btn');
    const usernameInput = document.getElementById('username');
    const passwordInput = document.getElementById('password');

    registerForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        registerError.classList.add('hidden');
        registerSuccess.classList.add('hidden');
        registerBtn.disabled = true;
        registerBtn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Creating account...';

        const username = usernameInput.value;
        const password = passwordInput.value;

        try {
            const formData = new FormData();
            formData.append('username', username);
            formData.append('password', password);

            const response = await fetch('http://localhost:8000/register', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Registration failed');
            }

            registerSuccess.classList.remove('hidden');
            setTimeout(() => {
                window.location.href = '/login.html';
            }, 1500);

        } catch (error) {
            registerError.classList.remove('hidden');
            registerError.querySelector('span').textContent = error.message;
            registerBtn.disabled = false;
            registerBtn.innerHTML = 'Register <i class="fa-solid fa-user-plus"></i>';
        }
    });
});

// Function called by Google Identity Services upon successful login/registration
async function handleGoogleCredentialResponse(response) {
    const credential = response.credential;
    
    try {
        const res = await fetch('http://localhost:8000/google-login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ credential: credential })
        });

        if (!res.ok) {
            const errorData = await res.json();
            throw new Error(errorData.detail || 'Google signup failed');
        }

        const data = await res.json();
        
        // On success, store the JWT token and redirect to main app
        localStorage.setItem('token', data.access_token);
        window.location.href = '/index.html';

    } catch (error) {
        console.error('Google registration error:', error);
        
        const registerError = document.getElementById('register-error');
        if (registerError) {
            registerError.classList.remove('hidden');
            registerError.querySelector('span').textContent = error.message;
        } else {
            alert('Google signup failed: ' + error.message);
        }
    }
}
