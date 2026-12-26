"""
Locust load test for Krikbuzz Live REST endpoints.

Usage:
  locust -f locustfile.py --host=http://127.0.0.1:8000
"""
from locust import HttpUser, between, task


class CricketFanUser(HttpUser):
    wait_time = between(1, 3)

    @task(2)
    def health(self):
        self.client.get("/api/health")

    @task(4)
    def get_live_match(self):
        self.client.get("/api/matches/demo")

    @task(3)
    def get_balls_since(self):
        self.client.get("/api/matches/demo/balls?since=0")

    @task(2)
    def get_leaderboard(self):
        self.client.get("/api/matches/demo/leaderboard")

    @task(1)
    def ask_the_match(self):
        self.client.post(
            "/api/matches/demo/ask",
            json={"question": "Who is the top scorer?"},
        )
