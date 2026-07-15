# Python Code Explanation — AI Recommendation Processor

## 1. Python Code Architecture

The project has three main Python files:

```text
main.py
ai_client.py
function_app.py
```

Each file has a separate responsibility.

```text
main.py
= helper functions for reading and cleaning analyzer data

ai_client.py
= connects to Azure OpenAI and gets AI recommendations

function_app.py
= Azure Function entry point; controls the full cloud workflow
```

The clean architecture is:

```text
main.py
= data processing helpers

ai_client.py
= AI service client

function_app.py
= cloud orchestration layer

Blob Storage
= input/output persistence

Azure OpenAI
= AI recommendation engine

Dashboard
= presentation layer
```

---

## 2. `main.py` — Data Processing Helpers

`main.py` is the helper file.

Its job is to take the analyzer JSON and extract useful fields from it.

The analyzer JSON can be nested, so helper functions are used to keep the rest of the code clean and consistent.

### Main Purpose

```text
Read analyzer data
Extract resource information
Extract cost information
Extract analyzer recommendations
Calculate estimated savings
Count recommendation priorities
```

---

## 3. Important Functions in `main.py`

### `get_items(input_data)`

This function gets the list of Azure resources from the analyzer JSON.

Conceptually:

```python
items = get_items(input_data)
```

Meaning:

```text
Get all analyzed Azure resources from the input JSON.
```

Example result:

```text
[
  resource 1,
  resource 2,
  resource 3,
  ...
]
```

---

### `get_resource_name(item)`

This extracts the Azure resource name.

Example:

```text
th01-vm
```

The analyzer JSON may store names in different fields, so this helper makes the code safer.

---

### `get_resource_type(item)`

This extracts the Azure resource type.

Example:

```text
microsoft.compute/virtualmachines
```

This tells the dashboard whether the resource is a VM, disk, storage account, public IP, network watcher, or another Azure resource type.

---

### `get_region(item)`

This extracts the Azure region.

Example:

```text
eastus2
```

The region is included in the final recommendation JSON and can be shown in the dashboard.

---

### `get_cost(item)`

This extracts the cost object from the analyzer JSON.

Example:

```json
{
  "amount": 1.9448,
  "currency": "CAD",
  "window_days": 30
}
```

The final output uses this for:

```text
currentCost
currency
costWindowDays
```

---

### `get_nested_recommendations(item)`

This extracts the analyzer findings for one resource.

Example analyzer findings:

```text
Idle virtual machine
Low CPU utilization
Missing Owner tag
Potential oversized service
Resource outside preferred region
```

These findings are important because Azure OpenAI uses them as evidence.

The AI does not randomly guess. It reads these analyzer recommendations and converts them into business-friendly output.

---

### `calculate_item_savings(recommendations)`

This calculates estimated savings for one resource.

The analyzer may already have savings values inside each finding. This function adds them together.

Example:

```text
Idle VM saving: 1.50
Low CPU saving: 0.50
Tag issue saving: 0.00

Total estimated saving: 2.00
```

This becomes:

```json
"estimatedSavings": 2.00
```

---

### `count_by_priority(final_recommendations, priority)`

This counts how many recommendations are High, Medium, or Low priority.

Example:

```python
count_by_priority(final_recommendations, "High")
```

Returns:

```text
number of High priority recommendations
```

This is used in the dashboard summary:

```text
highPriorityCount
mediumPriorityCount
lowPriorityCount
```

---

## 4. `ai_client.py` — Azure OpenAI Code

`ai_client.py` is the AI connection file.

This file connects the project to Azure OpenAI.

### Main Responsibility

```text
Receive resource list
Prepare AI prompt
Send data to Azure OpenAI
Receive AI recommendation JSON
Return clean AI results to function_app.py
```

---

## 5. Main Imports in `ai_client.py`

```python
import json
import os
from openai import OpenAI
```

Meaning:

```text
json
= converts Python objects to JSON and JSON back to Python objects

os
= reads environment variables from Azure Function App

OpenAI
= client used to call Azure OpenAI
```

---

## 6. `clean_json_text(text)`

Sometimes AI models return JSON inside markdown formatting like:

```text
```json
{ ... }
```
```

That can break Python JSON parsing.

The `clean_json_text()` function removes markdown wrappers.

Purpose:

```text
Clean the AI response so Python can parse it as JSON.
```

Example:

```python
clean_json_text(ai_text)
```

Turns this:

```text
```json
{"recommendations": []}
```
```

Into this:

```json
{"recommendations": []}
```

---

## 7. `generate_ai_recommendations_batch(items)`

This is the most important AI function.

```python
generate_ai_recommendations_batch(items)
```

It sends all resources to Azure OpenAI in one request.

This was the final correct solution.

---

## 8. Why Batch AI Was Needed

The first design called Azure OpenAI once for each resource.

That looked like this:

```text
16 resources
↓
16 Azure OpenAI calls
↓
slow
↓
timeout
```

The final design works like this:

```text
16 resources
↓
1 Azure OpenAI call
↓
16 recommendations returned together
```

This is faster, cleaner, and better for an Azure Function.

---

## 9. Reading Azure OpenAI Settings

Inside `ai_client.py`, the code reads these environment variables:

```python
base_url = os.getenv("OPENAI_BASE_URL")
api_key = os.getenv("OPENAI_API_KEY")
deployment_name = os.getenv("AZURE_OPENAI_DEPLOYMENT")
```

Meaning:

```text
OPENAI_BASE_URL
= Azure OpenAI endpoint

OPENAI_API_KEY
= secret key used to access Azure OpenAI

AZURE_OPENAI_DEPLOYMENT
= deployed model name, gpt-5
```

The code checks that these values exist.

Example:

```python
if not base_url:
    raise RuntimeError("Missing OPENAI_BASE_URL environment variable.")
```

This is useful because if something is missing, the error clearly explains what is wrong.

---

## 10. Creating the OpenAI Client

```python
client = OpenAI(api_key=api_key, base_url=base_url)
```

This creates the connection to Azure OpenAI.

Even though the package is called `openai`, it uses Azure OpenAI because the `base_url` points to the Azure OpenAI endpoint.

---

## 11. Compacting the Resource Data

The analyzer JSON can be large. Before sending data to AI, the code creates a smaller version of each resource.

Example structure:

```python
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
```

This sends the AI only what it needs:

```text
resource name
resource type
resource group
region
SKU
cost
currency
metrics
flags
analyzer findings
```

This makes the AI request smaller and more focused.

---

## 12. The AI Prompt

The prompt is inside `ai_client.py`.

The prompt tells Azure OpenAI what role it should perform.

It tells the model:

```text
You are an Azure cloud cost optimization assistant.
You will receive a list of Azure resources.
Create one dashboard-ready AI recommendation per resource.
Use only the provided JSON.
Do not invent resource names, costs, metrics, SKU, or region.
Return valid JSON only.
```

This is important because the dashboard needs structured JSON, not a normal paragraph response.

---

## 13. Required AI Output Structure

The prompt tells AI to return this structure:

```json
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
```

So the AI does not decide the format randomly. The code forces a dashboard-ready structure.

---

## 14. Sending the Azure OpenAI Request

This is the actual Azure OpenAI call:

```python
response = client.chat.completions.create(
    model=deployment_name,
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(user_prompt, indent=2)}
    ],
    response_format={"type": "json_object"}
)
```

Meaning:

```text
model=deployment_name
= use the deployed Azure OpenAI model, gpt-5

system message
= instructions for how the AI should behave

user message
= actual resource data

response_format={"type": "json_object"}
= force AI to return JSON
```

This is the core AI integration.

---

## 15. Reading the AI Response

After Azure OpenAI responds:

```python
ai_text = response.choices[0].message.content
data = json.loads(clean_json_text(ai_text))
```

Meaning:

```text
Get the AI response text
Clean it
Convert it from JSON text into a Python dictionary
```

Then:

```python
ai_recommendations = data.get("recommendations", [])
```

This extracts the recommendation list.

---

## 16. Matching AI Results Back to Resources

The AI returns recommendations using IDs like:

```text
R-001
R-002
R-003
```

The code creates a dictionary:

```python
by_id = {
    rec.get("recommendationId"): rec
    for rec in ai_recommendations
}
```

This allows the code to match each AI result back to the correct original resource.

Example:

```text
R-001 → VM recommendation
R-002 → disk recommendation
R-003 → public IP recommendation
```

This prevents resource data and AI recommendations from becoming mixed up.

---

## 17. Fallback Recommendation

The code also has a fallback recommendation.

If Azure OpenAI misses one resource, the code creates a default recommendation.

Example fallback:

```text
Review this resource based on analyzer findings and apply optimization after validation.
```

This prevents the whole Function from failing if one AI item is missing.

This is defensive programming.

---

## 18. `generate_ai_recommendation(item)`

This function exists for compatibility:

```python
def generate_ai_recommendation(item: dict) -> dict:
    return generate_ai_recommendations_batch([item])[0]
```

Meaning:

```text
If older code sends one resource, still support it.
Internally, it uses the batch function.
```

This keeps older code from breaking.

---

## 19. `function_app.py` — Azure Function Code

`function_app.py` is the file Azure runs.

It is the cloud entry point.

---

## 20. Main Imports in `function_app.py`

```python
import json
import os
from datetime import datetime, timezone

import azure.functions as func
from azure.storage.blob import BlobServiceClient, ContentSettings
```

Meaning:

```text
json
= read and write JSON

os
= read environment variables

datetime, timezone
= create timestamp for generatedAt and history filename

azure.functions
= Azure Function runtime

BlobServiceClient
= connect to Azure Blob Storage

ContentSettings
= save output as application/json
```

---

## 21. Importing Helper Functions

```python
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
```

This means `function_app.py` uses helper functions from `main.py`.

The Azure Function does not repeat all extraction logic.

---

## 22. Importing the AI Function

```python
from ai_client import generate_ai_recommendations_batch
```

This imports the batch AI function.

Flow:

```text
function_app.py
↓
calls generate_ai_recommendations_batch()
↓
ai_client.py
↓
Azure OpenAI
```

---

## 23. Creating the Azure Function App Object

```python
app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)
```

This creates the Function App object.

`FUNCTION` auth level means the endpoint needs a function key.

That is why the HTTP request used:

```text
?code=FUNCTION_KEY
```

Without the key, unauthorized users cannot trigger the Function.

---

## 24. `build_final_recommendation()`

This function builds one final recommendation object.

Input:

```text
one original resource item
its index number
one AI result
```

Output:

```text
one complete dashboard-ready recommendation object
```

It combines original analyzer data and AI-generated data.

---

## 25. Original Data Added

From the analyzer/resource:

```python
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
}
```

These fields come from the analyzer file.

---

## 26. AI Fields Added

From Azure OpenAI:

```python
"priority": ai_result.get("priority"),
"riskLevel": ai_result.get("riskLevel"),
"aiRecommendation": ai_result.get("aiRecommendation"),
"businessReason": ai_result.get("businessReason"),
"actionPlan": ai_result.get("actionPlan"),
"dashboardStatus": ai_result.get("dashboardStatus"),
"aiMode": ai_result.get("aiMode", "azure-openai")
```

These fields come from AI.

Each final recommendation has:

```text
evidence from analyzer
+
AI explanation and action plan
```

That is the main value of the processor.

---

## 27. `build_output_json()`

This function builds the full final JSON file.

It starts by getting all resources:

```python
items = get_items(input_data)
```

Then it sends all resources to AI:

```python
ai_results = generate_ai_recommendations_batch(items)
```

This is the batch call.

Then it loops through each resource and builds the final recommendation objects:

```python
for index, item in enumerate(items, start=1):
    ai_result = ai_results[index - 1]
    final_recommendations.append(
        build_final_recommendation(item, index, ai_result)
    )
```

Meaning:

```text
Resource 1 + AI result 1 → final recommendation 1
Resource 2 + AI result 2 → final recommendation 2
Resource 3 + AI result 3 → final recommendation 3
```

---

## 28. Calculating Totals

The code calculates total current cost:

```python
total_current_cost = round(
    sum(rec.get("currentCost") or 0 for rec in final_recommendations),
    4
)
```

It also calculates total estimated savings:

```python
total_estimated_savings = round(
    sum(rec.get("estimatedSavings") or 0 for rec in final_recommendations),
    4
)
```

These values become dashboard summary cards.

---

## 29. Final JSON Returned

The function returns:

```python
{
    "reportInfo": {...},
    "summary": {...},
    "recommendations": final_recommendations
}
```

So the final output has three main parts:

```text
reportInfo
summary
recommendations
```

---

## 30. `process(req)` — Main Azure Function

This is the function that runs when the endpoint is called.

Route:

```python
@app.route(route="process", methods=["GET", "POST"])
def process(req: func.HttpRequest) -> func.HttpResponse:
```

Meaning:

```text
When someone calls /api/process,
run process().
```

---

## 31. Step 1: Read Environment Variables

Inside `process()`, the code reads:

```python
connection_string = os.environ["STORAGE_CONNECTION_STRING"]

input_container = os.getenv("INPUT_CONTAINER", "analyzer-input")
input_blob_name = os.getenv("INPUT_BLOB_NAME", "analyzer-output.json")
output_container = os.getenv("OUTPUT_CONTAINER", "ai-output")
latest_output_blob_name = os.getenv("LATEST_OUTPUT_BLOB_NAME", "latest/ai_recommendations.json")
history_output_prefix = os.getenv("HISTORY_OUTPUT_PREFIX", "history")
ai_mode = os.getenv("AI_MODE", "azure-openai")
```

This tells the function:

```text
where to read input
where to write output
which AI mode is being used
how to connect to storage
```

Some variables have default values.

Example:

```python
os.getenv("INPUT_CONTAINER", "analyzer-input")
```

Meaning:

```text
Use INPUT_CONTAINER if it exists.
If not, use analyzer-input.
```

---

## 32. Step 2: Connect to Blob Storage

```python
blob_service_client = BlobServiceClient.from_connection_string(connection_string)
```

This creates the Blob Storage client.

It allows Python to read and write blob files.

---

## 33. Step 3: Download Analyzer Input

```python
input_blob_client = blob_service_client.get_blob_client(
    container=input_container,
    blob=input_blob_name
)
```

This points to:

```text
analyzer-input/analyzer-output.json
```

Then:

```python
input_json_text = input_blob_client.download_blob().readall().decode("utf-8")
input_data = json.loads(input_json_text)
```

Meaning:

```text
Download the file
Decode it as text
Convert JSON text into a Python dictionary
```

---

## 34. Step 4: Build Output JSON

```python
output_data = build_output_json(input_data, ai_mode)
output_json_text = json.dumps(output_data, indent=2)
```

This runs the full processor:

```text
extract resources
call Azure OpenAI
combine results
create final JSON
```

Then it converts the Python dictionary back to JSON text.

---

## 35. Step 5: Save Latest Output

```python
latest_blob_client = blob_service_client.get_blob_client(
    container=output_container,
    blob=latest_output_blob_name
)
```

This points to:

```text
ai-output/latest/ai_recommendations.json
```

Then:

```python
latest_blob_client.upload_blob(
    output_json_text,
    overwrite=True,
    content_settings=ContentSettings(content_type="application/json")
)
```

Meaning:

```text
Upload final JSON
Overwrite previous latest file
Mark it as JSON content
```

This is the file the dashboard reads.

---

## 36. Step 6: Save History Output

```python
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
history_blob_name = f"{history_output_prefix}/ai_recommendations_{timestamp}.json"
```

This creates a timestamped file name.

Example:

```text
history/ai_recommendations_20260712_003850.json
```

Then it uploads the same JSON there.

Purpose:

```text
Keep backup copy of each run.
```

---

## 37. Step 7: Return Success Response

The function returns:

```python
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
```

This confirms:

```text
status
input file used
latest output file created
history file created
AI mode
number of resources processed
total estimated savings
```

---

## 38. Error Handling

The code has:

```python
except Exception as error:
```

If something fails, it returns a JSON error response:

```json
{
  "status": "error",
  "message": "error details here"
}
```

This helps debug missing settings, wrong endpoints, timeout issues, or code errors.

---

## 39. `requirements.txt`

This file tells Azure what libraries to install.

```text
azure-functions
azure-storage-blob
openai
```

Without these packages:

```text
Azure Function runtime would not work.
Blob Storage code would not work.
Azure OpenAI call would not work.
```

---

## 40. `host.json`

This file tells Azure Functions the runtime version.

```json
{
  "version": "2.0"
}
```

It is required for Azure Function projects.

---

## 41. `.funcignore`

This file tells Azure what not to upload.

It avoids uploading:

```text
.venv/
__pycache__/
data/
output/
.env
```

Reason:

```text
.venv is too large
__pycache__ is unnecessary
data and output are local test files
.env may contain secrets
```

Azure only needs the source code and configuration files.

---

## 42. Complete Runtime Flow

When the Function is triggered, this happens:

```text
1. HTTP request calls /api/process.

2. Azure runs function_app.py.

3. process() reads environment variables.

4. process() connects to Blob Storage.

5. process() downloads analyzer-input/analyzer-output.json.

6. build_output_json() extracts resources.

7. generate_ai_recommendations_batch() sends all resources to Azure OpenAI.

8. Azure OpenAI returns recommendation JSON.

9. build_final_recommendation() combines original analyzer data with AI output.

10. build_output_json() creates:
    reportInfo
    summary
    recommendations

11. process() uploads final JSON to:
    ai-output/latest/ai_recommendations.json

12. process() uploads backup JSON to:
    ai-output/history/ai_recommendations_TIMESTAMP.json

13. process() returns success response.
```

---

## 43. What Is AI-Generated vs Not AI-Generated

### Comes From Analyzer / Original JSON

```text
resourceId
resourceName
resourceType
resourceGroup
region
sku
currentCost
currency
costWindowDays
estimatedSavings
analyzerRecommendations
evidence.metrics
evidence.flags
evidence.tags
evidence.powerState
```

### Comes From Azure OpenAI

```text
priority
riskLevel
aiRecommendation
businessReason
actionPlan
dashboardStatus
aiMode
```

The AI does not create the resource data.

The AI explains, prioritizes, and recommends actions based on the analyzer data.

---

## 44. Why This Architecture Is Good

This design is good because:

```text
Input and output are separated in Blob Storage.
The Function App handles processing.
Azure OpenAI handles AI recommendation generation.
The dashboard only reads the final JSON.
Secrets are stored in environment variables.
History files are saved for debugging and audit.
Batch AI avoids timeout.
```

Final simple explanation:

```text
The Python code reads analyzer data from Blob Storage, sends all resource findings to Azure OpenAI in one batch, receives structured AI recommendations, combines them with the original resource data, and writes a dashboard-ready JSON file back to Blob Storage.
```
