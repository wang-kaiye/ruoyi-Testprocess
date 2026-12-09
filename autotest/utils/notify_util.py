"""失败通知：把测试结果推送到钉钉 / 企业微信机器人。

CI 里配置环境变量即可启用：
- DINGTALK_WEBHOOK   钉钉机器人 webhook
- DINGTALK_SECRET    钉钉加签密钥（可选）
- WECOM_WEBHOOK      企业微信机器人 webhook
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
import urllib.parse

import requests

from utils.logger_util import logger


def _sign_dingtalk(webhook: str, secret: str) -> str:
    timestamp = str(round(time.time() * 1000))
    string_to_sign = f"{timestamp}\n{secret}"
    hmac_code = hmac.new(secret.encode(), string_to_sign.encode(), digestmod=hashlib.sha256).digest()
    sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
    return f"{webhook}&timestamp={timestamp}&sign={sign}"


def send_dingtalk(text: str) -> bool:
    webhook = os.getenv("DINGTALK_WEBHOOK")
    if not webhook:
        return False
    secret = os.getenv("DINGTALK_SECRET")
    url = _sign_dingtalk(webhook, secret) if secret else webhook
    payload = {"msgtype": "markdown", "markdown": {"title": "若依接口自动化测试结果", "text": text}}
    try:
        resp = requests.post(url, json=payload, timeout=5)
        logger.info(f"钉钉通知已发送: {resp.status_code} {resp.text[:100]}")
        return resp.status_code == 200
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"钉钉通知发送失败: {exc}")
        return False


def send_wecom(text: str) -> bool:
    webhook = os.getenv("WECOM_WEBHOOK")
    if not webhook:
        return False
    try:
        resp = requests.post(webhook, json={"msgtype": "markdown", "markdown": {"content": text}}, timeout=5)
        logger.info(f"企业微信通知已发送: {resp.status_code}")
        return resp.status_code == 200
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"企业微信通知发送失败: {exc}")
        return False


def notify(summary: dict[str, str]) -> None:
    """发送统一格式的通知，任一渠道配置了就会发送。"""
    text = (
        f"### 若依接口自动化测试结果\n"
        f"- 结果：**{summary.get('result')}**\n"
        f"- 用例：{summary.get('passed')} 通过 / {summary.get('failed')} 失败 / {summary.get('skipped')} 跳过\n"
        f"- 耗时：{summary.get('duration')}\n"
        f"- 环境：{summary.get('env')}\n"
        f"- 报告：{summary.get('report_url', '见 CI 产物')}\n"
    )
    send_dingtalk(text)
    send_wecom(text)
