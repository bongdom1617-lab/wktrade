# WKTrade recovery copy

The application is from the linked GitHub repository, commit b038948. It keeps both the Next.js website and FastAPI XAUUSD feed. It does not place trades. Original Vercel account, domains, data, and deployments are not changed by this copy.

## Mac, no hosting account needed

Extract the ZIP and open Terminal in the extracted folder. With Node.js 22+ and Python 3.12 installed, run:

```bash
npm ci && npm run build &&
mkdir -p .next/standalone/.next/static &&
cp -R .next/static/. .next/standalone/.next/static/ &&
python3 -m venv backend/.venv &&
backend/.venv/bin/python -m pip install -r backend/requirements.txt &&
BACKEND_PYTHON="$PWD/backend/.venv/bin/python" WKTRADE_FRONTEND_DIR=.next/standalone bash deploy/start-hosted.sh
```

Open http://127.0.0.1:10000/ on that Mac and leave Terminal running. The local server is not accessible from another device by default.

## Render free backup with a new URL

Put these changes on a branch in a repository you control. Create a Blueprint on Render from that repository and branch. Verify plan is Free before creating it. The blueprint sets the readiness path and generates a password. Read the generated password from the service's Environment settings, not from source control. Log in to the resulting HTTPS URL with username `wktrade` and that password.

The free server can sleep when unused. Its local SQLite database resets on restarts or deploys; do not rely on it to preserve forward-test or backtest history. The backup starts without the prior server's history. Market data depends on available third-party providers and can be delayed while the market is closed or the feed is stale. No paid resources are configured. The original vercel.app address remains controlled by Vercel.
