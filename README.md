# Risk Analytics Portal

A Streamlit portal for bank risk analytics, deployed to Amazon EKS with Helm.

| Use case | Status | Backend |
|---|---|---|
| Payment fraud | In progress | [`payment-fraud-platform`](https://gitlab.com/cloud-engineering-lab1/payment-fraud-platform) |
| AML monitoring | Planned | |
| Credit risk | Planned | |

Infrastructure (EKS, ECR, IAM) is provided by [`cloudformation-infra`](https://gitlab.com/cloud-engineering-lab1/cloudformation-infra).

All data is synthetic. No real customer or card data is used.
