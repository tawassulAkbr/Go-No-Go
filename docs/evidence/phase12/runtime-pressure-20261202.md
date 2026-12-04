# Local runtime pressure: 2 December 2026

The test workstation exposed 7.73 GiB RAM and had 0.82 GiB free after the full Validate run. `docker stats --no-stream` measured the k3d server container at 3.858 GiB of its 5.789 GiB limit; Jenkins was 130 MiB. During model scoring, `kubectl top pod` measured KB near 1.9 GiB and scorer near 1.4 GiB. Ollama log lines for the run showed model calls lasting about 80–118 seconds.

The deployed application had 14 Ready Deployments and three Ready StatefulSets earlier in the session. Under concurrent scoring and ingestion, Kubernetes API requests later failed twice with `net/http: TLS handshake timeout`. These measurements are point samples, not the brief's required controlled ten-minute load test. They explain why acceptance checks should be run one at a time on this machine and why a larger cluster or lower concurrency is needed for repeatable load measurements.

Recheck commands:

```powershell
docker stats --no-stream --format '{{.Name}} {{.MemUsage}} {{.CPUPerc}}'
kubectl top pod -n idea-validator
kubectl get deployments,statefulsets -n idea-validator
```
