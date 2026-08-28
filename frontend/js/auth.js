const form = document.querySelector('form');
const isRegisterPage = form?.id === 'register-form';
if (form) {
    form.querySelector('button[type="submit"]').innerHTML =
        `${isRegisterPage ? 'Sign up' : 'Log in'} <b>→</b>`;

    const alternate = document.querySelector('.auth form + p a');

    if (alternate) {
        alternate.textContent = isRegisterPage ? 'Log in' : 'Sign up';
    }
}

form?.addEventListener('submit', async (e) => {
    e.preventDefault();

    const message = document.querySelector('.form-message');

    message.textContent = '';

    const isRegister = form.id === 'register-form';

    const body = Object.fromEntries(new FormData(form));

    try {
        const res = await fetch(
            `/api/auth/${isRegister ? 'register' : 'login'}`,
            {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(body)
            }
        );

        const data = await res.json();

        if (!res.ok) {
            throw Error(data.error);
        }

        if (isRegister) {
            message.style.color = '#d7e85d';
            message.textContent =
                'Account created — redirecting to log in.';

            setTimeout(() => {
                location = '/login.html';
            }, 750);
        } else {
            localStorage.setItem('wayfinder_token', data.token);
            localStorage.setItem('wayfinder_name', data.name);

            location = '/planner.html';
        }
    } catch (err) {
        message.style.color = '';
        message.textContent = err.message;
    }
});