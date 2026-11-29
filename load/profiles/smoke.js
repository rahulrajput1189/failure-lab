import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    smoke: {
      executor: 'shared-iterations',
      vus: 1,
      iterations: 5,
      maxDuration: '30s',
    },
  },
  thresholds: {
    checks: ['rate==1'],
    http_req_failed: ['rate==0'],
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
