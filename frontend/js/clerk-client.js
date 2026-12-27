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

  /* Empty when the API is same-origin; api-config.js sets the Render address
     when this page is served statically from Cloudflare Pages. */
  const apiBase = (window.WAYFINDER_API_BASE || '').replace(/\/$/, '');
  const apiUrl = (path) => {
    // The session token must only ever travel to our own API.
    if (!String(path).startsWith('/api/')) throw new Error('Refusing to send the session token outside the API.');
    return apiBase + path;
  };

  /* A free Render instance sleeps when idle and takes about a minute to
     wake. Pinging health as soon as any page loads starts that wake-up while
     the visitor reads or fills the form, instead of after they submit. */
  if (apiBase) fetch(`${apiBase}/api/health`).catch(() => {});

  /* While a sleeping free instance wakes, requests can fail or answer 503
     for about a minute. Idempotent reads retry through that window instead
     of showing a broken sign-in to the first visitor. The plan POST never
     retries: if it reached the server, a retry would spend model quota and
     a daily-limit slot twice. */
  async function wakeFetch(input, options = {}) {
    const deadline = Date.now() + 75000;
    let delay = 2000;
    for (;;) {
      try {
        const response = await fetch(input, options);
        if (![502, 503, 504].includes(response.status) || Date.now() >= deadline) return response;
      } catch (error) {
        if (Date.now() >= deadline) throw error;
      }
      await new Promise((resolve) => setTimeout(resolve, delay));
      delay = Math.min(delay * 2, 10000);
    }
  }

  const appearance = {
    variables: {
      colorPrimary: '#16302b',
      colorBackground: '#fffdf8',
      colorText: '#16302b',
      colorTextSecondary: '#496058',
      colorInputBackground: '#fffdf8',
      colorInputText: '#16302b',
      colorDanger: '#bd4024',
      fontFamily: "'Manrope', sans-serif",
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

    const response = await wakeFetch(apiUrl('/api/config'));
    const config = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(config.error || 'Sign-in is not configured on this server.');

    const host = String(config.clerk_frontend_api || '');
    // Only ever load sign-in code from a Clerk host, whatever the API says.
    if (!/^[a-z0-9-]+\.clerk\.accounts\.dev$/i.test(host) && !/^clerk\.[a-z0-9.-]+$/i.test(host)) {
      throw new Error('Sign-in is not configured correctly on this server.');
    }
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
    const request = {
      ...options,
      headers: { ...(options.headers || {}), Authorization: `Bearer ${session}` },
    };
    const method = (options.method || 'GET').toUpperCase();
    return method === 'GET' ? wakeFetch(apiUrl(input), request) : fetch(apiUrl(input), request);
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

  /* Shared rendering helpers, defined once for every page. Model and user
     text is untrusted, so anything interpolated into HTML goes through
     escapeHtml first. */
  const escapeHtml = (v) => String(v).replace(/[&<>'"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[c]));
  const money = (n) => `₹${Math.round(Number(n) || 0).toLocaleString('en-IN')}`;

  window.Wayfinder = { load, authFetch, requireSession, currentUser, signOut, signedIn, appearance, escapeHtml, money };
})();
