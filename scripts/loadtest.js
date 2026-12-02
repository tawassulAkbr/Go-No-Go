import http from 'k6/http';
import { check, sleep } from 'k6';

const baseUrl = (__ENV.BASE_URL || 'http://localhost:8080').replace(/\/$/, '');
const userCount = Number(__ENV.SETUP_USERS || 1);
// Both routes share a 120 requests/minute per-IP limit at the gateway.
// Six VUs sleeping four seconds stay below that cap for each route.
const thinkTimeSeconds = Number(__ENV.THINK_TIME_SECONDS || 4);

export const options = {
  scenarios: {
    gateway_load: {
      executor: 'constant-vus',
      vus: Number(__ENV.VUS || 12),
      duration: __ENV.DURATION || '2m',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.05'],
    http_req_duration: ['p(95)<3000'],
  },
};

export function setup() {
  const tokens = [];
  for (let i = 0; i < userCount; i += 1) {
    const nonce = `${Date.now()}-${i}-${Math.random().toString(16).slice(2)}`;
    const response = http.post(
      `${baseUrl}/api/auth/register`,
      JSON.stringify({
        email: `phase10-load-${nonce}@example.com`,
        password: `P10-${nonce}-A9!`,
        skills: ['research'],
      }),
      { headers: { 'Content-Type': 'application/json' }, tags: { phase: 'setup' } },
    );
    if (!check(response, { 'setup account registered': (r) => r.status >= 200 && r.status < 300 })) {
      throw new Error(`Could not create load-test account (HTTP ${response.status}).`);
    }
    const token = response.json('access_token');
    if (!token) throw new Error('Registration response did not include an access token.');
    tokens.push(token);
  }
  return { tokens };
}

export default function (data) {
  const token = data.tokens[(__VU - 1) % data.tokens.length];
  const params = {
    headers: { Authorization: `Bearer ${token}` },
    tags: { phase: 'gateway' },
  };
  const profile = http.get(`${baseUrl}/api/profile`, params);
  check(profile, { 'profile responds': (r) => r.status === 200 });

  const market = http.get(`${baseUrl}/api/market/search?q=study&limit=3`, params);
  check(market, { 'market responds': (r) => r.status === 200 });
  sleep(thinkTimeSeconds);
}
