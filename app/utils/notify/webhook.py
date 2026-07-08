import requests

from app.schema import VideoNotify, SubscribeNotify, CookieNotify
from app.utils.logger import logger
from app.utils.notify.base import Base


class Webhook(Base):

    def send_video(self, video: VideoNotify):
        self.send('video', video.model_dump())

    def send_subscribe(self, subscribe: SubscribeNotify):
        logger.info(f"Webhook 暂不支持发送订阅通知 (subscribe.num={subscribe.num})")
        pass

    def send_cookie(self, cookie: CookieNotify):
        self.send('cookie', cookie.model_dump())

    def send(self, event: str, payload: dict):
        requests.post(self.setting.webhook_url, json={
            'event': event,
            'payload': payload
        }, timeout=10)
