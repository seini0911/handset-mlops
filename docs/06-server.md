# 6. Running it on a server

Kubernetes is the target platform; the manifests were tested on a temporary cluster. A permanent cluster is too much
for one small API on a shared server, so there the **same tested image** runs with Docker Compose.

```
internet ── HTTPS ──► Caddy ──► API  (no route to the internet)
                                 ▲
        SSH tunnel ──► Grafana ──► Prometheus
```

## Being a good neighbour
Other projects run on the same machine, so this one is limited:

| Resource | Limit |
|---|---|
| Memory | 1.8 GB for the four services together |
| Logs | 30 MB per service |
| Stored metrics | 15 days or about 500 MB, whichever comes first |
| Disk | `deploy.sh` refuses to start with less than 15 GB free |
| Builds | None on the server; it only downloads the image CI tested |

## First installation
```bash
git clone https://github.com/seini0911/handset-mlops.git /opt/handset-mlops
cd /opt/handset-mlops
cp deploy/.env.example deploy/.env && chmod 600 deploy/.env   # then fill it in
bash deploy/deploy.sh ghcr.io/seini0911/handset-mlops/api:TAG
```
`TAG` is the first 12 characters of the commit. The CI run summary shows the full name. `CERT_DIR` must hold
`SITE_HOST.crt` and `SITE_HOST.key`.

### Without a registry
If CI has not published an image, build it from a clean clone, scan it, and copy it over:
```bash
docker save handset-api:TAG | gzip > handset-api.tar.gz
scp handset-api.tar.gz root@SERVER:/opt/handset-mlops/
ssh root@SERVER "gunzip -c /opt/handset-mlops/handset-api.tar.gz | docker load"
```
Then run `deploy.sh handset-api:TAG` and delete the archive.

## Release and roll back
```bash
git pull && bash deploy/deploy.sh ghcr.io/seini0911/handset-mlops/api:NEW_TAG
bash deploy/deploy.sh "$(cat deploy/.previous-image)"          # go back
```
The script waits for health, then checks three things: a request without a key is refused, `/metrics` is not public,
and a real request gets a score. If a check fails, it restores the previous image.

## See the dashboards
Grafana and Prometheus are not public. From your computer:
```bash
ssh -L 13002:127.0.0.1:13002 -L 19091:127.0.0.1:19091 root@SERVER
```
Then open http://127.0.0.1:13002 (user `admin`, password in `deploy/.env`).

## Not included
MLflow is not on the server because it has no login here. Delivery to the server is started by hand: automating it
would mean giving GitHub a key to a machine that other projects share.
