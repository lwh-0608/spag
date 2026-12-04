"""飞书图片上传。

群机器人 webhook 发图必须带 image_key，而 image_key 只能通过
应用凭证上传图片换取。所以需要一组自建应用的 app_id / app_secret。

在飞书开放平台 → 开发者后台 → 创建企业自建应用 → 凭证与基础信息 里拿。
权限只需要 im:message（发消息）和 im:resource（上传图片）。

免费图床已经全军覆没（0x0.st 被 AI 滥用封了、catbox 要 UA、tmpfiles 报错），
这是目前唯一稳的路。
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

OPEN = "https://open.feishu.cn/open-apis"


class FeishuApp:
    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self._token = ""
        self._exp = 0.0

    async def token(self) -> str:
        if self._token and time.time() < self._exp - 120:
            return self._token
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"{OPEN}/auth/v3/tenant_access_token/internal",
                             json={"app_id": self.app_id, "app_secret": self.app_secret})
            j = r.json()
        if j.get("code") != 0:
            raise RuntimeError(f"取 token 失败 {j}")
        self._token = j["tenant_access_token"]
        self._exp = time.time() + int(j.get("expire", 7200))
        return self._token

    async def upload_image(self, path: str | Path) -> str:
        """上传图片换 image_key。"""
        p = Path(path)
        t = await self.token()
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.post(
                f"{OPEN}/im/v1/images",
                headers={"Authorization": f"Bearer {t}"},
                data={"image_type": "message"},
                files={"image": (p.name, p.read_bytes(), "image/png")},
            )
            j = r.json()
        if j.get("code") != 0:
            raise RuntimeError(f"上传图片失败 {j}")
        return j["data"]["image_key"]

    async def send_image(self, chat_id: str, image_key: str,
                         thread_root: str = "") -> bool:
        """发图片。thread_root 非空时回进那个话题线程，不刷主群。

        2026-12-04 实测：`receive_id_type=thread_id` 被服务端拒（400 field validation），
        能用的只有「回复根消息 + reply_in_thread=true」这一条路。
        """
        t = await self.token()
        content = f'{{"image_key":"{image_key}"}}'
        async with httpx.AsyncClient(timeout=20) as c:
            if thread_root:
                r = await c.post(
                    f"{OPEN}/im/v1/messages/{thread_root}/reply",
                    headers={"Authorization": f"Bearer {t}"},
                    json={"msg_type": "image", "reply_in_thread": True,
                          "content": content},
                )
            else:
                r = await c.post(
                    f"{OPEN}/im/v1/messages",
                    params={"receive_id_type": "chat_id"},
                    headers={"Authorization": f"Bearer {t}"},
                    json={"receive_id": chat_id, "msg_type": "image",
                          "content": content},
                )
            j = r.json()
        if j.get("code") != 0:
            print(f"[feishu] 发图失败 code={j.get('code')} msg={j.get('msg')}")
        return j.get("code") == 0

    async def upload_and_send(self, chat_id: str, path: str | Path,
                              thread_root: str = "") -> bool:
        try:
            key = await self.upload_image(path)
            return await self.send_image(chat_id, key, thread_root)
        except Exception as e:
            print(f"[feishu] 发图失败 {e!r}")
            return False

    async def reply_text(self, thread_root: str, text: str) -> bool:
        """回一条文字到话题线程。"""
        if not (thread_root and text):
            return False
        t = await self.token()
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(
                f"{OPEN}/im/v1/messages/{thread_root}/reply",
                headers={"Authorization": f"Bearer {t}"},
                json={"msg_type": "text", "reply_in_thread": True,
                      "content": json.dumps({"text": text}, ensure_ascii=False)},
            )
            j = r.json()
        if j.get("code") != 0:
            print(f"[feishu] 线程回文失败 code={j.get('code')} msg={j.get('msg')}")
        return j.get("code") == 0
