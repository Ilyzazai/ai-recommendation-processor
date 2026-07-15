import json
import os
from datetime import datetime, timezone

import azure.functions as func
from azure.storage.blob import BlobServiceClient, ContentSettings

from main import (
    get_items,
    get_resource_name,
    get_resource_type,
    get_region,
    get_cost,
    get_nested_recommendations,
    calculate_item_savings,
    count_by_priority
)

from ai_client import generate_ai_recommendations_batch


app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)


def build_final_recommendation(item: dict, index: int, ai_result: dict) -> dict:
    resource_name = get_resource_name(item)
    resource_type = get_resource_type(item)
    cost = get_cost(item)
    analyzer_recommendations = get_nested_recommendations(item)
    estimated_savings = calculate_item_savings(analyzer_recommendations)

    return {
        "recommendationId": f"R-{index:03}",
        "resourceId": item.get("resourceId"),
        "resourceName": resource_name,
        "resourceType": resource_type,
        "resourceGroup": item.get("resourceGroup"),
        "region": get_region(item),
        "sku": item.get("sku"),
        "currentCost": cost.get("amount"),
        "currency": cost.get("currency"),
        "costWindowDays": cost.get("window_days"),
        "estimatedSavings": estimated_savings,
        "analyzerRecommendations": analyzer_recommendations,
        "evidence": {
            "metrics": item.get("metrics"),
            "flags": item.get("flags"),
            "tags": item.get("tags"),
            "powerState": item.get("powerState")
        },
        "priority": ai_result.get("priority"),
        "riskLevel": ai_result.get("riskLevel"),
        "aiRecommendation": ai_result.get("aiRecommendation"),
        "businessReason": ai_result.get("businessReason"),
        "actionPlan": ai_result.get("actionPlan"),
        "dashboardStatus": ai_result.get("dashboardStatus"),
        "aiMode": ai_result.get("aiMode", "azure-openai")
    }


def build_output_json(input_data: dict, ai_mode: str) -> dict:
    items = get_items(input_data)

    # ONE Azure AI call for all resources
    ai_results = generate_ai_recommendations_batch(items)

    final_recommendations = []

    for index, item in enumerate(items, start=1):
        ai_result = ai_results[index - 1]
        final_recommendations.append(
            build_final_recommendation(item, index, ai_result)
        )

    total_current_cost = round(
        sum(rec.get("currentCost") or 0 for rec in final_recommendations),
        4
    )

    total_estimated_savings = round(
        sum(rec.get("estimatedSavings") or 0 for rec in final_recommendations),
        4
    )

    return {
        "reportInfo": {
            "title": "AI-Powered Cloud Cost and Resource Optimization Report",
            "cloudProvider": "Azure",
            "currency": "CAD",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "generatedBy": "Azure Function - AI Recommendation Processor",
            "aiMode": ai_mode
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


@app.route(route="process", methods=["GET", "POST"])
def process(req: func.HttpRequest) -> func.HttpResponse:
    try:
        connection_string = os.environ["STORAGE_CONNECTION_STRING"]

        input_container = os.getenv("INPUT_CONTAINER", "analyzer-input")
        input_blob_name = os.getenv("INPUT_BLOB_NAME", "analyzer-output.json")
        output_container = os.getenv("OUTPUT_CONTAINER", "ai-output")
        latest_output_blob_name = os.getenv("LATEST_OUTPUT_BLOB_NAME", "latest/ai_recommendations.json")
        history_output_prefix = os.getenv("HISTORY_OUTPUT_PREFIX", "history")
        ai_mode = os.getenv("AI_MODE", "azure-openai")

        blob_service_client = BlobServiceClient.from_connection_string(connection_string)

        input_blob_client = blob_service_client.get_blob_client(
            container=input_container,
            blob=input_blob_name
        )

        input_json_text = input_blob_client.download_blob().readall().decode("utf-8")
        input_data = json.loads(input_json_text)

        output_data = build_output_json(input_data, ai_mode)
        output_json_text = json.dumps(output_data, indent=2)

        latest_blob_client = blob_service_client.get_blob_client(
            container=output_container,
            blob=latest_output_blob_name
        )

        latest_blob_client.upload_blob(
            output_json_text,
            overwrite=True,
            content_settings=ContentSettings(content_type="application/json")
        )

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        history_blob_name = f"{history_output_prefix}/ai_recommendations_{timestamp}.json"

        history_blob_client = blob_service_client.get_blob_client(
            container=output_container,
            blob=history_blob_name
        )

        history_blob_client.upload_blob(
            output_json_text,
            overwrite=True,
            content_settings=ContentSettings(content_type="application/json")
        )

        response_body = {
            "status": "success",
            "message": "AI recommendation JSON created successfully.",
            "inputBlob": f"{input_container}/{input_blob_name}",
            "latestOutputBlob": f"{output_container}/{latest_output_blob_name}",
            "historyOutputBlob": f"{output_container}/{history_blob_name}",
            "aiMode": ai_mode,
            "resourcesProcessed": output_data["summary"]["resourcesWithRecommendations"],
            "totalEstimatedSavings": output_data["summary"]["totalEstimatedSavings"]
        }

        return func.HttpResponse(
            json.dumps(response_body, indent=2),
            status_code=200,
            mimetype="application/json"
        )

    except Exception as error:
        return func.HttpResponse(
            json.dumps({"status": "error", "message": str(error)}, indent=2),
            status_code=500,
            mimetype="application/json"
        )
