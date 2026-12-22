# jenkins-k8s-devsecops-pipeline

Jenkins pipeline that builds a small FastAPI service, lints and scans the image, pushes it to Docker Hub and rolls it out to a local kind cluster. The Trivy scan is a hard gate: CRITICAL/HIGH findings fail the build before anything is pushed.

## Flow

```
git push -> Jenkins -> hadolint -> docker build -> trivy (gate) -> docker push -> kubectl apply + rollout status
                                                                                        |
                                                                          failed rollout -> rollout undo
```

Image tag is `<BUILD_NUMBER>-<short git sha>`. No `:latest` anywhere.

## Layout

```
app/        FastAPI app, Dockerfile (multi-stage), Dockerfile.naive (size baseline only)
k8s/        namespace, configmap, deployment, service, ingress, hpa
kind/       cluster config + bootstrap script (ingress-nginx, metrics-server)
Jenkinsfile
```

## Prerequisites

WSL Ubuntu, Docker, kind, kubectl, Jenkins running on the same machine (so it can reach the kind API on 127.0.0.1) with the `jenkins` user in the `docker` group.

Jenkins credentials:

| ID | Type | Used for |
|---|---|---|
| `dockerhub-creds` | Username with password (use an access token) | push |
| `kind-kubeconfig` | Secret file (`kind get kubeconfig --name devsecops`) | deploy |

Set `DOCKERHUB_USER` at the top of the Jenkinsfile.

## Run it

```bash
kind create cluster --config kind/kind-config.yaml
./kind/bootstrap.sh
```

Create a Pipeline job (Pipeline script from SCM, this repo, `main`), build it, then:

```bash
kubectl -n devsecops get pods,hpa,ingress
curl localhost:8080/
curl localhost:8080/health
```

Local build without Jenkins:

```bash
docker build -t devsecops-api:local app/
kind load docker-image devsecops-api:local --name devsecops
sed "s|IMAGE_PLACEHOLDER|devsecops-api:local|" k8s/deployment.yaml | kubectl apply -f -
```

## Image size

```bash
docker build -f app/Dockerfile.naive -t api:naive app/
docker build -t api:hardened app/
docker images | grep -E 'api\s+(naive|hardened)'
```

| image | size |
|---|---|
| naive (python:3.12.8, root, single stage) | `<paste>` |
| hardened (slim, multi-stage, non-root) | `<paste>` |

## Trivy

```bash
trivy image --severity CRITICAL,HIGH --ignore-unfixed api:hardened
```

```
<paste summary>
```

Gate is `--exit-code 1 --severity CRITICAL,HIGH --ignore-unfixed`. Unfixed CVEs are skipped on purpose, otherwise the build is red for things nobody can patch yet.

## Cluster state

```
<paste: kubectl -n devsecops get pods,hpa,ingress>
```

## Failure drill

Scan gate: change `FROM` in `app/Dockerfile` to an old tag (e.g. `python:3.8-slim`), push, build fails at "Trivy scan", nothing reaches Docker Hub.

Bad rollout:

```bash
kubectl -n devsecops set image deploy/devsecops-api api=docker.io/library/nginx:does-not-exist
kubectl -n devsecops rollout status deploy/devsecops-api --timeout=60s
kubectl -n devsecops rollout undo deploy/devsecops-api
kubectl -n devsecops get pods
```

`maxUnavailable: 0` keeps the old pods serving while the new ones sit in ImagePullBackOff.

## Known limitations

- Kind nodes pull from Docker Hub anonymously, so the repo must be public (or add an imagePullSecret).
- Jenkins must run on the host. A containerized Jenkins can't reach 127.0.0.1 for the API server without extra kubeconfig/network work.
- metrics-server runs with `--kubelet-insecure-tls`. Local only.
- Debian slim still carries unfixed OS CVEs, hidden by `--ignore-unfixed`.
- No image signing or SBOM.
- Ingress is reachable on `localhost:8080` only because of the kind `extraPortMappings`.

## Troubleshooting

- HPA shows `<unknown>`: metrics-server isn't ready yet, `kubectl -n kube-system get pods`.
- Pod rejected on create: namespace enforces `restricted` Pod Security, check the event with `kubectl -n devsecops describe rs`.
- `permission denied` on the docker socket in Jenkins: `sudo usermod -aG docker jenkins && sudo systemctl restart jenkins`.
