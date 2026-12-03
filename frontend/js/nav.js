(() => {
  const navs = [...document.querySelectorAll('.nav-links')];
  if (!navs.length) return;

  (async () => {
    let clerk;
    try { clerk = await Wayfinder.load(); } catch (error) { return; }  // the page still works without it

    const user = clerk.user;
    navs.forEach(nav => {
      const signIn = nav.querySelector('a[href="/login.html"]');
      if (!Wayfinder.signedIn(clerk) || !user) { if (signIn) signIn.textContent = 'Sign in'; return; }

      if (signIn) signIn.remove();
      const greeting = document.createElement('span');
      greeting.className = 'nav-user';
      greeting.textContent = `Hi, ${user.firstName || user.username || user.primaryEmailAddress?.emailAddress || 'traveler'}`;
      const signOut = document.createElement('button');
      signOut.className = 'nav-signout'; signOut.type = 'button'; signOut.textContent = 'Sign out';
      signOut.addEventListener('click', () => Wayfinder.signOut());
      nav.append(greeting, signOut);
    });
  })();
})();
