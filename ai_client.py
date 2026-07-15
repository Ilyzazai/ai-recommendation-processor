import json
import os
from openai import OpenAI


def clean_json_text(text: str) -> str:
    text = text.strip()
    if text.startswith("```json"):
        text = text.replace("```json", "", 1).strip()
    if text.startswith("```"):
        text = text.replace("```", "", 1).strip()
    if text.endswith("```"):
        text = text[:-3].strip()
    return text


def generate_ai_recommendations_batch(items: list[dict]) -> list[dict]:
    """
    REAL Azure OpenAI batch call.

    Sends all resources to Azure AI in one request.
    Returns one AI recommendation per resource.
    """

    base_url = os.getenv("OPENAI_BASE_URL")
    api_key = os.getenv("OPENAI_API_KEY")
    deployment_name = os.getenv("AZURE_OPENAI_DEPLOYMENT")

    if not base_url:
        raise RuntimeError("Missing OPENAI_BASE_URL environment variable.")
    if not api_key:
        raise RuntimeError("Missing OPENAI_API_KEY environment variable.")
    if not deployment_name:
        raise RuntimeError("Missing AZURE_OPENAI_DEPLOYMENT environment variable.")

    client = OpenAI(api_key=api_key, base_url=base_url)

    compact_items = []

    for index, item in enumerate(items, start=1):
        cost = item.get("cost") or {}
        recommendations = item.get("recommendations") or []

        compact_items.append({
            "recommendationId": f"R-{index:03}",
            "resourceName": item.get("resourceName") or item.get("name"),
            "resourceType": item.get("resourceType") or item.get("type"),
            "resourceGroup": item.get("resourceGroup"),
            "region": item.get("location") or item.get("region"),
            "sku": item.get("sku"),
            "currentCost": cost.get("amount") if isinstance(cost, dict) else 0,
            "currency": cost.get("currency") if isinstance(cost, dict) else "CAD",
            "metrics": item.get("metrics"),
            "flags": item.get("flags"),
            "analyzerRecommendations": recommendations
        })

    system_prompt = """
You are an Azure cloud cost optimization assistant.

You will receive a list of Azure resources with analyzer findings.
Create one dashboard-ready AI recommendation for each resource.

Rules:
- Use only the provided JSON.
- Do not invent resource names, cost, savings, metrics, SKU, or region.
- Return valid JSON only.
- Do not include markdown.
- Keep recommendations concise and useful for a dashboard.
- Return the same number of recommendations as input resources.
- Match each output using the same recommendationId.

Return exactly this JSON structure:
{
  "recommendations": [
    {
      "recommendationId": "R-001",
      "priority": "High | Medium | Low",
      "riskLevel": "High | Medium | Low",
      "aiRecommendation": "string",
      "businessReason": "string",
      "actionPlan": ["step 1", "step 2", "step 3"],
      "dashboardStatus": "Recommended",
      "aiMode": "azure-openai"
    }
  ]
}
"""

    user_prompt = {
        "instruction": "Generate Azure OpenAI cost optimization recommendations for all resources.",
        "resources": compact_items
    }

    response = client.chat.completions.create(
        model=deployment_name,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_prompt, indent=2)}
        ],
        response_format={"type": "json_object"}
    )

    ai_text = response.choices[0].message.content
    data = json.loads(clean_json_text(ai_text))

    ai_recommendations = data.get("recommendations", [])

    by_id = {
        rec.get("recommendationId"): rec
        for rec in ai_recommendations
    }

    final = []

    for index, item in enumerate(items, start=1):
        rec_id = f"R-{index:03}"
        rec = by_id.get(rec_id)

        if not rec:
            rec = {
                "recommendationId": rec_id,
                "priority": "Medium",
                "riskLevel": "Medium",
                "aiRecommendation": "Review this resource based on analyzer findings and apply optimization after validation.",
                "businessReason": "This resource has analyzer findings that may affect cost, governance, or resource efficiency.",
                "actionPlan": [
                    "Review analyzer findings for this resource.",
                    "Validate the recommendation with the resource owner.",
                    "Apply the optimization only after confirming it is safe."
                ],
                "dashboardStatus": "Recommended",
                "aiMode": "azure-openai"
            }

        rec["dashboardStatus"] = "Recommended"
        rec["aiMode"] = "azure-openai"
        final.append(rec)

    return final


def generate_ai_recommendation(item: dict) -> dict:
    """
    Compatibility function for single resource.
    """
    return generate_ai_recommendations_batch([item])[0]
