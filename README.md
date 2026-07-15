# AI Recommendation Processor — Final Documentation

**Project:** AI-Powered Cloud Cost and Resource Optimization  
**Component Owner:** Ilyas Zazai  
**Component Name:** AI Recommendation Processor  
**Cloud Provider:** Microsoft Azure  
**Runtime:** Azure Functions with Python  
**AI Service:** Azure OpenAI  
**Storage Service:** Azure Blob Storage  
**Dashboard Consumer:** Dashboard UI reads the final JSON output  

---

## 1. Component Overview

The AI Recommendation Processor is the AI layer of the cloud cost optimization system.

Its job is to take structured findings from the analyzer, send those findings to Azure OpenAI, generate readable optimization recommendations, and save a final dashboard-ready JSON file.

The processor does not scrape Azure resources directly and does not build the dashboard. It sits between the analyzer and the dashboard.

```text
Azure resource scraper
        ↓
Rule-based analyzer
        ↓
AI Recommendation Processor
        ↓
Dashboard
```

The AI processor adds business-friendly reasoning to the analyzer findings.

---

## 2. Main Purpose

The analyzer produces structured findings such as idle resources, low utilization, missing tags, unused resources, or oversized services.

The AI Recommendation Processor converts those findings into:

```text
plain-language recommendations
business reasons
risk levels
priority levels
action plans
dashboard-ready JSON
```

The AI does not replace the analyzer. The analyzer identifies the issue first. The AI explains the issue and produces a useful recommendation for a human reviewer.

---

## 3. High-Level Architecture

```text
analyzer-output.json
        ↓
Azure Blob Storage
        ↓
HTTP-triggered Azure Function
        ↓
Python processing logic
        ↓
Azure OpenAI batch call
        ↓
AI recommendation response
        ↓
Final JSON output
        ↓
Azure Blob Storage
        ↓
Dashboard
```

Simplified architecture:

```text
Blob input → Azure Function → Azure OpenAI → Blob output → Dashboard
```

---

## 4. Azure Resources Used

### Resource Group

```text
rg-ai-processor-demo
```

All Azure resources for this component are grouped under this resource group.

### Storage Account

```text
aiprocilyas123
```

This storage account stores both the analyzer input file and the AI recommendation output file.

### Blob Containers

```text
analyzer-input
ai-output
```

The `analyzer-input` container stores the analyzer JSON file.

The `ai-output` container stores the generated AI recommendation JSON files.

### Azure Function App

```text
func-ai-processor-ilyas
```

This Function App runs the Python processor code.

### Azure OpenAI Deployment

```text
gpt-5
```

The deployed Azure OpenAI model used to generate recommendations.

---

## 5. Blob Storage Structure

### Input Blob

```text
analyzer-input/analyzer-output.json
```

This file is created by the analyzer stage and used as the input for the AI processor.

It contains resource data, costs, metrics, flags, and analyzer recommendations.

### Latest Output Blob

```text
ai-output/latest/ai_recommendations.json
```

This is the main output file. It is overwritten each time the processor runs.

The dashboard should read this latest file.

### History Output Blobs

```text
ai-output/history/ai_recommendations_TIMESTAMP.json
```

A timestamped history copy is created every time the processor runs.

This is useful for debugging, audit, and comparing previous outputs.

### Why `latest` and `history` look like folders

Azure Blob Storage uses blob name prefixes. A blob name such as:

```text
latest/ai_recommendations.json
```

appears like a folder in the portal, even though it is part of the blob name.

---

## 6. Current Trigger Design

The current processor uses an HTTP trigger.

The Function does not automatically start just because a file exists in Blob Storage. The Function starts only when its HTTP endpoint is called.

Current flow:

```text
analyzer-output.json already exists in Blob Storage
        ↓
Pipeline, curl, or portal Test/Run calls Function endpoint
        ↓
Azure Function starts
        ↓
Function reads analyzer-output.json
        ↓
Function calls Azure OpenAI
        ↓
Function writes ai_recommendations.json
```

The endpoint route is:

```text
/api/process
```

The Function URL format is:

```text
https://func-ai-processor-ilyas...azurewebsites.net/api/process
```

The endpoint is protected by a Function key:

```text
/api/process?code=FUNCTION_KEY
```

---

## 7. Future Trigger Design Options

### Option 1 — HTTP / Pipeline Trigger

This is the current design.

```text
Analyzer uploads analyzer-output.json
        ↓
Pipeline calls Azure Function endpoint
        ↓
Function processes the file
```

Advantages:

```text
controlled execution
safe for cost management
easy to trigger manually
good for demo and CI/CD integration
prevents accidental AI usage
```

### Option 2 — Blob Trigger

A future version could use a Blob trigger.

```text
Analyzer uploads analyzer-output.json
        ↓
Blob event automatically triggers Function
        ↓
Function processes the new file
```

Advantages:

```text
more automated
near real-time processing
less manual orchestration
```

Risk:

```text
every file upload or overwrite may trigger Azure OpenAI usage
higher chance of accidental cost
requires stronger guardrails
```

For the current project, HTTP trigger is safer because it controls when Azure OpenAI runs.

---

## 8. Environment Variables

Environment variables are configured in Azure Function App settings.

Secrets are not stored in code or GitHub.

### Storage Variables

```text
STORAGE_CONNECTION_STRING
```

Allows the Function to connect to Azure Blob Storage.

```text
INPUT_CONTAINER=analyzer-input
```

Input container name.

```text
INPUT_BLOB_NAME=analyzer-output.json
```

Input blob name.

```text
OUTPUT_CONTAINER=ai-output
```

Output container name.

```text
LATEST_OUTPUT_BLOB_NAME=latest/ai_recommendations.json
```

Stable latest output path.

```text
HISTORY_OUTPUT_PREFIX=history
```

Prefix for history output files.

### AI Variables

```text
AI_MODE=azure-openai
```

Marks the output as generated using real Azure OpenAI.

```text
OPENAI_BASE_URL=https://openai-ai-processor-ilyas.openai.azure.com/openai/v1/
```

Azure OpenAI endpoint.

```text
OPENAI_API_KEY
```

Secret key used to call Azure OpenAI.

```text
AZURE_OPENAI_DEPLOYMENT=gpt-5
```

Deployment name for the Azure OpenAI model.

---

## 9. Important Security Rule

The following values should never be committed to GitHub:

```text
OPENAI_API_KEY
STORAGE_CONNECTION_STRING
FUNCTION_KEY
.env
local.settings.json
publish-profile.xml
real analyzer/output JSON files
```

Secrets stay in:

```text
Azure Function App settings
GitHub Actions secrets, only when needed for pipeline trigger
```

GitHub Actions only needs the Function URL and Function key if it is triggering the deployed Function.

---

## 10. Project Folder Structure

The processor code is stored in:

```text
ai-recommendation-processor/
```

Important files:

```text
ai-recommendation-processor/
├── ai_client.py
├── function_app.py
├── main.py
├── host.json
├── requirements.txt
└── .funcignore
```

---

## 11. File Responsibilities

### `function_app.py`

This is the Azure Function entry point.

It contains:

```python
app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)
```

and the HTTP route:

```python
@app.route(route="process", methods=["GET", "POST"])
def process(req: func.HttpRequest) -> func.HttpResponse:
```

This means when `/api/process` is called, Azure runs the `process()` function.

Main responsibilities:

```text
read environment variables
connect to Blob Storage
download analyzer-output.json
call AI batch recommendation logic
build final JSON
upload latest output
upload history output
return success/error response
```

---

### `main.py`

This file contains helper functions for reading and normalizing analyzer data.

Important functions include:

```text
get_items()
get_resource_name()
get_resource_type()
get_region()
get_cost()
get_nested_recommendations()
calculate_item_savings()
count_by_priority()
```

Purpose:

```text
extract resource list
extract cost data
extract metrics
extract analyzer recommendations
calculate estimated savings
count priority totals
```

`main.py` is not the cloud trigger. It is the helper/processing layer.

---

### `ai_client.py`

This file contains the Azure OpenAI integration.

Main function:

```python
generate_ai_recommendations_batch(items)
```

Purpose:

```text
read Azure OpenAI environment variables
prepare compact resource data
build system prompt
send batch request to Azure OpenAI
parse AI response
return structured recommendations
```

The file also contains a compatibility function:

```python
generate_ai_recommendation(item)
```

This supports single-resource calls by internally using the batch function.

---

### `requirements.txt`

Contains Python dependencies:

```text
azure-functions
azure-storage-blob
openai
```

Meaning:

```text
azure-functions      = Azure Function runtime support
azure-storage-blob   = read/write Azure Blob Storage
openai               = call Azure OpenAI through the OpenAI SDK
```

---

### `host.json`

Azure Functions runtime configuration.

Example:

```json
{
  "version": "2.0"
}
```

---

### `.funcignore`

Controls which files are ignored during Azure Function deployment.

Should exclude local/private files such as:

```text
.venv/
__pycache__/
data/
output/
.env
local.settings.json
```

---

## 12. Python Code Flow

The core code flow is:

```text
function_app.py
   ↓ imports helper functions from main.py
main.py
   ↓ returns cleaned resource data
function_app.py
   ↓ calls generate_ai_recommendations_batch()
ai_client.py
   ↓ calls Azure OpenAI
Azure OpenAI
   ↓ returns AI recommendations
function_app.py
   ↓ builds final JSON
function_app.py
   ↓ saves final JSON to Blob Storage
```

Detailed flow:

```text
1. HTTP request calls /api/process.
2. Azure runs function_app.py.
3. process() reads environment variables.
4. process() connects to Blob Storage.
5. process() downloads analyzer-output.json.
6. build_output_json() extracts resource items.
7. generate_ai_recommendations_batch() sends all resources to Azure OpenAI.
8. Azure OpenAI returns recommendation JSON.
9. build_final_recommendation() combines analyzer data with AI output.
10. Final JSON is created with reportInfo, summary, and recommendations.
11. Latest output is uploaded to ai-output/latest/ai_recommendations.json.
12. History output is uploaded to ai-output/history/.
13. Function returns success response.
```

---

## 13. How Python Files Call Each Other

Python files in the same folder can import each other.

In `function_app.py`, helper functions are imported from `main.py`:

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

The AI function is imported from `ai_client.py`:

```python
from ai_client import generate_ai_recommendations_batch
```

Then `function_app.py` calls:

```python
items = get_items(input_data)
ai_results = generate_ai_recommendations_batch(items)
```

So `function_app.py` is the orchestrator, while `main.py` and `ai_client.py` provide support logic.

---

## 14. Azure OpenAI API Call

The AI call happens in `ai_client.py` using the OpenAI Python SDK.

The main call looks like:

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

Although this looks like a Python method call, behind the scenes it is an HTTPS API request to Azure OpenAI.

The call includes:

```text
Azure OpenAI endpoint
API key
deployment name
system prompt
resource JSON data
required JSON response format
```

---

## 15. Prompt Design

The prompt is inside `ai_client.py`.

The system prompt instructs the model to act as an Azure cloud cost optimization assistant.

The AI is told to:

```text
use only the provided JSON
return valid JSON only
create one recommendation per resource
not invent costs, metrics, SKUs, regions, or resource names
provide priority, risk, business reason, and action plan
```

The user prompt contains the actual resource findings.

The Function sends:

```text
system instructions
+
analyzer resource data
```

Azure OpenAI returns structured JSON.

---

## 16. Batch AI Optimization

### Original Design

The first real AI version called Azure OpenAI once per resource.

```text
16 resources = 16 separate Azure OpenAI API calls
```

This caused:

```text
high latency
repeated API overhead
timeout risk
less predictable performance
higher request overhead
```

### Final Design

The final version sends all resources in one request.

```text
16 resources = 1 Azure OpenAI batch call
```

Benefits:

```text
fewer API calls
lower overhead
less timeout risk
faster end-to-end processing
better for dashboard/report generation
easier to debug
```

This design fixed the timeout issue.

---

## 17. AI Output vs Analyzer Output

### Comes from Analyzer / Original JSON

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

### Comes from Azure OpenAI

```text
priority
riskLevel
aiRecommendation
businessReason
actionPlan
dashboardStatus
aiMode
```

The AI does not create fake resources. It uses analyzer facts and turns them into recommendations.

---

## 18. Final JSON Structure

The final output has three top-level sections:

```text
reportInfo
summary
recommendations
```

### `reportInfo`

Contains report metadata:

```text
title
cloudProvider
currency
generatedAt
generatedBy
aiMode
```

Important:

```text
aiMode = azure-openai
```

This confirms real Azure OpenAI was used.

### `summary`

Used for dashboard summary cards:

```text
resourcesAnalyzed
resourcesWithRecommendations
totalCurrentCost
totalEstimatedSavings
highPriorityCount
mediumPriorityCount
lowPriorityCount
```

### `recommendations`

Array of recommendation objects.

Each object represents one Azure resource and includes:

```text
recommendationId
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
evidence
priority
riskLevel
aiRecommendation
businessReason
actionPlan
dashboardStatus
aiMode
```

---

## 19. Dashboard Integration

The dashboard should use:

```text
ai-output/latest/ai_recommendations.json
```

Dashboard cards can use:

```text
summary.resourcesAnalyzed
summary.resourcesWithRecommendations
summary.totalCurrentCost
summary.totalEstimatedSavings
summary.highPriorityCount
summary.mediumPriorityCount
summary.lowPriorityCount
```

Dashboard table columns can use:

```text
recommendationId
resourceName
resourceType
resourceGroup
region
currentCost
estimatedSavings
priority
riskLevel
dashboardStatus
aiMode
```

Dashboard detail view can use:

```text
aiRecommendation
businessReason
actionPlan
analyzerRecommendations
evidence.metrics
evidence.flags
```

---

## 20. GitHub Repository Integration

The team repository is:

```text
IXMedia-ai/Kafa
```

The AI processor code was added under:

```text
ai-recommendation-processor/
```

The active pipeline branch is:

```text
CICD
```

The correct pull request target for pipeline integration is:

```text
base: CICD
compare: ilyas-ai-processor-cicd
```

Not real `main`.

---

## 21. GitHub Actions Pipeline Integration

The pipeline file is:

```text
.github/workflows/ci-cd-pipeline.yml
```

Existing jobs:

```text
validate-and-test
security-scan
```

Added job:

```text
trigger-ai-processor
```

The trigger job calls the deployed Azure Function.

GitHub Actions uses these secrets:

```text
AI_PROCESSOR_FUNCTION_URL
AI_PROCESSOR_FUNCTION_KEY
```

GitHub does not need:

```text
OPENAI_API_KEY
STORAGE_CONNECTION_STRING
```

Those already exist inside Azure Function App settings.

---

## 22. Pipeline Trigger Behavior

The trigger job was designed to avoid unnecessary Azure OpenAI cost.

It can be configured to run manually or on push to the CICD branch.

Manual-only condition:

```yaml
if: github.event_name == 'workflow_dispatch'
```

Allow manual run or push to CICD:

```yaml
if: github.event_name == 'workflow_dispatch' || (github.event_name == 'push' && github.ref == 'refs/heads/CICD')
```

Why this matters:

```text
pull_request event = checks code only
workflow_dispatch = manually run full pipeline
push to CICD = run after merge into CICD
```

If the job is skipped during pull request checks, that is expected when the condition only allows manual runs.

---

## 23. Function Start and Stop Commands

Start Function App:

```bash
az functionapp start \
  --resource-group rg-ai-processor-demo \
  --name func-ai-processor-ilyas
```

Stop Function App:

```bash
az functionapp stop \
  --resource-group rg-ai-processor-demo \
  --name func-ai-processor-ilyas
```

Stopping the Function helps prevent accidental executions and cost.

---

## 24. Manual Function Test

To test the Function from terminal:

```bash
FUNCTION_URL=$(az functionapp function show \
  --resource-group rg-ai-processor-demo \
  --name func-ai-processor-ilyas \
  --function-name process \
  --query invokeUrlTemplate \
  --output tsv)

FUNCTION_KEY=$(az functionapp function keys list \
  --resource-group rg-ai-processor-demo \
  --name func-ai-processor-ilyas \
  --function-name process \
  --query default \
  --output tsv | tr -d '\r\n')

curl -i -X POST "${FUNCTION_URL}?code=${FUNCTION_KEY}"
```

Expected success response includes:

```text
"status": "success"
"aiMode": "azure-openai"
"resourcesProcessed": 16
```

---

## 25. Deployment Model

### Current Project Deployment

The code was deployed manually using Azure Functions Core Tools:

```bash
func azure functionapp publish func-ai-processor-ilyas --python
```

This uploads the Function App folder to Azure.

Azure Portal then shows deployed files such as:

```text
function_app.py
ai_client.py
main.py
requirements.txt
host.json
```

### Future Industry Deployment

A stronger CI/CD version should deploy the Function App folder automatically.

Future flow:

```text
GitHub push
        ↓
GitHub Actions tests
        ↓
GitHub Actions deploys ai-recommendation-processor/
        ↓
Pipeline optionally triggers Function
        ↓
Function writes latest JSON
        ↓
Dashboard updates
```

---

## 26. Why the Full Folder Must Be Deployed

The Function App is not only one file.

The files depend on each other:

```text
function_app.py imports main.py
function_app.py imports ai_client.py
ai_client.py uses openai package
function_app.py uses azure-storage-blob package
requirements.txt installs dependencies
host.json configures Azure Functions runtime
```

Therefore, the full folder should be deployed together:

```text
ai-recommendation-processor/
```

Not only `function_app.py`.

---

## 27. Presentation Summary

Short explanation:

```text
My component is an HTTP-triggered Azure Function that reads analyzer findings from Blob Storage, sends all resource findings to Azure OpenAI in one batch request, receives structured AI recommendations, and writes a dashboard-ready JSON file back to Blob Storage.
```

More detailed explanation:

```text
The analyzer provides the factual findings. My processor uses Azure OpenAI to convert those findings into business-friendly recommendations, including priority, risk level, business reason, and action plan. The final JSON is saved to ai-output/latest so the dashboard can display it.
```

Key improvement:

```text
The first version called Azure OpenAI once per resource, which caused timeout risk. The final version sends all resources in one batch request, reducing API overhead and improving performance.
```

---

## 28. Final End-to-End Flow

```text
1. Scraper collects Azure resource/cost/usage data.
2. Analyzer creates analyzer-output.json with findings.
3. analyzer-output.json is stored in analyzer-input container.
4. Azure Function /api/process is triggered.
5. Function reads analyzer-output.json from Blob Storage.
6. Function prepares findings using main.py.
7. Function calls Azure OpenAI through ai_client.py.
8. Azure OpenAI returns structured recommendations.
9. Function combines analyzer data with AI recommendation fields.
10. Function writes ai-output/latest/ai_recommendations.json.
11. Function writes a history copy.
12. Dashboard reads the latest JSON.
```

---

## 29. Final One-Line Architecture

```text
Azure Blob input → HTTP-triggered Azure Function → Azure OpenAI batch call → AI recommendation JSON → Azure Blob output → Dashboard
```

---

## 30. Important Notes for Future Work

Potential future improvements:

```text
Blob/Event trigger for automatic processing when analyzer output is uploaded
CI/CD deploy job for Function App code
Managed Identity instead of storage connection string
Key Vault for secrets
retry logic for AI calls
better schema validation
cost-aware thresholds
multi-cloud support
automated dashboard refresh
```

Current version is working and validated for the capstone/demo architecture.
