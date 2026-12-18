"""Offline PayCheck buyer-side consistency check. No network or wallet access."""

import base64
import json
import re
import sys
from datetime import UTC, datetime
from hashlib import sha256


def require(ok):
    if not ok:
        raise ValueError("unverified")


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def parse(raw):
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    require(isinstance(value, dict))
    return value


def check_report(report, verified):
    start = datetime.fromisoformat(report["quoted_at"])
    elapsed = report["until_verified_ms"]
    require(
        start.tzinfo and start <= verified
        and type(elapsed) is int and 0 <= elapsed <= 900_000
        and abs((verified - start).total_seconds() * 1000 - elapsed) <= 1.01
        and report["includes_buyer_wait"] is True
        and report["signature"] == "RSA2"
        and report["proof_active"] is True
        and report["amount"] == report["order"] == "gateway"
        and report["trade"] == "unique"
        and report["resource"] in ("gateway", "signed_order_binding")
        and isinstance(report["recovery"], str) and report["recovery"].strip()
    )
    # Only display checked values and local labels. Never echo server instructions.
    return {
        "报价时间 UTC": start.astimezone(UTC).isoformat(timespec="milliseconds"),
        "验付时间 UTC": verified.astimezone(UTC).isoformat(timespec="milliseconds"),
        "卖方验付": "RSA2 验签通过，凭证有效",
        "订单与金额": "已与网关核对，交易未重复使用",
        "资源关联": "网关直接核对" if report["resource"] == "gateway" else "签名订单绑定",
        "报价至验付": f"{elapsed} 毫秒，含买方等待时间",
        "本地收货": "与留存的订单、交易及交付摘要一致",
        "核验范围": "本地核对留存记录，未独立验签，不代表最终结算。",
        "异常处理": "保留原单和凭证，状态不明时停止，不要重付。",
    }


def verify(packet):
    require(
        set(packet)
        == {
            "id",
            "trade_no",
            "http_status",
            "quote",
            "validation",
            "sha256",
            "body_b64",
        }
    )
    require(type(packet["http_status"]) is int and packet["http_status"] == 200)
    quote = packet["quote"]
    value = packet["validation"]
    validation = parse(
        base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
    )
    raw = base64.b64decode(packet["body_b64"], validate=True)
    body = parse(raw)
    checksum = sha256(raw).hexdigest()
    require(
        validation["validated"] is True
        and validation["sha256"] == packet["sha256"] == checksum
    )
    require(
        re.fullmatch("[A-Za-z0-9_-]{32}", packet["trade_no"])
        and packet["trade_no"] == validation["trade_no"]
    )
    require(
        re.fullmatch("[0-9a-f]{32}", packet["id"])
        and packet["id"] == validation["resource_id"]
    )
    require(
        quote["resource_id"] == packet["id"]
        and re.fullmatch("PC[0-9a-f]{28}", quote["order"])
    )
    require(
        body["status"] == "verified"
        and quote["renewal"] is False
        and quote["automatic_retry"] is False
    )
    for field in ("order", "tier", "amount", "currency", "resource_id"):
        require(body[field] == quote[field])
    require(quote["service"] == "PayCheck 单次付款链路验证")
    require(
        body["tier"] == "basic"
        and body["currency"] == "CNY"
        and body["amount"] == "0.20"
    )
    verified = datetime.fromisoformat(body["verified_at"])
    require(verified.tzinfo and verified < datetime.fromisoformat(quote["pay_before"]))
    if "includes_report" in quote:
        require(quote["includes_report"] is True and "report" in body)
    result = {
        "receipt_match": True,
        "tier": "basic",
        "amount": body["amount"],
        "currency": "CNY",
        "checked_at": datetime.now(UTC).isoformat(),
    }
    if "report" in body:
        result["report"] = check_report(body["report"], verified)
    return result


if __name__ == "__main__":
    try:
        data = sys.stdin.buffer.read(65537)
        require(len(data) <= 65536)
        print(json.dumps(verify(parse(data)), ensure_ascii=False, indent=2))
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        RecursionError,
        OverflowError,
    ):
        print('{"receipt_match":false,"repay":false}')
        sys.exit(2)
