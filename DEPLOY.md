# Deploy the Data Analyst AI Agent

The app is a Dockerized FastAPI service. Railway is the recommended low-cost option because its Free plan provides a stable `*.up.railway.app` address, a persistent volume, and $1 of monthly resource usage at no subscription charge. The service sleeps after 5–10 minutes idle and wakes on the next request. If the $1 monthly credit is consumed, Railway suspends the service until the next billing cycle. The Free plan currently allows one 0.5 GB volume, so keep uploaded datasets within that size.

## Railway Free deployment

1. Create a Railway account and a private GitHub repository for this app. Upload the project source only; `.gitignore` and `.dockerignore` exclude `.env`, `.venv`, and local `data/` files.
2. In Railway, create a project from the private GitHub repository and deploy the service. `railway.json` selects the Dockerfile and `/api/health` health check.
3. In the service's **Variables** settings, set:
   - `APP_ENV=production`
   - `APP_DATA_DIR=/data`
   - `APP_PASSWORD` to a unique random password of at least 16 characters
   - `MAX_UPLOAD_MB=25`
   - `MAX_QUERY_SECONDS=20`
   - Optionally, `OPENAI_API_KEY` for model-powered answers; demo analysis works without it.
4. Add a volume to the service and mount it at `/data`. The Free plan allows up to 0.5 GB; uploaded datasets are stored there.
5. Under **Settings → Networking**, generate a Railway domain. This `*.up.railway.app` address remains the public address for the service unless you delete/regenerate it.
6. Wait for the deployment health check to pass, open the generated URL, and sign in with username `analyst` and your `APP_PASSWORD`.

Railway Free does not require a payment card. Its included $1 resource credit is a monthly ceiling for the free service; if it is exhausted, the app goes offline until the next cycle. Because it sleeps when idle, the first request after a quiet period can take longer to respond. Back up important datasets separately before deleting the service or volume.

## Railway Hobby alternative

Railway Hobby costs $5/month and includes $5 of resource usage. It keeps services always on and permits a larger volume. If you choose it, configure a **Compute Usage hard limit** in the workspace Usage settings; reaching that threshold shuts down workloads for the remainder of the billing cycle. Volume storage, CPU, memory, and egress count toward usage. A hard limit can interrupt the app, and billing terms/taxes may vary. See Railway's current [plans](https://docs.railway.com/pricing/plans) and [cost controls](https://docs.railway.com/pricing/cost-control).

## Render alternative

`render.yaml` is retained for Render. It provisions a paid single-instance service and a 1 GB persistent disk. Render does not offer the same hard ceiling for all usage, so it is unsuitable if you need a strict maximum bill. See [Render pricing](https://render.com/pricing) and [outbound bandwidth](https://render.com/docs/outbound-bandwidth) before creating it.

## Data and privacy

- Anyone with the shared password can view, upload, and delete the same datasets. This is a small private demo setup, not per-user access control.
- If an OpenAI key is configured, questions, column names, and bounded query results are sent to OpenAI. Raw uploaded files stay on the mounted app volume.
- Export or back up important datasets before deleting the hosting service or its volume.

## Local container smoke check

```bash
docker build -t data-analyst-ai-agent .
docker run --rm -p 8000:10000 -e APP_ENV=development -e APP_DATA_DIR=/tmp/data data-analyst-ai-agent
```

Then visit `http://127.0.0.1:8000`. The development environment disables the production password requirement.
