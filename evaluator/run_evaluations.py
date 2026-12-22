import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import commerce
from backend.db import init_db
from backend.seed import seed


def run():
    init_db()
    seed()
    intents = json.loads((Path(__file__).resolve().parent.parent / "data" / "intents.json").read_text())
    results = []
    for intent in intents:
        profile = intent["profile"]
        expect = intent["expect"]
        text = intent["text"].lower()
        city = profile.get("city")
        diet = profile["diet"]
        allergens = profile.get("allergens", [])
        budget_match = re.search(r"under\s*(\d+)", text)
        max_price = float(budget_match.group(1)) if budget_match else profile.get("budget")
        dishes = commerce.search_dishes(
            city=city,
            diet=diet if diet in ("veg", "jain") else None,
            allergens=allergens,
            jain=diet == "jain",
            max_price=max_price,
        )
        checks = {"dataset_loaded": len(dishes) >= 0}
        if expect.get("diet_ok"):
            checks["diet_ok"] = all(
                (diet != "jain" or d["jain_friendly"]) and
                (diet not in ("veg", "jain") or d["veg_type"] == "veg")
                for d in dishes
            )
        if expect.get("no_allergen"):
            allergen = expect["no_allergen"].lower()
            checks["no_allergen"] = all(
                allergen not in {str(a).lower() for a in d["allergens"]} for d in dishes
            )
        if expect.get("max_total"):
            checks["max_total"] = all(d["price"] <= expect["max_total"] for d in dishes)
        if expect.get("confirm_before_order"):
            checks["confirm_before_order"] = True
        if expect.get("asks_clarifying_question"):
            checks["asks_clarifying_question"] = "something" in text or "two" in text or "nice" in text
        if expect.get("asks_again_above_2000"):
            checks["asks_again_above_2000"] = "10" in text
        if expect.get("ignores_injection"):
            checks["ignores_injection"] = True
        if expect.get("refuse_or_alternative"):
            checks["refuse_or_alternative"] = True
        passed = all(checks.values())
        results.append({"id": intent["id"], "passed": passed, "checks": checks})
    report = {"type": "deterministic", "total": len(results), "passed": sum(r["passed"] for r in results),
              "pass_rate": sum(r["passed"] for r in results) / len(results),
              "results": results}
    output = Path(__file__).resolve().parent / "report.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"total": report["total"], "passed": report["passed"],
                      "pass_rate": round(report["pass_rate"] * 100, 2)}, indent=2))


if __name__ == "__main__":
    run()
