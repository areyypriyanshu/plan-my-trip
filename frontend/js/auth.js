(() => {
  const params = new URLSearchParams(location.search);
  const wanted = params.get('return_to');
  // Only a path on this site is followed, never another origin. Parsing
  // against our own origin also defeats backslash tricks like /\evil.com,
  // which browsers normalise into a different host.
  const returnTo = (() => {
    try {
      if (!wanted) return '/planner.html';
      const url = new URL(wanted, location.origin);
      return url.origin === location.origin ? url.pathname + url.search : '/planner.html';
    } catch (_) { return '/planner.html'; }
  })();
  const message = document.querySelector('.form-message');
  const mount = document.querySelector('#clerk-sign-in, #clerk-sign-up');
  if (!mount) return;

  const isSignUp = mount.id === 'clerk-sign-up';

  (async () => {
    try {
      const clerk = await Wayfinder.load();
      if (Wayfinder.signedIn(clerk)) { location.replace(returnTo); return; }

      const options = {
        signInUrl: '/login.html',
        signUpUrl: '/register.html',
        // Our card already carries the heading; Clerk's own header and card
        // chrome would duplicate it and overflow on small screens.
        appearance: {
          elements: {
            rootBox: { width: '100%' },
            cardBox: { width: '100%', boxShadow: 'none' },
            card: { width: '100%', boxShadow: 'none', border: 'none', padding: '0' },
            header: { display: 'none' },
          },
        },
        // Clerk's own redirect wins over the dashboard default, so a person
        // who was sent here from a page returns to it.
        forceRedirectUrl: returnTo,
      };
      if (isSignUp) clerk.mountSignUp(mount, options); else clerk.mountSignIn(mount, options);
      mount.querySelector('.clerk-loading')?.remove();

      // Clerk keeps the session after the person verifies; this is the point
      // at which they have one, whatever route they took to get it.
      clerk.addListener(({ session }) => { if (session) location.replace(returnTo); });
    } catch (error) {
      message.textContent = error.message;
      message.style.color = '';
    }
  })();
})();
