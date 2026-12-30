import http from 'k6/http';
import { check } from 'k6';

export const options = {
  vus: 50,
  duration: '30s',
};

const baseUrl = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  const response = http.post(
    `${baseUrl}/api/generate`,
    JSON.stringify({
      prompt: 'k6 load test video generation',
      product_url: 'https://example.com/product',
    }),
    {
      headers: {
        'Content-Type': 'application/json',
        'Idempotency-Key': `k6-${__VU}-${__ITER}`,
        'X-User-ID': 'user-alice',
      },
    },
  );

  check(response, {
    'generate returns 202 or 402': (res) => res.status === 202 || res.status === 402,
  });
}
