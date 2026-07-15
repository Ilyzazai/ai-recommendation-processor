# GitHub Actions Resource Provisioning Guide  
## AI Recommendation Processor

This guide explains how to use the `provision-ai-processor-resources.yml` workflow to create or delete the Azure resources for the AI Recommendation Processor.

The goal of this workflow is to make the project easier to recreate later without manually rebuilding every Azure resource from the portal.

---

## 1. Purpose of This YAML Workflow

The workflow is designed to provision the Azure resources needed by the AI Recommendation Processor.

It can:

```text
Create all required Azure resources
Deploy the Azure Function code
Configure Function App environment variables
Delete all resources later to stop charges
```

This is useful because the current Azure resources may create cost if they are left running for a long time.

---

## 2. What the Workflow Creates

When the workflow is run with:

```text
action = create
```

it creates:

```text
Resource Group
Storage Account
Blob container: analyzer-input
Blob container: ai-output
Azure OpenAI resource
Azure OpenAI model deployment
Azure Function App
Function App application settings
Optional Function App code deployment
```

The main resources are:

```text
Resource Group:
rg-ai-processor-demo

Storage Account:
aiprocilyas123

Input Container:
analyzer-input

Output Container:
ai-output

Function App:
func-ai-processor-ilyas

Azure OpenAI Resource:
openai-ai-processor-ilyas

Azure OpenAI Deployment:
gpt-5
```

---

## 3. What the Workflow Deletes

When the workflow is run with:

```text
action = destroy
```

it deletes the entire resource group:

```text
rg-ai-processor-demo
```

That removes:

```text
Azure Function App
Storage Account
Blob containers
Azure OpenAI resource
Azure OpenAI deployment
All files inside those storage containers
```

Only run `destroy` when the project or test is finished.

---

## 4. Where to Save the YAML File

Create this folder in the GitHub repo:

```text
.github/workflows/
```

Save the workflow file as:

```text
.github/workflows/provision-ai-processor-resources.yml
```

If the repo already has a `.github/workflows` folder, place the file inside it.

---

## 5. Required GitHub Secret

The workflow needs one GitHub secret:

```text
AZURE_CREDENTIALS
```

This secret allows GitHub Actions to log in to Azure and create resources.

Do not put Azure credentials directly inside the YAML file.

---

## 6. Create the Azure Credentials Secret

### Step 1 — Login to Azure locally

In VS Code terminal:

```bash
az login
```

Check the active subscription:

```bash
az account show -o table
```

If needed, set the correct subscription:

```bash
az account set --subscription "<your-subscription-id>"
```

---

### Step 2 — Create a service principal

Run:

```bash
SUBSCRIPTION_ID=$(az account show --query id -o tsv)

az ad sp create-for-rbac   --name "github-ai-processor-provisioner"   --role Contributor   --scopes "/subscriptions/$SUBSCRIPTION_ID"   --json-auth
```

This command returns JSON similar to:

```json
{
  "clientId": "...",
  "clientSecret": "...",
  "subscriptionId": "...",
  "tenantId": "..."
}
```

Copy the full JSON output.

---

### Step 3 — Add it to GitHub Secrets

In GitHub:

```text
Repository
→ Settings
→ Secrets and variables
→ Actions
→ New repository secret
```

Add:

```text
Name:
AZURE_CREDENTIALS

Value:
paste the full JSON from the service principal command
```

---

## 7. Important Values to Check in the YAML

Before running the workflow, check these values at the top of the YAML file.

### Resource group

```yaml
RG: rg-ai-processor-demo
```

This is the resource group that will be created or deleted.

---

### Azure region

```yaml
LOCATION: eastus2
OPENAI_LOCATION: eastus2
```

If your subscription does not allow `eastus2`, change it to a region allowed by your subscription.

---

### Storage account name

```yaml
STORAGE_ACCOUNT: aiprocilyas123
```

Storage account names must be globally unique across Azure.

If Azure says the storage account name is already taken, change it to something unique, for example:

```yaml
STORAGE_ACCOUNT: aiprocilyas45678
```

Rules:

```text
lowercase letters and numbers only
no spaces
no special characters
globally unique
```

---

### Function App name

```yaml
FUNCTION_APP: func-ai-processor-ilyas
```

This is the name of the Azure Function App.

If the name is already taken, change it to a unique name.

---

### Azure OpenAI model settings

```yaml
OPENAI_DEPLOYMENT: gpt-5
OPENAI_MODEL_NAME: gpt-5
OPENAI_MODEL_VERSION: "2025-08-07"
OPENAI_SKU_NAME: GlobalStandard
OPENAI_SKU_CAPACITY: "1"
```

If Azure rejects the model deployment, it usually means the model, version, SKU, or region is not available in that subscription.

In that case:

```text
Open Azure AI Foundry
Check which model deployment works in your region
Update the YAML values to match the supported model and version
Run the workflow again
```

---

### Function project path

If the YAML is inside your private AI processor repo and the files are in the root, keep:

```yaml
FUNCTION_PROJECT_PATH: "."
```

If the YAML is inside the team repo and your files are inside a folder, use:

```yaml
FUNCTION_PROJECT_PATH: "ai-recommendation-processor"
```

---

## 8. How to Run the Workflow

Go to GitHub:

```text
Repository
→ Actions
→ Provision AI Recommendation Processor Azure Resources
→ Run workflow
```

Choose:

```text
action = create
deploy_code = true
```

Then click:

```text
Run workflow
```

This creates the Azure resources and deploys the Function code.

---

## 9. How to Destroy the Resources

When the project/demo is finished and you want to stop charges:

```text
Repository
→ Actions
→ Provision AI Recommendation Processor Azure Resources
→ Run workflow
```

Choose:

```text
action = destroy
```

Then click:

```text
Run workflow
```

This deletes:

```text
rg-ai-processor-demo
```

and all resources inside it.

---

## 10. What Happens During Create

The workflow runs these main steps:

```text
1. GitHub checks out the repository.
2. GitHub logs in to Azure using AZURE_CREDENTIALS.
3. Azure resource group is created.
4. Azure Storage Account is created.
5. Blob containers are created:
   - analyzer-input
   - ai-output
6. Azure OpenAI resource is created.
7. Azure OpenAI deployment is created.
8. Azure Function App is created.
9. Function App settings are configured.
10. Function code is deployed if deploy_code=true.
11. Final resource details are printed in the workflow logs.
```

---

## 11. Function App Environment Variables Created by the Workflow

The workflow configures these Function App settings:

```text
STORAGE_CONNECTION_STRING
INPUT_CONTAINER=analyzer-input
INPUT_BLOB_NAME=analyzer-output.json
OUTPUT_CONTAINER=ai-output
LATEST_OUTPUT_BLOB_NAME=latest/ai_recommendations.json
HISTORY_OUTPUT_PREFIX=history
AI_MODE=azure-openai
OPENAI_BASE_URL=https://<openai-resource-name>.openai.azure.com/openai/v1/
OPENAI_API_KEY=<generated from Azure OpenAI resource>
AZURE_OPENAI_DEPLOYMENT=gpt-5
```

These settings are stored in the Azure Function App, not in the GitHub repo.

---

## 12. After Resources Are Created

The Function expects an input file at:

```text
analyzer-input/analyzer-output.json
```

If the file is not there, the Function cannot process recommendations.

Upload the analyzer output before testing the Function.

Example upload command:

```bash
RG="rg-ai-processor-demo"
STORAGE="aiprocilyas123"

CONNECTION_STRING=$(az storage account show-connection-string   --resource-group "$RG"   --name "$STORAGE"   --query connectionString   --output tsv)

az storage blob upload   --container-name analyzer-input   --name analyzer-output.json   --file path/to/analyzer-output.json   --connection-string "$CONNECTION_STRING"   --overwrite true
```

Replace:

```text
path/to/analyzer-output.json
```

with the actual file path.

---

## 13. How to Test the Function After Creation

Use this from terminal:

```bash
RG="rg-ai-processor-demo"
FUNCTION_APP="func-ai-processor-ilyas"

FUNCTION_URL=$(az functionapp function show   --resource-group "$RG"   --name "$FUNCTION_APP"   --function-name process   --query invokeUrlTemplate   --output tsv)

FUNCTION_KEY=$(az functionapp function keys list   --resource-group "$RG"   --name "$FUNCTION_APP"   --function-name process   --query default   --output tsv | tr -d '\r\n')

curl -i -X POST "${FUNCTION_URL}?code=${FUNCTION_KEY}"
```

Expected success:

```json
{
  "status": "success",
  "message": "AI recommendation JSON created successfully.",
  "aiMode": "azure-openai"
}
```

---

## 14. Output Location

After the Function runs, the latest output is stored at:

```text
ai-output/latest/ai_recommendations.json
```

History output is stored at:

```text
ai-output/history/
```

The dashboard should read:

```text
ai-output/latest/ai_recommendations.json
```

---

## 15. How This Helps in the Future

Instead of rebuilding everything manually in Azure Portal, the workflow can recreate the project resources.

Future usage:

```text
1. Run workflow with action=create.
2. Upload analyzer-output.json.
3. Test or run the Function.
4. Dashboard reads latest output.
5. When finished, run workflow with action=destroy.
```

This avoids leaving resources running for a long time.

---

## 16. Cost Control Notes

To reduce charges:

```text
Destroy resources when finished.
Do not leave Azure OpenAI resource running if not needed.
Do not leave storage accounts with unnecessary data.
Do not trigger the Function repeatedly because it calls Azure OpenAI.
Use workflow_dispatch/manual runs for AI processing.
```

For temporary demos, create resources only when needed and delete them afterward.

---

## 17. Troubleshooting

### Storage account name already exists

Change:

```yaml
STORAGE_ACCOUNT: aiprocilyas123
```

to a unique lowercase name.

---

### Azure OpenAI deployment fails

Possible reasons:

```text
model not available in region
model version not supported
quota unavailable
SKU not supported
subscription limitation
```

Fix:

```text
Deploy the model manually in Foundry first
Check the model name/version
Update the YAML values
Run workflow again
```

---

### Function URL not available in logs

This can happen if deployment has not finished yet.

Fix:

```text
Wait a few minutes
Open Azure Function App
Check Functions → process
Get Function URL
```

---

### Function returns error

Check:

```text
Azure Function logs
Function App environment variables
Blob input file exists
Azure OpenAI deployment exists
OPENAI_API_KEY is set
STORAGE_CONNECTION_STRING is set
```

---

### Run workflow button does not appear

Make sure the YAML file exists in the repository branch that GitHub Actions is reading from.

The workflow must include:

```yaml
on:
  workflow_dispatch:
```

---

## 18. Safe Delete Command Outside GitHub

If GitHub Actions is not available, the resource group can be deleted manually:

```bash
az group delete   --name rg-ai-processor-demo   --yes   --no-wait
```

This deletes all resources inside the resource group.

---

## 19. Final Summary

This workflow gives one-click resource management for the AI Recommendation Processor.

It can:

```text
create Azure infrastructure
configure the Function App
deploy code
prepare Azure OpenAI settings
delete everything when done
```

The most important benefit is cost control.

```text
Run create when needed.
Run destroy when finished.
```
