import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    heavy_orders: {
      executor: 'shared-iterations',
      vus: 20,
      iterations: 200,
      maxDuration: '120s',
      gracefulStop: '10s',
    },
  },
  thresholds: {
    checks: ['rate==1'],
    http_req_failed: ['rate==0'],
    http_req_duration: ['p(95)<1000'],
    iterations: ['count==200'],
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

  sleep(0.2);
}
