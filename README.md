# Risk Analytics Portal

A Streamlit portal for bank risk analytics, deployed to Amazon EKS with Helm.

| Use case | Status | Backend |
|---|---|---|
| Payment fraud | In progress | [`payment-fraud-platform`](https://gitlab.com/cloud-engineering-lab1/payment-fraud-platform) |
| AML monitoring | Planned | |
| Credit risk | Planned | |

## Ownership

The portal team **owns its infrastructure** in this repository's `infra/` folder: its ECR repository and the portal pod role (`portal-base`), and the **EKS cluster and node group** (created on demand to save cost). The pod role can only **read** the fraud team's decisions and profiles, and only the portal's own pod (namespace `portal`, service account `portal-reader`) can use it. There is no portal KMS key: the portal stores no data of its own. The pipeline deploys those stacks, builds the image and runs `helm upgrade`.

| Stack | What | Cost |
|---|---|---|
| `pfp-<env>-portal-base` | ECR repository `pfp-<env>-portal-app`, read-only pod role `pfp-<env>-portal-reader-role` | About $0, always on |
| `pfp-dev-portal-eks` | EKS cluster: one private worker node, add-ons, access to the `portal` namespace only | About $0.28 per hour **while on** (includes the network's interface endpoints); $0 when destroyed |

From [`cloudformation-infra`](https://gitlab.com/cloud-engineering-lab1/cloudformation-infra), the platform repository, it uses the shared network, its own pipeline roles, the permissions boundary and the shared CI templates. EKS lives here because the portal is the only workload on Kubernetes; it would move to the platform repository if another team needed it.

**[Project overview (diagrams)](https://gitlab.com/cloud-engineering-lab1/payment-fraud-platform/-/blob/main/docs/OVERVIEW.md)** · [Infrastructure overview](https://gitlab.com/cloud-engineering-lab1/cloudformation-infra/-/blob/main/docs/OVERVIEW.md)

All data is synthetic. No real customer or card data is used.

## Run the portal on your laptop

Reads the real dev fraud tables with your own AWS profile (read only). Use the project's virtual environment:

```powershell
python -m venv .venv; .venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DECISIONS_TABLE="pfp-dev-fraud-decisions"; $env:PROFILES_TABLE="pfp-dev-fraud-profiles"; $env:AWS_REGION="us-east-1"
.venv\Scripts\python.exe -m streamlit run app/streamlit_app.py --server.address localhost
```

Then open http://localhost:8501 (`--server.address localhost`: only this computer can open it, not the rest of your network). Stop it with Ctrl+C. Tests: `.venv\Scripts\python.exe -m pytest`.

| Code | What |
|---|---|
| `app/portal/store.py` | Reads DynamoDB: all decisions (paged scan, capped), one card's history (`card-decided` index), one card's profile |
| `app/portal/summary.py` | Pure pandas: totals, rule counts, payments by decision (riskiest first), decisions per 10 seconds |
| `app/streamlit_app.py` | The page (data cached 60 seconds) |

## Container image

`app/Dockerfile` packs the page and its libraries into one image. It runs as a normal user (10001, not root) on port 8501. `.dockerignore` is an allow-list, so tests, `.venv` and git history never go in.

| Pipeline job | When | What |
|---|---|---|
| `build:portal-image` | Merge request | Builds the image, then checks that it starts, isn't root, and draws the page. No AWS access. |
| `build:portal-image:dev` | `main` | The same, then pushes to ECR `pfp-dev-portal-app`, tagged with the commit SHA |

Both run only when `app/` or `.dockerignore` changes. Build it yourself (Docker Desktop must be running):

```powershell
docker build -f app/Dockerfile -t portal .
```

## Turn the EKS cluster on and off

The cluster exists only during a demo.

| | Steps |
|---|---|
| **On** | 1. In `cloudformation-infra`, set `EnableInterfaceEndpoints` to `"true"` in `environments/dev/network.json` and merge. 2. Here, run the manual job `deploy:portal-eks:dev` (15 to 20 minutes). |
| **Off** | 1. Run the manual job `destroy:portal-eks:dev`. 2. In `cloudformation-infra`, set the value back to `"false"` and merge, then run a new pipeline on `main` with `ALLOW_DESTRUCTIVE_CHANGES` = `true`. |

Destroy the cluster **before** turning the endpoints off: the node needs them. Kubernetes access is limited to the `portal` namespace, for this pipeline and one person; nobody is cluster admin.
