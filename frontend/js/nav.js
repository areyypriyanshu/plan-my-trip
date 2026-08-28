(() => {
    const token = localStorage.getItem('wayfinder_token');

    document
        .querySelectorAll('a[href="/login.html"]')
        .forEach((link) => {
            link.textContent = 'Log in';
        });

    if (!token) return;

    document.querySelectorAll('.nav-links').forEach((nav) => {
        const signIn = nav.querySelector('a[href="/login.html"]');

        if (signIn) {
            signIn.remove();
        }

        const user = document.createElement('span');
        user.className = 'nav-user';
        user.textContent =
            `Hi, ${localStorage.getItem('wayfinder_name') || 'traveler'}`;

        const signOut = document.createElement('button');
        signOut.className = 'nav-signout';
        signOut.type = 'button';
        signOut.textContent = 'Sign out';

        signOut.addEventListener('click', () => {
            localStorage.removeItem('wayfinder_token');
            localStorage.removeItem('wayfinder_name');

            sessionStorage.removeItem('trip_request');

            location.assign('/');
        });

        nav.append(user, signOut);
    });
})();