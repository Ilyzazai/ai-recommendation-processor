import json
from datetime import datetime, timezone
from pathlib import Path

# Import mock AI function from ai_client.py
# Later, this same function can be changed to real OpenAI or Azure OpenAI.
from ai_client import generate_ai_recommendation


# =========================
# File paths
# =========================

# Input JSON from analyzer
INPUT_FILE = Path("data/analyzer-output.json")

# Final output JSON for dashboard
OUTPUT_FILE = Path("output/ai_recommendations.json")


# =========================
# Helper functions
# =========================

def get_items(input_data: dict) -> list:
    """
    Gets the resource/finding list from analyzer output.

    Your current analyzer file uses:
    {
      "summary": {...},
      "findings": [...]
    }

    Some versions may use:
    {
      "summary": {...},
      "resources": [...]
    }

    This function supports both.
    """
    if isinstance(input_data.get("findings"), list):
        return input_data.get("findings")

    if isinstance(input_data.get("resources"), list):
        return input_data.get("resources")

    return []


def get_resource_name(item: dict) -> str:
    """
    Gets resource name from analyzer item.
    """
    return item.get("resourceName") or item.get("name") or "Unknown resource"


def get_resource_type(item: dict) -> str:
    """
    Gets Azure resource type.
    """
    return item.get("resourceType") or item.get("type") or "Unknown resource type"


def get_region(item: dict) -> str | None:
    """
    Gets Azure region/location.
    """
    return (
        item.get("location")
        or item.get("region")
        or item.get("metadata", {}).get("currentRegion")
    )


def get_cost(item: dict) -> dict:
    """
    Gets cost object from analyzer item.

    Expected example:
    "cost": {
      "amount": 1.9448,
      "currency": "CAD",
      "window_days": 30
    }
    """
    cost = item.get("cost")

    if isinstance(cost, dict):
        return {
            "amount": cost.get("amount") or 0,
            "currency": cost.get("currency") or "CAD",
            "window_days": cost.get("window_days")
        }

    return {
        "amount": 0,
        "currency": "CAD",
        "window_days": None
    }


def get_nested_recommendations(item: dict) -> list:
    """
    Gets analyzer recommendations inside one resource.

    Your current analyzer structure has:
    "recommendations": [
      {
        "issue": "...",
        "severity": "...",
        "recommendation": "...",
        "estimatedSavings": ...
      }
    ]
    """
    recommendations = item.get("recommendations")

    if isinstance(recommendations, list):
        return recommendations

    # Fallback for old analyzer format where issue is directly on the item
    if item.get("issue"):
        return [
            {
                "issue": item.get("issue"),
                "severity": item.get("severity"),
                "recommendation": item.get("recommendation"),
                "estimatedSavings": item.get("estimatedSavings") or 0,
                "category": item.get("category"),
                "metadata": item.get("metadata")
            }
        ]

    return []


def calculate_item_savings(recommendations: list) -> float:
    """
    Adds all estimated savings for one resource.
    """
    total = 0

    for rec in recommendations:
        total += rec.get("estimatedSavings") or 0

    return round(total, 4)


def count_by_priority(final_recommendations: list, priority: str) -> int:
    """
    Counts recommendations by priority.
    """
    return sum(
        1 for rec in final_recommendations
        if rec.get("priority") == priority
    )


def build_final_recommendation(item: dict, index: int) -> dict:
    """
    Builds one final dashboard-ready recommendation object.

    This function:
    1. Takes one resource from analyzer-output.json.
    2. Calls mock AI from ai_client.py.
    3. Combines original analyzer evidence + AI-style recommendation.
    """
    resource_name = get_resource_name(item)
    resource_type = get_resource_type(item)
    cost = get_cost(item)
    analyzer_recommendations = get_nested_recommendations(item)
    estimated_savings = calculate_item_savings(analyzer_recommendations)

    # This calls MOCK AI now.
    # It returns priority, riskLevel, aiRecommendation, businessReason, actionPlan, etc.
    ai_result = generate_ai_recommendation(item)

    return {
        # Unique recommendation ID for dashboard
        "recommendationId": f"R-{index:03}",

        # Resource identity
        "resourceId": item.get("resourceId"),
        "resourceName": resource_name,
        "resourceType": resource_type,
        "resourceGroup": item.get("resourceGroup"),
        "region": get_region(item),
        "sku": item.get("sku"),

        # Cost information
        "currentCost": cost.get("amount"),
        "currency": cost.get("currency"),
        "costWindowDays": cost.get("window_days"),
        "estimatedSavings": estimated_savings,

        # Original analyzer details
        "analyzerRecommendations": analyzer_recommendations,

        # Evidence from analyzer
        "evidence": {
            "metrics": item.get("metrics"),
            "flags": item.get("flags"),
            "tags": item.get("tags"),
            "powerState": item.get("powerState")
        },

        # Mock AI output
        "priority": ai_result.get("priority"),
        "riskLevel": ai_result.get("riskLevel"),
        "aiRecommendation": ai_result.get("aiRecommendation"),
        "businessReason": ai_result.get("businessReason"),
        "actionPlan": ai_result.get("actionPlan"),
        "dashboardStatus": ai_result.get("dashboardStatus"),
        "aiMode": ai_result.get("aiMode", "mock")
    }


def main():
    """
    Main processor workflow.

    Steps:
    1. Read analyzer JSON from data/analyzer-output.json.
    2. Process each resource/finding.
    3. Generate mock AI recommendation for each resource.
    4. Save final dashboard JSON to output/ai_recommendations.json.
    """

    # Read analyzer JSON
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        input_data = json.load(file)

    # Get resource/finding list
    items = get_items(input_data)

    # Build final recommendations
    final_recommendations = []

    for index, item in enumerate(items, start=1):
        final_recommendation = build_final_recommendation(item, index)
        final_recommendations.append(final_recommendation)

    # Summary calculations
    total_current_cost = round(
        sum(rec.get("currentCost") or 0 for rec in final_recommendations),
        4
    )

    total_estimated_savings = round(
        sum(rec.get("estimatedSavings") or 0 for rec in final_recommendations),
        4
    )

    # Final output JSON structure for dashboard
    output = {
        "reportInfo": {
            "title": "AI-Powered Cloud Cost and Resource Optimization Report",
            "cloudProvider": "Azure",
            "currency": "CAD",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "generatedBy": "AI Recommendation Processor",
            "aiMode": "mock"
        },
        "summary": {
            "resourcesAnalyzed": input_data.get("summary", {}).get("resourcesAnalyzed")
                or input_data.get("summary", {}).get("resource_count")
                or len(items),
            "resourcesWithRecommendations": len(final_recommendations),
            "totalCurrentCost": total_current_cost,
            "totalEstimatedSavings": total_estimated_savings,
            "highPriorityCount": count_by_priority(final_recommendations, "High"),
            "mediumPriorityCount": count_by_priority(final_recommendations, "Medium"),
            "lowPriorityCount": count_by_priority(final_recommendations, "Low")
        },
        "recommendations": final_recommendations
    }

    # Create output folder if it does not exist
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Save final JSON
    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(output, file, indent=2)

    print(f"Done. Final recommendation output saved to {OUTPUT_FILE}")
    print(f"Resources processed: {len(final_recommendations)}")
    print(f"Total estimated savings: {total_estimated_savings} CAD")
    print("AI mode: mock")


if __name__ == "__main__":
    main()
