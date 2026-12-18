"""Read the fixed public PayCheck status endpoint once. Python 3.11+."""

import http.client
import json
import sys
from contextlib import closing

HOST = "paycheck.zweblab.top"
PATH = "/v1/status"


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def available():
    with closing(http.client.HTTPSConnection(HOST, timeout=8)) as conn:
        conn.request("GET", PATH, headers={"Accept": "application/json"})
        response = conn.getresponse()
        if (
            response.status != 200
            or response.headers.get_content_type() != "application/json"
        ):
            return False
        raw = response.read(8193)
        if len(raw) > 8192:
            return False
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    basic = data["plans"]["basic"]
    return (
        data["currency"] == "CNY"
        and data["renewal"] is False
        and isinstance(data["methods"], list)
        and "POST" in data["methods"]
        and basic["enabled"] is True
        and basic["includes_report"] is True
        and basic["amount"] == "0.20"
        and basic["service"] == "PayCheck 单次付款链路验证"
    )


def main():
    try:
        ready = available()
    except (
        OSError,
        http.client.HTTPException,
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
    ):
        ready = False
    if not ready:
        print('{"available": false, "action": "stop"}')
        return 2
    print(
        '{"available": true, "tier": "basic", "currency": "CNY", "amount": "0.20", "renewal": false, "includes_report": true}'
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
