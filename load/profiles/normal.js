import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    normal: {
      executor: 'constant-vus',
      vus: 5,
      duration: '30s',
      gracefulStop: '10s',
    },
  },
  thresholds: {
    checks: ['rate>=0.99'],
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
  },
};

const baseURL = (__ENV.BASE_URL || 'http://host.docker.internal:8080')
  .replace(/\/$/, '');

export default function () {
  const response = http.get(`${baseURL}/health`, {
    timeout: '5s',
    redirects: 0,
    tags: { name: 'gateway_health' },
  });

  check(response, {
    'Gateway health returns HTTP 200': (r) => r.status === 200,
  });

  sleep(1);
}
