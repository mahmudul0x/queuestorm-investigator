# RUNBOOK — QueueStorm Investigator

Complete step-by-step guide for **GitHub → Coolify → VPS** deployment, plus
Docker-only and local-development options.

---

## Deployment Option A: GitHub + Coolify (Recommended)

### Prerequisites

- VPS with minimum 1 vCPU, 2GB RAM
  (DigitalOcean / Hetzner / Vultr / Contabo)
- Coolify installed on VPS
- GitHub repository (public or private)
- Groq API key from console.groq.com

---

### Step 1: Install Coolify on VPS

SSH into your VPS:

```bash
ssh root@YOUR_VPS_IP
```

Run Coolify installer:

```bash
curl -fsSL https://cdn.coollabs.io/coolify/install.sh | bash
```

Wait for installation (~2 minutes).
Access dashboard: `http://YOUR_VPS_IP:8000`
Complete initial setup (create admin account).

---

### Step 2: Connect GitHub to Coolify

1. Coolify dashboard → Settings → Source → GitHub App
2. Click "Register GitHub App"
3. Authorize for your GitHub account
4. Install on `queuestorm-investigator` repository

---

### Step 3: Create Application in Coolify

1. Dashboard → Projects → + New Project
   Name: "QueueStorm Investigator"

2. + New Resource → Application

3. Select source: GitHub

4. Select repository: `queuestorm-investigator`
   Branch: `main`

5. Build Pack: Docker Compose
   (Coolify auto-detects `docker-compose.yml`)

6. Click "Save"

---

### Step 4: Set Environment Variables in Coolify

Go to your app → Environment Variables tab.
Add these (click + for each):

```
Name: GROQ_API_KEY
Value: your_real_groq_api_key_here

Name: GROQ_MODEL
Value: llama-3.3-70b-versatile

Name: PORT
Value: 8000
```

Click "Save" after adding all variables.
**NEVER put real API keys in the GitHub repository.**

---

### Step 5: Configure Domain

**Option A — Use Coolify subdomain (easiest):**
Your app gets: `https://random-name.your-vps-ip.sslip.io`

**Option B — Custom domain:**

1. Add A record in your domain DNS:
   `queuestorm.yourdomain.com → YOUR_VPS_IP`
2. In Coolify app → Domains tab
3. Add: `queuestorm.yourdomain.com`
4. Enable HTTPS (auto SSL via Let's Encrypt)

---

### Step 6: Deploy

1. Coolify dashboard → your app
2. Click "Deploy" button
3. Watch build logs (takes 2-3 minutes)
4. Status changes to "Running" when done

---

### Step 7: Verify Live Deployment

Replace `YOUR_URL` with your actual Coolify URL:

```bash
# Health check
curl https://YOUR_URL/health
# Expected: {"status":"ok"}

# Full ticket test
curl -X POST https://YOUR_URL/analyze-ticket \
  -H "Content-Type: application/json" \
  -d '{
    "ticket_id": "TKT-001",
    "complaint": "I sent 5000 taka to a wrong number around 2pm today.",
    "language": "en",
    "channel": "in_app_chat",
    "user_type": "customer",
    "transaction_history": [
      {
        "transaction_id": "TXN-9101",
        "timestamp": "2026-04-14T14:08:22Z",
        "type": "transfer",
        "amount": 5000,
        "counterparty": "+8801719876543",
        "status": "completed"
      }
    ]
  }'
```

---

### Step 8: Enable Auto-Deploy

Coolify app → Settings → Enable "Auto Deploy"
Now every git push to the `main` branch auto-deploys.

Workflow:

```bash
git add .
git commit -m "update"
git push origin main
# → Coolify auto-builds and deploys in ~2 minutes
```

---

## Deployment Option B: Docker Only

```bash
# Build
docker build -t queuestorm-team .

# Run
docker run -p 8000:8000 \
  -e GROQ_API_KEY=your_key \
  -e GROQ_MODEL=llama-3.3-70b-versatile \
  queuestorm-team

# Test
curl http://localhost:8000/health
```

---

## Deployment Option C: Local Development

```bash
git clone YOUR_REPO_URL
cd queuestorm-investigator
cp .env.example .env
# Edit .env and add GROQ_API_KEY
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

---

## Troubleshooting

**Problem: Coolify build fails**
- Check build logs in Coolify dashboard
- Verify Dockerfile syntax is correct
- Check `requirements.txt` has all packages

**Problem: Health check fails in Coolify**
- Check app logs in Coolify
- Verify `GROQ_API_KEY` env variable is set
- Wait 60 seconds after deploy for startup

**Problem: 500 errors on analyze-ticket**
- Check `GROQ_API_KEY` is valid
- Check Groq quota: console.groq.com
- App returns safe fallback on Groq failure

**Problem: Domain not working**
- Verify DNS A record points to VPS IP
- Wait 5-10 minutes for DNS propagation
- Check Coolify domain settings
