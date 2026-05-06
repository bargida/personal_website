document.addEventListener('DOMContentLoaded', () => {
    // If the user lands on login page but is already logged in, redirect to index
    if (localStorage.getItem('token')) {
        window.location.href = '/index.html';
        return;
    }

    const loginForm = document.getElementById('login-form');
    const loginError = document.getElementById('login-error');
    const loginBtn = document.getElementById('login-btn');
    const usernameInput = document.getElementById('username');
    const passwordInput = document.getElementById('password');

    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        loginError.classList.add('hidden');
        loginBtn.disabled = true;
        loginBtn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Authenticating...';

        const username = usernameInput.value;
        const password = passwordInput.value;

        try {
            // Send login request to FastAPI
            // FastAPI's OAuth2PasswordRequestForm expects x-www-form-urlencoded
            const response = await fetch('http://localhost:8000/login', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                },
                body: new URLSearchParams({
                    'username': username,
                    'password': password
                })
            });

            if (!response.ok) {
                throw new Error('Invalid credentials');
            }

            const data = await response.json();
            
            // On success, store the JWT token and redirect to main app
            localStorage.setItem('token', data.access_token);
            window.location.href = '/index.html';

        } catch (error) {
            loginError.classList.remove('hidden');
            loginBtn.disabled = false;
            loginBtn.innerHTML = 'Sign In <i class="fa-solid fa-arrow-right"></i>';
            loginError.querySelector('span').textContent = error.message;
        }
    });
});

// Function called by Google Identity Services upon successful login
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
            throw new Error(errorData.detail || 'Google login failed');
        }

        const data = await res.json();
        
        // On success, store the JWT token and redirect to main app
        localStorage.setItem('token', data.access_token);
        window.location.href = '/index.html';

    } catch (error) {
        console.error('Google login error:', error);
        
        const loginError = document.getElementById('login-error');
        if (loginError) {
            loginError.classList.remove('hidden');
            loginError.querySelector('span').textContent = error.message;
        } else {
            alert('Google login failed: ' + error.message);
        }
    }
}
