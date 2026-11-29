import createOrder, { setup as setupOrder } from './spike.js';

export function setup() {
  return setupOrder();
}

function minute(startTime) {
  return {
    executor: 'constant-arrival-rate',
    rate: 25,
    timeUnit: '1s',
    duration: '60s',
    startTime,
    preAllocatedVUs: 30,
    maxVUs: 60,
    gracefulStop: '10s',
  };
}

export const options = {
  scenarios: {
    minute_1: minute('0s'),
    minute_2: minute('60s'),
  },
  thresholds: {
    checks: ['rate==1'],
    http_req_failed: ['rate==0'],
    dropped_iterations: ['count==0'],
    iterations: ['count>=3000', 'count<=3002'],
    'http_req_duration{scenario:minute_1}': ['p(95)<1000'],
    'http_req_duration{scenario:minute_2}': ['p(95)<1000'],
  },
};

export default createOrder;
