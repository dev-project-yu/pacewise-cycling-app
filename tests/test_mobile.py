"""Mobile network changes must not affect same-origin Web or the stored records."""
import unittest
from fastapi.testclient import TestClient
from app.main import app


class MobileNetworkTests(unittest.TestCase):
    def test_capacitor_json_preflight(self):
        with TestClient(app) as client:
            response = client.options('/api/workouts', headers={
                'Origin': 'https://localhost',
                'Access-Control-Request-Method': 'POST',
                'Access-Control-Request-Headers': 'content-type',
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['access-control-allow-origin'], 'https://localhost')

    def test_unrelated_origin_is_not_allowed(self):
        with TestClient(app) as client:
            response = client.get('/api/health', headers={'Origin': 'https://unrelated.example'})
            self.assertEqual(response.json(), {'status': 'ok','sport':'cycling'})
            self.assertNotIn('access-control-allow-origin', response.headers)

    def test_web_and_mobile_health(self):
        with TestClient(app) as client:
            for origin in (None, 'https://localhost', 'http://localhost'):
                response = client.get('/api/health', headers={'Origin': origin} if origin else {})
                self.assertEqual(response.status_code, 200)
                if origin:
                    self.assertEqual(response.headers['access-control-allow-origin'], origin)
