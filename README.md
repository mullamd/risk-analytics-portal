# Risk Analytics Portal

A Streamlit portal for risk analytics, deployed to Amazon EKS with Helm. It shows every fraud decision, why it was made, and the AI agent's investigation reports.

**[Project 1: Payment Fraud Detection, the whole project in diagrams](PROJECT-1-Payment-Fraud-Detection.md)**

![The portal: 1,000 payments, 922 approved, 43 to review and 35 blocked, with the riskiest payments first](docs/images/portal-overview.png)

## The project in one picture

```mermaid
flowchart LR
  PAY["Card payment<br/>(made-up data)"] --> K["Kafka<br/>carries payments"]
  K --> SC["Fraud scoring<br/>Lambda, 5 rules"]
  SC --> DEC[("Decisions<br/>DynamoDB, S3")]
  DEC --> POR["Portal<br/>web page on EKS"]
  DEC --> AG["AI agent<br/>explains why<br/>Claude on Bedrock"]
  AG --> POR
  POR --> PER["Analyst<br/>a person decides"]

  classDef mine fill:#d5ecea,stroke:#0d7a73,stroke-width:3px,color:#16232a
  classDef built fill:#ffffff,stroke:#0d7a73,color:#16232a
  classDef person fill:#f1efe8,stroke:#5f5e5a,color:#2c2c2a
  class POR mine
  class K,SC,DEC,AG built
  class PAY,PER person
```

Bold green: this repository. Thin green: the fraud team.

### How it works

1. **A payment arrives** in Kafka, a message line that never loses its place.
2. **Five rules score it** in a Lambda: APPROVE, REVIEW or BLOCK, with the reasons.
3. **The decision is saved** in DynamoDB (fast lookups) and S3 (history, SQL with Athena).
4. **An AI agent investigates** REVIEW and BLOCK payments when someone starts it, and writes a short report with its evidence.
5. **An analyst reads it** in the portal, riskiest payments first. The agent recommends; a person always decides.

**Proven on AWS:** 1,000 payments scored end to end in about a minute, 0 errors: **922 approved, 43 to review, 35 blocked**. The portal then read them from a private EKS cluster with a read-only role. Kafka, the Lambdas and EKS run only during a demo, so the platform costs about $1 a month when idle.

## Three payments, three decisions

All data is synthetic: the cards, shops and payments are made up by a simulator.

### Approved: no report needed

The payment looks normal, or only one small signal fired. It passes, and no AI is used, which saves money.

![Approved payments with a low risk score](docs/images/portal-approved.png)

### Review: the $4.49 payment

It looks harmless. The agent saw that it was the start of a **card-testing attack**: a thief tries a stolen card with tiny amounts first. A new device appeared, and six more small payments followed in four minutes.

![AI report for a $4.49 payment in review: likely fraud](docs/images/report-review.png)

### Blocked: India to Russia in 25 minutes

The same card was used in India and, 25 minutes later, in Russia, with a new device and 6 times the usual amount.

![AI report for a blocked $505.83 payment: likely fraud](docs/images/report-blocked.png)

Every finding names where it was found, so the analyst can check it. The portal shows reports as plain text: a report can repeat a merchant name that a stranger wrote, so nothing in it may become a link or code.

## How the portal runs

```mermaid
flowchart LR
  DEV["Push or button<br/>in GitLab"] --> RUN["GitLab runner<br/>(pipeline jobs)"]
  RUN -->|"OIDC, no keys"| CFN["CloudFormation<br/>cluster, node, access"]
  RUN -->|"helm upgrade"| POD
  CFN --> EKS
  subgraph EKS["EKS cluster, on demand"]
    POD["Portal pod<br/>namespace portal"]
  end
  ECR["ECR image"] --> POD
  POD -->|"Pod Identity, read only"| DDB[("DynamoDB<br/>decisions, profiles")]
  ME["Browser on the laptop"] -->|"kubectl port-forward"| POD

  classDef ondemand fill:#fff4e5,stroke:#b26b00,color:#4a2c00
  classDef always fill:#eeedfe,stroke:#534ab7,color:#26215c
  class CFN,POD ondemand
  class ECR,DDB always
```

Orange: created only for a demo. Purple: always there.

## Use cases

| Use case | Status | Backend |
|---|---|---|
| Payment fraud | Working: decisions, reasons, AI investigation reports and card history | [`payment-fraud-platform`](https://gitlab.com/cloud-engineering-lab1/payment-fraud-platform) |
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
| `app/portal/summary.py` | Pure pandas: totals, rule counts, payments by decision (riskiest first), decisions per 10 seconds, the AI reports as safe text |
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

## Install the portal in the cluster (Helm)

`helm/portal/` tells Kubernetes how to run the image: one pod, its identity (`portal-reader`, read only on the fraud tables) and a private address inside the cluster. Nothing is open to the internet.

| Protection | How |
|---|---|
| Not root, can't gain more rights | User 10001, no privilege escalation, all Linux capabilities dropped |
| Can't change its own files | Read-only file system; only `/tmp` is writable |
| Broken pod is noticed | Health checks on `/_stcore/health`; the job fails and puts the previous version back |
| No account numbers in Git | The job reads the image address and table names from SSM |

With the cluster on, run the manual job `deploy:portal-app:dev`. It installs the newest image in ECR. Then open the portal from your laptop (needs `kubectl` 1.36 or newer and your own AWS sign-in):

```powershell
aws eks update-kubeconfig --name pfp-dev-portal-eks --region us-east-1
kubectl port-forward -n portal service/portal 8501:80
```

Open http://localhost:8501 and keep the second command running. Stop it with Ctrl+C.

## Turn the EKS cluster on and off

The cluster exists only during a demo.

| | Steps |
|---|---|
| **On** | 1. In `cloudformation-infra`, set `EnableInterfaceEndpoints` to `"true"` in `environments/dev/network.json` and merge. 2. Here, run the manual job `deploy:portal-eks:dev` (15 to 20 minutes). 3. Run `deploy:portal-app:dev` to install the portal. |
| **Off** | 1. Run the manual job `destroy:portal-eks:dev` (the portal goes with it). 2. In `cloudformation-infra`, set the value back to `"false"` and merge, then run a new pipeline on `main` with `ALLOW_DESTRUCTIVE_CHANGES` = `true`. |

Destroy the cluster **before** turning the endpoints off: the node needs them. Only this pipeline and one person may change anything, and only in the `portal` namespace. That person can also look at the rest of the cluster (no secrets), so the EKS console works; nobody is cluster admin.
