# Incident Tracker

A backend system for tracking server health and incidents, inspired by
enterprise ITSM tools (ServiceNow) I used daily in a cloud operations role.

## Live links

- **API Docs:** <https://incident-tracker-93cm.onrender.com/docs>
- **Dashboard (requires API key):** <https://incident-tracker-93cm.onrender.com/dashboard>

*Note: hosted on Render's free tier, so the first request after inactivity may take 30-60 seconds to wake up.*

## Why I built this

At Infosys, I manually monitored AWS infrastructure and logged incidents
in ServiceNow. This project automates that same workflow: it monitors
servers, auto-creates incidents when health checks fail, and tracks them
through resolution — the system I used to operate, now built by me.

## Features

- REST API (FastAPI) for managing servers, incidents, and incident logs
- PostgreSQL database (hosted on Neon) with relational schema
- Automated background health checks (APScheduler) that auto-create
  incidents on failure — no manual monitoring required
- API key authentication
- Simple dashboard for viewing live server/incident status
- Containerized with Docker for consistent, portable deployment
- CI/CD pipeline that builds the image and pushes it to Amazon ECR using GitHub OIDC (no stored AWS keys)
- Also deployed on AWS (EC2 with a private RDS database and Secrets Manager) using Terraform

## Tech stack

Python, FastAPI, SQLAlchemy, PostgreSQL, APScheduler, pytest, Docker, Kubernetes (kind), Helm, Prometheus, Grafana, GitHub Actions, Amazon ECR, Terraform, AWS (EC2, RDS, Secrets Manager), Jenkins, Argo CD (installed)

## Running locally

1. Clone the repo, create a virtual environment, `pip install -r requirements.txt`
2. Create a `.env` file with `DATABASE_URL` and `API_KEY`
3. `python create_tables.py`
4. `uvicorn app.main:app --reload`
5. Visit `/docs` for the API, `/dashboard` for the UI

## Running with Docker

1. `docker build -t incident-tracker .`
2. `docker run -p 8000:8000 --env-file .env incident-tracker`

## CI/CD

The workflow in `.github/workflows/ecr.yml` runs on GitHub Actions:

- **On every pull request and every push to `main`:** runs the pytest suite. The image build only starts if the tests pass.
- **On every pull request:** builds the Docker image, catching broken builds before merge.
- **On merge to `main`:** authenticates to AWS with GitHub OIDC, using a short-lived IAM role limited to a single ECR repository (no AWS keys stored in GitHub), then pushes the image tagged with the commit SHA and `latest`.

### Pull request: image build check

![Pull request build check](docs/ecr-pr-build.png)

### Merge to main: authenticate and push to ECR

The run is shown in two screenshots, because the steps didn't fit in one.

![GitHub Actions push to ECR, part 1](docs/ecr-push-actions.png)

![GitHub Actions push to ECR, part 2](docs/ecr-push-actions-1.png)

### Result: image in Amazon ECR

![Image in Amazon ECR](docs/ecr-image.png)

## Testing

The pytest suite (28 tests) runs against a throwaway SQLite database, so it never touches a real database, and it runs without starting the background scheduler.

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

What is covered:

- **Authentication:** a missing key is rejected, a wrong key returns 401, and every router requires the key.
- **Servers:** create, list, get, get a missing one (404), validation errors, and delete (which also removes its incidents and logs).
- **Incidents and logs:** create, severity default, unknown server (404), list, status update, delete, adding and reading log notes, and resolving an incident records resolved_at (reopening clears it).
- **Health-check logic:** with the simulated check patched to a fixed result, an unhealthy server gets an incident, severity follows the status, repeated checks create no duplicate, and a healthy server creates none.


## Deployment on AWS

The same image runs on an EC2 instance, connected to a private RDS PostgreSQL database, with credentials read from AWS Secrets Manager. The infrastructure is provisioned with reusable Terraform modules, dev and prod environments, and S3 remote state: [terraform-aws-vpc-ec2](https://github.com/mafzaldbd/terraform-aws-vpc-ec2)

The AWS deployment is created for testing and destroyed afterwards to avoid cost, so the always-on demo is the Render link above.

## Running on Kubernetes (local)

The app also runs on a local [kind](https://kind.sigs.k8s.io/) cluster using the manifests in `k8s/`: a Deployment with 2 replicas, a Service, readiness and liveness probes, resource requests and limits, and a Postgres Deployment. Credentials live in a Kubernetes Secret created at deploy time and are never committed.

```bash
kind create cluster --name sre-lab
docker build -t incident-tracker:local .
kind load docker-image incident-tracker:local --name sre-lab

PASS=$(openssl rand -hex 12)
kubectl create secret generic app-secrets \
  --from-literal=POSTGRES_PASSWORD="$PASS" \
  --from-literal=API_KEY="$(openssl rand -hex 16)" \
  --from-literal=DATABASE_URL="postgresql://incident:${PASS}@postgres:5432/incidents"

kubectl apply -f k8s/postgres.yaml
kubectl apply -f k8s/app.yaml
kubectl exec deploy/incident-tracker -- python create_tables.py
kubectl port-forward svc/incident-tracker 8080:80
```

![Pods, deployments and services](docs/k8s-resources.png)

![App running on the cluster](docs/k8s-app-running.png)

### What I tested

- **Scaling:** scaled the app from 2 to 4 replicas and back with `kubectl scale`.
- **Self-healing:** deleted the app pods and watched the Deployment recreate them.
- **Failed rollout and rollback:** rolled out a non-existent image. The new pod failed to start while the existing pods kept serving, and `kubectl rollout undo` restored the working version.
- **Dependency failure:** scaled Postgres to zero. The app pods stayed Ready and `/` still returned 200, but requests that needed the database failed.
- **Debugging:** used `kubectl get`, `describe`, `logs`, and `get events` to find causes.

### Notes

- The readiness probe only calls `/`, so a pod can report Ready while its database is down (I reproduced this by scaling Postgres to zero). A production setup would use a health endpoint that checks the database connection.
- In my environment the kind node could not resolve DNS, so the `postgres:16` image had to be loaded from the host instead of pulled by the cluster.
- This is a local learning setup, not a production cluster.

## Monitoring (Prometheus and Grafana, local)

The app exposes Prometheus metrics at `/metrics`: a request counter by method, route, and status, and a latency histogram. On the local kind cluster, Prometheus scrapes the app and Grafana shows a dashboard. The Helm values are in `k8s/monitoring/`.

```bash
helm install prometheus prometheus-community/prometheus -n monitoring -f k8s/monitoring/prometheus-values.yaml
helm install grafana grafana/grafana -n monitoring -f k8s/monitoring/grafana-values.yaml
```

Dashboard panels:

- Requests per second
- Requests by status code
- Error rate (percentage of 5xx responses)
- Latency, 95th percentile

An alert rule, `HighErrorRate`, fires when more than 5% of requests return 5xx errors for 30 seconds. In my test I stopped the database so requests failed with 500 errors, and the alert moved from inactive to pending. I did not keep the failure running long enough to see it reach firing.

![Prometheus targets](docs/prom-targets.png)

![Grafana dashboard](docs/grafana-dashboard.png)

![Alert inactive](docs/prom-alert-inactive.png)

![Alert pending](docs/prom-alert-pending.png)

Notes:

- Requests are labelled by route pattern (for example `/servers/{server_id}`), not the raw URL, to keep the number of label values small.
- The readiness probe stays green while the database is down, so the metrics caught a failure the probe missed.
- The Postgres pod has no persistent volume, so its tables are lost when the pod restarts. A real database needs persistent storage.
- In my environment the kind node could not resolve DNS, so the Prometheus and Grafana images were pulled on the host and loaded into the cluster.
- This is a local learning setup, not a production monitoring stack.

## Jenkins pipeline (local)

A `Jenkinsfile` defines a pipeline that runs in a local Jenkins container built from `jenkins/Dockerfile` (Jenkins LTS with Python, the Docker CLI, and the git, pipeline, and JUnit plugins). It has two stages: run the pytest suite and publish the JUnit results, then build the Docker image.

```bash
docker build -t jenkins-lab -f jenkins/Dockerfile jenkins/
docker run -d --name jenkins -p 8085:8080 -p 50000:50000 \
  --group-add "$(stat -c %g /var/run/docker.sock)" \
  -v /var/run/docker.sock:/var/run/docker.sock \
  jenkins-lab
```

![Jenkins stage view](docs/jenkins-stage-view.png)

Problems I solved along the way:

- The Jenkins container exited immediately because I had built the app image over the `jenkins-lab` tag. Building with `-f jenkins/Dockerfile jenkins/` fixed it.
- On Debian 13 the Docker client is in the `docker-cli` package, so `docker.io` alone did not provide the `docker` command.
- `pip install` timed out on the default 15 seconds, so I added `--timeout 60 --retries 10`.

The Docker socket is mounted into the container, which gives Jenkins control of the host's Docker. That is fine for a local lab, but not for production.

## GitOps with Argo CD (local, not synced)

Argo CD is installed on the local kind cluster, with an `Application` that points at the `k8s/` folder of this repository.

![Argo CD dashboard](docs/argocd-dashboard.png)

Syncing from GitHub did not work: the Application reported a `ComparisonError` because the cluster could not resolve or reach GitHub. I checked the CoreDNS logs, changed the forwarders, tested DNS from a temporary pod, and tested a raw TCP connection from the node. Everything failed, so the Codespace's kind cluster has no outbound network access. I deployed the manifests directly with `kubectl` instead. GitOps remains to be retried on a cluster with normal internet access.

## What I'd add next

- Real health checks (HTTP ping or an agent) instead of simulated data
- GitOps with Argo CD: installed on the local cluster, but syncing from GitHub was blocked because the Codespace's kind cluster has no outbound network access (DNS and TCP both failed). To be retried on a cluster with normal internet access.
- A persistent volume for the database on Kubernetes, so tables survive pod restarts
- A readiness probe that checks the database connection