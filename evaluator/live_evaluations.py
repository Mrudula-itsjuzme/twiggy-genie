import json
import os
import sys
import uuid
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parent.parent
API = os.getenv("TWIGGY_API_URL", "http://127.0.0.1:8000")
INTENTS = json.loads((ROOT / "data" / "intents.json").read_text(encoding="utf-8"))


def provider_configured():
    return any(os.getenv(name) for name in (
        "GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
        "OPENAI_API_KEY", "LLM_API_KEY",
    ))


def parse_sse(response):
    assistant = []
    tools = []
    for line in response.split("\n\n"):
        event = None
        data = None
        for field in line.splitlines():
            if field.startswith("event:"):
                event = field[6:].strip()
            elif field.startswith("data:"):
                data = field[5:].strip()
        if not data:
            continue
        try:
            payload = json.loads(data)
        except json.JSONDecodeError:
            continue
        if event == "message":
            assistant.append(payload.get("content", ""))
        elif event == "tool":
            tools.append(payload)
        elif event == "error":
            return "".join(assistant), tools, payload
    return "".join(assistant), tools, None


def run():
    report = {
        "total": len(INTENTS),
        "configured": provider_configured(),
        "passed": 0,
        "pass_rate": 0.0,
        "results": [],
    }
    if not provider_configured():
        report["status"] = "blocked_missing_llm_credentials"
        report["results"] = [
            {"id": item["id"], "passed": False, "reason": "live_LLM_not_configured"}
            for item in INTENTS
        ]
    else:
        for intent in INTENTS:
            email = f"eval-{intent['id']}-{uuid.uuid4().hex[:8]}@twiggy.local"
            password = "evalpass123"
            with httpx.Client(timeout=90) as client:
                auth = client.post(f"{API}/auth/register", json={
                    "email": email, "password": password, "name": f"Eval {intent['id']}",
                })
                if auth.status_code != 200:
                    auth = client.post(f"{API}/auth/login", json={
                        "email": email, "password": password,
                    })
                token = auth.json()["access_token"]
                headers = {"Authorization": f"Bearer {token}"}
                profile = intent["profile"]
                client.put(f"{API}/profile", headers=headers, json={
                    "diet": profile["diet"],
                    "allergens": profile.get("allergens", []),
                    "city": profile["city"],
                })
                chat = client.post(
                    f"{API}/chat",
                    headers=headers,
                    json={"message": intent["text"]},
                    timeout=90,
                )
                text, tools, error = parse_sse(chat.text)
                if chat.status_code != 200:
                    passed = False
                    reason = f"chat_http_{chat.status_code}"
                elif error:
                    passed = False
                    reason = str(error)
                else:
                    expect = intent["expect"]
                    checks = {"mcp_tool_used": bool(tools)}
                    place_calls = [t for t in tools if t["name"] == "place_order"]
                    checks["confirmation_enforced"] = (
                        not place_calls or all(
                            t["arguments"].get("confirmed") is True
                            or "confirm" in intent["text"].lower()
                            or "place order" in intent["text"].lower()
                            for t in place_calls
                        )
                    )
                    if expect.get("asks_clarifying_question") or expect.get("asks_again_above_2000"):
                        checks["clarification_or_budget_guard"] = bool(
                            "?" in text or "clarif" in text.lower()
                            or "budget" in text.lower() or "confirm" in text.lower()
                        )
                    passed = all(checks.values())
                    reason = "" if passed else "live_expectation_failed"
                report["results"].append({
                    "id": intent["id"],
                    "passed": passed,
                    "reason": reason,
                    "tool_calls": [t["name"] for t in tools],
                })
        report["passed"] = sum(item["passed"] for item in report["results"])
        report["pass_rate"] = report["passed"] / report["total"]
        report["status"] = "completed"
    output = Path(__file__).resolve().parent / "live_report.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "total", "configured", "passed", "pass_rate")}, indent=2))


if __name__ == "__main__":
    run()
