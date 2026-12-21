import os, tempfile, unittest
from fastapi.testclient import TestClient
import server


class API(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        server.DB = self.tmp.name + "/test.db"
        server.ADMIN = "test"
        self.c = TestClient(server.app)
        self.h = {"Authorization": "Bearer test"}

    def tearDown(self):
        self.tmp.cleanup()

    def create(self):
        return self.c.post(
            "/api/demo", headers=self.h, json={"reason": "CUSTOMER_NOT_REACHABLE"}
        ).json()["s"]["id"]

    def test_auth(self):
        self.assertEqual(self.c.get("/api/list").status_code, 401)

    def test_persist(self):
        i = self.create()
        self.assertEqual(server.load(i)[0]["id"], i)
        self.assertEqual(len(self.c.get("/api/list", headers=self.h).json()), 1)

    def test_stop(self):
        i = self.create()
        self.c.post("/api/chat/" + i, headers=self.h, json={"text": "STOP"})
        self.assertEqual(server.load(i)[0]["status"], "opt_out")
        self.assertEqual(
            self.c.post(
                "/api/chat/" + i, headers=self.h, json={"text": "hello"}
            ).json()["messages"],
            [],
        )

    def test_invalid(self):
        self.assertEqual(
            self.c.post(
                "/api/chat/" + self.create(), headers=self.h, json={"text": ""}
            ).status_code,
            422,
        )

    def test_takeover(self):
        i = self.create()
        self.assertEqual(
            self.c.post(
                "/api/takeover/" + i, headers=self.h, json={"text": "Hello"}
            ).status_code,
            200,
        )
        self.assertEqual(server.load(i)[0]["status"], "human")

    def test_reminder(self):
        i = self.create()
        s, m = server.load(i)
        s["last_customer"] = 0
        server.save(s, m)
        server.tick()
        self.assertTrue(server.load(i)[0]["reminded"])
        server.tick()
        self.assertEqual(server.load(i)[0]["status"], "human")

    def test_eval_disabled(self):
        self.assertEqual(
            self.c.post("/api/eval/conversations", json={}).status_code, 404
        )


if __name__ == "__main__":
    unittest.main()
