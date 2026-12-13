/* Where the Flask API lives.
 *
 * Empty means same origin, which is how local development and the Docker
 * Compose setup serve the frontend and API together. On Cloudflare Pages the
 * frontend is static, so it calls the API on Render directly. A custom API
 * domain keeps this address stable even if the Render service is recreated.
 * If that domain cannot be created, put the service's onrender.com address
 * here instead and redeploy Pages.
 */
window.WAYFINDER_API_BASE = location.hostname === 'planmytrip.dpdns.org' || location.hostname.endsWith('.pages.dev')
  ? 'https://api.planmytrip.dpdns.org'
  : '';
