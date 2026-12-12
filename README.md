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

From [`cloudformation-infra`](https://gitlab.com/cloud-engineering-lab1/cloudformation-infra), the platform repository, it uses the shared network, its own pipeline roles, the permissions boundary and the shared CI templates. EKS lives here because the portal is the only workload on Kubernetes; it would move to the platform repository if another team needed it.

**[Project overview (diagrams)](https://gitlab.com/cloud-engineering-lab1/payment-fraud-platform/-/blob/main/docs/OVERVIEW.md)** · [Infrastructure overview](https://gitlab.com/cloud-engineering-lab1/cloudformation-infra/-/blob/main/docs/OVERVIEW.md)

All data is synthetic. No real customer or card data is used.
