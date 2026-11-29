import http from 'k6/http';
import { check } from 'k6';

function phase(rate, startTime, preAllocatedVUs, maxVUs) {
  return {
    executor: 'constant-arrival-rate',
    rate,
    timeUnit: '1s',
    duration: '5s',
    startTime,
    preAllocatedVUs,
    maxVUs,
    gracefulStop: '5s',
  };
}

export const options = {
  scenarios: {
    baseline: phase(5, '0s', 5, 10),
    spike: phase(100, '5s', 30, 100),
    recovery: phase(5, '10s', 5, 10),
  },
  thresholds: {
    checks: ['rate==1'],
    http_req_failed: ['rate==0'],
    iterations: ['count>=550', 'count<=553'],
    dropped_iterations: ['count==0'],
    'http_req_duration{scenario:baseline}': ['p(95)<1000'],
    'http_req_duration{scenario:spike}': ['p(95)<1000'],
    'http_req_duration{scenario:recovery}': ['p(95)<1000'],
  },
};

const baseURL = (__ENV.BASE_URL || 'http://host.docker.internal:8080')
  .replace(/\/$/, '');
const userID = Number(__ENV.USER_ID);
const productID = Number(__ENV.PRODUCT_ID);

export function setup() {
  if (!Number.isSafeInteger(userID) || userID <= 0 ||
      !Number.isSafeInteger(productID) || productID <= 0) {
    throw new Error('Valid USER_ID and PRODUCT_ID are required');
  }
}

export default function () {
  const response = http.post(
    `${baseURL}/orders`,
    JSON.stringify({
      user_id: userID,
      product_id: productID,
      quantity: 1,
    }),
    {
      headers: { 'Content-Type': 'application/json' },
      timeout: '5s',
      redirects: 0,
      tags: { name: 'create_order' },
    },
  );

  let order = {};
  try { order = response.json() || {}; } catch (_) {}

  check(response, {
    'HTTP 201': (r) => r.status === 201,
    'valid order ID': () => Number.isSafeInteger(order.ID) && order.ID > 0,
    'correct user': () => order.UserID === userID,
    'correct total': () => order.TotalCents === 1000,
  });
}
