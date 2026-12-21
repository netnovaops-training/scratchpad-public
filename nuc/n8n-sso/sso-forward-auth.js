'use strict';
/**
 * n8n external hook: sign Jason in from the household SSO (2026-11-24).
 *
 * WHY THIS EXISTS. n8n 2.38.6 community edition has no OIDC/SAML (GET /rest/settings
 * reports enterprise.oidc=false: it is a paid licence feature). The NUC Caddy already
 * puts the passkey SSO (forward_auth to auth-nuc) plus admin_only in front of n8n and
 * passes the signed-in address as X-Auth-Email. This hook turns that header into an
 * ordinary n8n session cookie, so there is no second login.
 *
 * TRUST RULES (all must hold, or the request passes through untouched and n8n's own
 * login applies as before):
 *   1. The TCP peer is the NUC Caddy (N8N_SSO_TRUSTED_PROXY, the socket address,
 *      never X-Forwarded-For).
 *   2. The X-N8n-Sso-Key header matches N8N_SSO_PROXY_KEY (constant time). The key is
 *      REQUIRED: with it empty the hook stays disabled (audit 2026-11-24 High #2: every
 *      NUC container leaves as 192.168.1.86, so the peer check alone is not enough).
 *   3. X-Auth-Email is in N8N_SSO_ALLOWED_EMAILS (Jason's two addresses).
 *   4. The request carries n8n's browser-id header (only the editor's own REST calls do),
 *      so the issued cookie is bound to that browser like a normal n8n login.
 *   5. Not a public path (/webhook, /webhook-test, /form, OAuth callback, /healthz).
 *   6. That browser has not signed out of n8n in the last SIGNED_OUT_MS (audit #5): a
 *      POST /rest/logout marks its browser-id, and the hook mints no cookie for it until
 *      the mark expires or n8n restarts; n8n's own login form applies meanwhile.
 * Then it logs in as N8N_SSO_LOGIN_EMAIL (the owner) unless a valid n8n cookie is
 * already present. Caddy strips any client-sent X-Auth-Email at the site level.
 *
 * Uses only n8n's own AuthService.issueCookie, the same call /rest/login makes.
 * Verified against 2.38.6 internals (auth.service.js issueCookie/validateCookieToken,
 * express 5 app.router.stack). An n8n upgrade can move these: on failure the hook logs
 * and n8n falls back to its normal login; it never fails open.
 */
const crypto = require('crypto');

const N8N_DIST = '/usr/local/lib/node_modules/n8n/dist';
// How long an n8n sign-out keeps the hook from signing that browser in again (audit #5).
const SIGNED_OUT_MS = 12 * 60 * 60 * 1000;
const PUBLIC_PREFIXES = ['/webhook', '/form', '/rest/oauth2-credential/callback', '/rest/oauth1-credential/callback', '/healthz', '/metrics'];

function parseList(v) {
  return (v || '').split(',').map((s) => s.trim().toLowerCase()).filter(Boolean);
}

function readCookie(header, name) {
  for (const part of (header || '').split(';')) {
    const i = part.indexOf('=');
    if (i > 0 && part.slice(0, i).trim() === name) return part.slice(i + 1).trim();
  }
  return undefined;
}

function sameKey(a, b) {
  const x = Buffer.from(String(a || ''));
  const y = Buffer.from(String(b || ''));
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

module.exports = {
  n8n: {
    ready: [
      async function (server) {
        const log = (msg) => console.log(`[sso-hook] ${msg}`);
        const trustedProxy = (process.env.N8N_SSO_TRUSTED_PROXY || '').trim();
        const allowed = parseList(process.env.N8N_SSO_ALLOWED_EMAILS);
        const loginEmail = (process.env.N8N_SSO_LOGIN_EMAIL || '').trim().toLowerCase();
        const proxyKey = process.env.N8N_SSO_PROXY_KEY || '';
        if (!trustedProxy || !allowed.length || !loginEmail) {
          log('not configured (N8N_SSO_TRUSTED_PROXY / N8N_SSO_ALLOWED_EMAILS / N8N_SSO_LOGIN_EMAIL); disabled');
          return;
        }
        if (proxyKey.length < 32) {
          // Fail closed (audit 2026-11-24 High #2): without the key any NUC container could sign in.
          log('N8N_SSO_PROXY_KEY empty or shorter than 32 characters; disabled (n8n login applies)');
          return;
        }
        const signedOut = new Map(); // browser-id -> time the sign-out mark ends

        const { Container } = require(require.resolve('@n8n/di', { paths: [N8N_DIST] }));
        const { AuthService } = require(`${N8N_DIST}/auth/auth.service.js`);
        const { AUTH_COOKIE_NAME } = require(`${N8N_DIST}/constants.js`);
        const authService = Container.get(AuthService);
        const users = this.dbCollections.User;

        async function middleware(req, res, next) {
          try {
            const path = (req.path || req.url || '').toLowerCase();
            if (PUBLIC_PREFIXES.some((p) => path.startsWith(p))) return next();
            const email = String(req.headers['x-auth-email'] || '').trim().toLowerCase();
            if (!email) return next();
            const peer = String(req.socket.remoteAddress || '').replace(/^::ffff:/, '');
            if (peer !== trustedProxy) {
              log(`ignored X-Auth-Email from untrusted peer ${peer}`);
              return next();
            }
            if (!sameKey(req.headers['x-n8n-sso-key'], proxyKey)) {
              log('ignored X-Auth-Email: proxy key missing or wrong');
              return next();
            }
            if (!allowed.includes(email)) return next();
            const browserId = req.headers['browser-id'];
            if (typeof browserId !== 'string' || !browserId) return next();
            const now = Date.now();
            if (req.method === 'POST' && path === '/rest/logout') {
              for (const [id, until] of signedOut) if (until <= now) signedOut.delete(id);
              signedOut.set(browserId, now + SIGNED_OUT_MS);
              log('n8n sign-out: no SSO sign-in for this browser for 12 h');
              return next();
            }
            const until = signedOut.get(browserId);
            if (until && until > now) return next();
            if (until) signedOut.delete(browserId);

            const existing = readCookie(req.headers.cookie, AUTH_COOKIE_NAME);
            if (existing) {
              try {
                await authService.validateCookieToken(existing);
                return next();
              } catch {
                /* expired or signed out: issue a fresh one below */
              }
            }
            const user = await users.findOne({ where: { email: loginEmail }, relations: ['role'] });
            if (!user || user.disabled) {
              log('login user not found or disabled');
              return next();
            }
            authService.issueCookie(res, user, false, browserId);
            // Hand the same request to n8n's cookie-parser with the new cookie, so this
            // very call (normally GET /rest/login) already answers as signed in.
            const setCookie = [].concat(res.getHeader('Set-Cookie') || []).find((c) => c.startsWith(`${AUTH_COOKIE_NAME}=`));
            const token = setCookie && setCookie.split(';')[0].slice(AUTH_COOKIE_NAME.length + 1);
            if (token) {
              const others = (req.headers.cookie || '')
                .split(';').map((s) => s.trim()).filter((s) => s && !s.startsWith(`${AUTH_COOKIE_NAME}=`));
              req.headers.cookie = [...others, `${AUTH_COOKIE_NAME}=${token}`].join('; ');
            }
            log(`signed in ${loginEmail} from SSO (${email})`);
            return next();
          } catch (e) {
            log(`error, falling back to normal login: ${e && e.message}`);
            return next();
          }
        }

        // Express 5: run before every route n8n registered (cookie-parser, /rest/*, UI).
        const app = server.app;
        app.use(middleware);
        const stack = app.router.stack;
        stack.unshift(stack.pop());
        log(`enabled: trusted proxy ${trustedProxy}, ${allowed.length} allowed address(es), proxy key required`);
      },
    ],
  },
};
