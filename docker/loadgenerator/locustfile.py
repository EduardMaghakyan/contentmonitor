from locust import between, task
from locust.contrib.fasthttp import FastHttpUser


class ContentModeratorUser(FastHttpUser):
    wait_time = between(1, 5)

    @task(3)
    def analyze_safe(self):
        self.client.post(
            "/api/v1/analyze",
            json={"video_url": "https://example.com/safe-video.mp4"},
        )

    @task(1)
    def analyze_risky(self):
        self.client.post(
            "/api/v1/analyze",
            json={"video_url": "https://example.com/risky-video.mp4"},
        )

    @task(1)
    def health(self):
        self.client.get("/health")
