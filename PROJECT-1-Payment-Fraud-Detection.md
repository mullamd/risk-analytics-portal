# Project 1: Payment Fraud Detection

A real-time system on AWS that finds suspicious card payments. It checks each payment with five rules, decides to approve, review or block it, and uses an AI agent to explain the risky ones.

## The whole project

Follow one payment through the numbers, from 1 to 7. A person always makes the final choice.

![The whole project: payments go through Kafka to the scoring Lambda, decisions are saved in DynamoDB and S3, an AI agent explains the risky ones, and an analyst reads them in the portal](docs/images/project-1/01-whole-project.png)

### The three repositories together

Repo 1 is the base, repo 2 does the work, and repo 3 shows the result.

![Repo 1 is the foundation, repo 2 is the fraud system, and repo 3 is the portal](docs/images/project-1/02-three-repositories.png)

| Repository | What it does |
|---|---|
| 1. [cloudformation-infra](https://gitlab.com/cloud-engineering-lab1/cloudformation-infra) | The network, safe access and the shared pipeline |
| 2. [payment-fraud-platform](https://gitlab.com/cloud-engineering-lab1/payment-fraud-platform) | Checks each payment, saves the decision and explains it with AI |
| 3. [risk-analytics-portal](https://gitlab.com/cloud-engineering-lab1/risk-analytics-portal) | Shows the results to a person |

---

<div align="center">

# Repo 1: the foundation

`cloudformation-infra` builds the network, the sign-in, and the shared pipeline.

**[gitlab.com/cloud-engineering-lab1/cloudformation-infra](https://gitlab.com/cloud-engineering-lab1/cloudformation-infra)**

</div>

### How the three repositories connect

Repo 1 gives the other two a shared pipeline, safe sign-in roles, and a network. Repos 2 and 3 use a fixed version of the pipeline, and read the network names from AWS Parameter Store.

![How the three repositories connect](docs/images/project-1/03-connect.png)

Top: what the platform owns. Middle: how it is handed over. Bottom: who uses it.

### The CloudFormation template

A template is like a recipe: it describes what to build, and AWS builds it. The network template has four main parts.

![The CloudFormation template](docs/images/project-1/04-cft.png)

Values go in at the top, AWS builds the resources, and the results come out at the end.

### One template, many environments

We use the same template for dev, preprod and prod. Only the values change, like the network address.

![One template, many environments](docs/images/project-1/05-environments.png)

Same plan, different values, separate networks. \*Zones for the paid endpoints; every environment has subnets in two zones.

### The foundation pipeline

After a merge, the pipeline checks the template and deploys it to dev. The next environments need a person to approve.

![The foundation pipeline](docs/images/project-1/06-pipeline-repo-1.png)

dev is automatic. preprod and prod each wait for a person. A change that would delete or replace something stops first.

### Sign-in without a password (OIDC)

It works like a hotel. You show your ID, and the desk gives you a key card that stops working later. No permanent AWS key is stored in GitLab.

![Sign-in without a password (OIDC)](docs/images/project-1/07-oidc.png)

GitLab proves who it is, and AWS gives a temporary key.

### Roles and the permissions boundary

Each team has its own roles in AWS. One role starts the deployment, and another role builds the resources. A permissions boundary limits every role that is created later.

![Roles and the permissions boundary](docs/images/project-1/08-roles.png)

The boundary is the fence: no app role can ever do more than it allows.

### The network (VPC)

The VPC is our own private network in AWS. It has public and private subnets.

![The network (VPC)](docs/images/project-1/09-vpc.png)

The public rooms have a road to the internet. The private rooms have only private doors to AWS services.

### VPC endpoints

An endpoint is a private door from our network to an AWS service, so the traffic doesn't use the internet. Gateway endpoints are free. Interface endpoints cost money, so we turn them on only when we need them.

![VPC endpoints](docs/images/project-1/10-endpoints.png)

Gateway is a sign in the route table. Interface is a door in the subnet, with a guard.

### Security groups and ports

A security group decides who can connect, and on which port.

![Security groups and ports](docs/images/project-1/11-security-groups.png)

A security group is a guard with a guest list. The list names other security groups, not IP addresses.

### One payment, end to end

How a payment moves through the private network, from the simulator to the saved decision.

![One payment, end to end](docs/images/project-1/12-payment.png)

This path needs only the two free endpoints.

---

<div align="center">

# Repo 2: the fraud system

`payment-fraud-platform` checks each payment, saves the decision, and explains it with AI.

**[gitlab.com/cloud-engineering-lab1/payment-fraud-platform](https://gitlab.com/cloud-engineering-lab1/payment-fraud-platform)**

</div>

### From a payment to a decision

Repo 2 finds suspicious payments and explains why they look risky.

![From a payment to a decision](docs/images/project-1/13-payment-to-decision.png)

Follow one payment from top to bottom. A person always makes the final decision.

### The five fraud rules

It works like a doctor: one small symptom is fine, but several together are a reason to look closer.

![The five fraud rules](docs/images/project-1/14-rules.png)

Each rule that finds something strange adds points. The total gives the decision.

### Kafka and the scoring Lambda

Kafka is the **waiting line**, and the Lambda is the **cashier**.

![Kafka and the scoring Lambda](docs/images/project-1/15-kafka.png)

The same card always goes to the same partition, so its payments stay in order.

### DynamoDB, S3 and Athena

Each decision is saved in two places, because each place does a different job.

![DynamoDB, S3 and Athena](docs/images/project-1/16-storage.png)

DynamoDB is the front desk computer. S3 is the archive room.

### The AI agent

The rules say "this looks risky". The agent explains **what probably happened**.

![The AI agent](docs/images/project-1/17-agent.png)

Claude is the detective. Our code brings the facts and checks the report.

### Claude, Bedrock and Lambda together

**Claude thinks. Bedrock connects. Lambda brings the facts.**

![Claude, Bedrock and Lambda together](docs/images/project-1/18-agent-roles.png)

There is no arrow between Claude and DynamoDB. Everything goes through our Lambda.

### How we keep the AI safe

The AI has several safety layers, one after the other.

![How we keep the AI safe](docs/images/project-1/19-agent-safety.png)

If one layer fails, the next one still helps.

### The fraud system pipeline

Repo 2 also builds its own code, so its pipeline tests the code, packs it in a Docker image, and tries the image before it is used.

![The fraud system pipeline](docs/images/project-1/20-pipeline-repo-2.png)

One image runs as three Lambdas. Only the starting command is different.

---

<div align="center">

# Repo 3: the portal

`risk-analytics-portal` shows the result to a person.

**[gitlab.com/cloud-engineering-lab1/risk-analytics-portal](https://gitlab.com/cloud-engineering-lab1/risk-analytics-portal)**

</div>

### What the portal does

The portal is the place where people see the result.

![What the portal does](docs/images/project-1/21-what-the-portal-does.png)

The portal only reads the fraud team's data. It can never change a decision.

### How the portal reads the data

In repo 3, the file `app/portal/store.py` has only read functions.

![How the portal reads the data](docs/images/project-1/22-data.png)

The whole table is read only for the totals. For one card, the portal goes directly to that card.

### The page the analyst sees

The analyst opens one page in the browser. It's made with Streamlit, a Python tool for web pages.

![The page the analyst sees](docs/images/project-1/23-page.png)

The page starts with the big picture and goes down to one single card.

### The Docker image and ECR

An image is a packed lunch box: Python, the libraries and our code. The container is the same box, opened and in use. ECR is the fridge, a private **registry** for images.

![The Docker image and ECR](docs/images/project-1/24-docker.png)

Build, test, then push. Only a tested image reaches ECR.

### EKS: where the portal runs

Kubernetes runs containers and keeps them running. EKS is Kubernetes where AWS manages the difficult part.

![EKS: where the portal runs](docs/images/project-1/25-eks.png)

AWS manages the control plane. Our portal is one pod on one private server.

### How Helm deploys to EKS

Helm installs the portal on EKS with one command.

![How Helm deploys to EKS](docs/images/project-1/26-helm.png)

Helm sends the order, EKS does the work, and Helm waits until the portal is healthy.

### Security

The portal has several locks. Each one protects the data in a different way.

![Security](docs/images/project-1/27-security.png)

If one lock breaks, the next one still protects the data.

### The portal pipeline and the demo

The pipeline tests the code, builds the image, and deploys the portal.

![The portal pipeline and the demo](docs/images/project-1/28-pipeline-repo-3.png)

Checking and building are automatic. The expensive cluster starts only when you click.

---

<div align="center">

# The real system

These pictures come from the project running on AWS on December 29, 2026.

The payments are made up. Account numbers and resource IDs were removed.

</div>

<div align="center">

## Repo 1: the foundation

**[gitlab.com/cloud-engineering-lab1/cloudformation-infra](https://gitlab.com/cloud-engineering-lab1/cloudformation-infra)**

</div>

### The CloudFormation stacks

Each part of the project is a CloudFormation stack.

![The CloudFormation stacks, real screenshot](docs/images/project-1/29-real-stacks.png)

Eight stacks in dev. The pipelines created every one of them from code.

### The foundation pipeline

GitLab checks the template, then deploys the network.

![The foundation pipeline, real screenshot](docs/images/project-1/30-real-pipeline-repo-1.png)

Only dev is deployed. The preprod and prod jobs wait for a person.

### The network

AWS draws this map of the network: 4 subnets in 2 zones.

![The network, real screenshot](docs/images/project-1/31-real-vpc-map.png)

AWS says it on the right: "0 private subnets route to the Internet".

### The endpoints

The private network reaches AWS services through endpoints.

![The endpoints, real screenshot](docs/images/project-1/32-real-endpoints.png)

2 gateway endpoints are free. 13 interface endpoints are turned on only for a demo.

### Parameter Store

This is how the three repositories share names and IDs.

![Parameter Store, real screenshot](docs/images/project-1/33-real-parameters.png)

Repo 1 and repo 2 save the values here. Nobody copies an ID by hand.

<div align="center">

## Repo 2: the fraud system

**[gitlab.com/cloud-engineering-lab1/payment-fraud-platform](https://gitlab.com/cloud-engineering-lab1/payment-fraud-platform)**

</div>

### The fraud system pipeline

One pipeline tests the code, deploys it, and runs the demo.

![The fraud system pipeline, real screenshot](docs/images/project-1/34-real-pipeline-repo-2.png)

The two demo jobs send 1,000 payments and start the AI agent.

### The scoring image in ECR

The pipeline builds one image for the fraud code and saves it in ECR.

![The scoring image in ECR, real screenshot](docs/images/project-1/35-real-ecr-scoring.png)

Each tag is a Git commit, so we always know which code is running.

### Kafka

The simulator writes payments to Kafka, and the scoring Lambda reads them.

![Kafka, real screenshot](docs/images/project-1/36-real-kafka.png)

The two charts show the payments going in and coming out.

### Live decisions

Each line is one payment, with its decision, its score and the rules it broke.

![Live decisions, real screenshot](docs/images/project-1/37-real-live-feed.png)

1,000 payments: 922 approved, 43 to review and 35 blocked.

### The live dashboard

CloudWatch counts the same decisions and watches the system.

![The live dashboard, real screenshot](docs/images/project-1/38-real-dashboard.png)

The Kafka lag goes up when payments arrive, then back to 0. Nothing is left waiting.

### One blocked payment

DynamoDB finds one payment by its ID.

![One blocked payment, real screenshot](docs/images/project-1/39-real-dynamodb-payment.png)

$505.83 from Russia, 25 minutes after a payment in India. The decision is BLOCK.

### The saved payments

Every decision is saved, not only the blocked ones.

![The saved payments, real screenshot](docs/images/project-1/40-real-dynamodb-list.png)

The table keeps the payments from three demo runs.

### Questions in SQL

Athena reads the history in S3 with normal SQL.

![Questions in SQL, real screenshot](docs/images/project-1/41-real-athena.png)

The same numbers again: 922, 43 and 35.

<div align="center">

## Repo 3: the portal

**[gitlab.com/cloud-engineering-lab1/risk-analytics-portal](https://gitlab.com/cloud-engineering-lab1/risk-analytics-portal)**

</div>

### The portal pipeline

This pipeline tests the portal, creates EKS, and installs the portal on it.

![The portal pipeline, real screenshot](docs/images/project-1/42-real-pipeline-repo-3.png)

All the checks are green before anything is deployed.

### The portal image in ECR

The portal has its own image, separate from the fraud code.

![The portal image in ECR, real screenshot](docs/images/project-1/43-real-ecr-portal.png)

EKS takes the newest image from here.

### The EKS cluster

AWS manages the control plane of the cluster.

![The EKS cluster, real screenshot](docs/images/project-1/44-real-eks-cluster.png)

The cluster is active and has no health problems.

### The pods

Six pods run on one private server.

![The pods, real screenshot](docs/images/project-1/45-real-eks-pods.png)

The last one is our portal. The other five help the cluster to work.

### The totals and the riskiest payments

This is the first thing the analyst sees.

![The totals and the riskiest payments, real screenshot](docs/images/project-1/46-real-portal-totals.png)

3,000 payments from three demo runs, with the riskiest first.

### Why payments were stopped

The charts show which rules find the most, and how fast payments arrive.

![Why payments were stopped, real screenshot](docs/images/project-1/47-real-portal-charts.png)

A new device is the most common reason.

### The AI report

The AI agent explains one blocked payment in plain English.

![The AI report, real screenshot](docs/images/project-1/48-real-ai-report.png)

The rules made the decision. The AI only explains it, and a person makes the final choice.

### The card history

The analyst can look up a card and see all its payments.

![The card history, real screenshot](docs/images/project-1/49-real-card-history.png)

Nine normal payments in India, then one in Russia that was blocked.
