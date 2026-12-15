import json
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread

from app import HealthHandler


class HealthServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), HealthHandler)
        cls.addClassCleanup(server.server_close)
        cls.port = server.server_port
        server_thread = Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        cls.addClassCleanup(server_thread.join)
        cls.addClassCleanup(server.shutdown)

    def get(self, path):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=3)
        self.addCleanup(connection.close)
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, json.loads(response.read())

    def test_health_returns_ok(self):
        status, body = self.get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ok"})

    def test_unknown_path_returns_not_found(self):
        status, body = self.get("/unknown")
        self.assertEqual(status, 404)
        self.assertEqual(body, {"error": "not found"})
