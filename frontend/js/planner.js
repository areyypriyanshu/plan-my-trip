(() => {
    const token = localStorage.getItem('wayfinder_token');
    const nav = document.querySelector('.nav-links');
    const signIn = nav?.querySelector('a[href="/login.html"]');

    if (signIn) {
        signIn.textContent = 'Log in';
    }

    if (token && signIn) {
        signIn.remove();

        const user = document.createElement('span');
        user.className = 'nav-user';
        user.textContent =
            `Hi, ${localStorage.getItem('wayfinder_name') || 'traveler'}`;

        const signOut = document.createElement('button');
        signOut.className = 'nav-signout';
        signOut.type = 'button';
        signOut.textContent = 'Sign out';

        signOut.onclick = () => {
            localStorage.removeItem('wayfinder_token');
            localStorage.removeItem('wayfinder_name');
            sessionStorage.removeItem('trip_request');

            location.assign('/');
        };

        nav.append(user, signOut);
    }
})();

const form = document.querySelector('#trip-form');
const msg = document.querySelector('.form-message');

form.addEventListener('submit', (e) => {
    e.preventDefault();

    const interests = [
        ...document.querySelectorAll('.interests input:checked')
    ].map((i) => i.value);

    if (!interests.length) {
        msg.textContent =
            'Choose at least one interest so your days feel personal.';
        return;
    }

    const d = Object.fromEntries(new FormData(form));

    if (d.end_date <= d.start_date) {
        msg.textContent =
            'Your return date needs to be after your departure date.';
        return;
    }

    sessionStorage.setItem(
        'trip_request',
        JSON.stringify({
            ...d,
            interests
        })
    );

    location = '/results.html?planning=1';
});