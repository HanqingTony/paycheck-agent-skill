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
    require("report" not in body)
    verified = datetime.fromisoformat(body["verified_at"])
    require(verified.tzinfo and verified < datetime.fromisoformat(quote["pay_before"]))
    return {
        "receipt_match": True,
        "tier": "basic",
        "amount": body["amount"],
        "currency": "CNY",
        "checked_at": datetime.now(UTC).isoformat(),
    }


if __name__ == "__main__":
    try:
        data = sys.stdin.buffer.read(65537)
        require(len(data) <= 65536)
        print(json.dumps(verify(parse(data))))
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
