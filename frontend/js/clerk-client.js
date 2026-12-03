/* Sign-in shared by every page.
 *
 * Clerk is loaded from the instance named by the publishable key, which the
 * server hands over at /api/config so no key is written into this file. A
 * page calls Wayfinder.authFetch() instead of fetch() and the short-lived
 * session token is attached for it; the server checks that token itself.
 */
(() => {
  'use strict';

  let starting = null;

  const appearance = {
    variables: {
      colorPrimary: '#16302b',
      colorBackground: '#fffdf8',
      colorText: '#16302b',
      colorTextSecondary: '#496058',
      colorInputBackground: '#fffdf8',
      colorInputText: '#16302b',
      colorDanger: '#bd4024',
      fontFamily: "'DM Sans', sans-serif",
      borderRadius: '2px',
    },
  };

  function addScript(src, attributes = {}) {
    return new Promise((resolve, reject) => {
      const element = document.createElement('script');
      element.src = src;
      element.async = false;
      element.crossOrigin = 'anonymous';
      Object.entries(attributes).forEach(([name, value]) => element.setAttribute(name, value));
      element.addEventListener('load', () => resolve());
      element.addEventListener('error', () => reject(new Error('Could not reach the sign-in service.')));
      document.head.append(element);
    });
  }

  async function start() {
    if (window.Clerk && window.Clerk.loaded) return window.Clerk;

    const response = await fetch('/api/config');
    const config = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(config.error || 'Sign-in is not configured on this server.');

    const host = config.clerk_frontend_api;
    await addScript(`https://${host}/npm/@clerk/ui@1/dist/ui.browser.js`);
    await addScript(`https://${host}/npm/@clerk/clerk-js@6/dist/clerk.browser.js`, {
      'data-clerk-publishable-key': config.clerk_publishable_key,
    });
    if (!window.Clerk || typeof window.Clerk.load !== 'function') {
      throw new Error('The sign-in service did not start. Please reload the page.');
    }
    await window.Clerk.load({ ui: { ClerkUI: window.__internal_ClerkUICtor }, appearance });
    return window.Clerk;
  }

  function load() {
    if (!starting) {
      starting = start().catch((error) => {
        starting = null;
        throw error;
      });
    }
    return starting;
  }

  const signedIn = (clerk) => Boolean(clerk.isSignedIn || clerk.session);

  function signInUrl() {
    const here = location.pathname + location.search;
    return `/login.html?return_to=${encodeURIComponent(here)}`;
  }

  async function token() {
    const clerk = await load();
    return clerk.session ? clerk.session.getToken() : null;
  }

  /* fetch() with the session token attached. A page that is signed out is sent
     to the sign-in page and brought back here afterwards. */
  async function authFetch(input, options = {}) {
    const session = await token();
    if (!session) {
      location.assign(signInUrl());
      throw new Error('Please sign in to continue.');
    }
    return fetch(input, {
      ...options,
      headers: { ...(options.headers || {}), Authorization: `Bearer ${session}` },
    });
  }

  /* For a page that only signed-in people should see. */
  async function requireSession() {
    const clerk = await load();
    if (signedIn(clerk)) return clerk;
    location.assign(signInUrl());
    return null;
  }

  async function currentUser() {
    const clerk = await load();
    return clerk.user || null;
  }

  async function signOut() {
    const clerk = await load();
    sessionStorage.clear();
    await clerk.signOut();
    location.assign('/');
  }

  window.Wayfinder = { load, authFetch, requireSession, currentUser, signOut, signedIn, appearance };
})();
