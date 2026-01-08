# Strava Activity Auto-Renamer

Automatically adds a random emoji to your Strava activities when they have default names like "Morning Run", "Afternoon Ride", etc.

## How It Works

1. When you complete an activity, Strava sends a webhook event
2. The webhook checks if the activity has a default name
3. If yes, it appends a random emoji (e.g., "Morning Run" -> "Morning Run 🔥")
4. Manually renamed activities are left untouched
5. Tokens automatically refresh when expired (stored in Upstash Redis)

## Setup

### 1. Create Strava API Application

1. Go to https://www.strava.com/settings/api
2. Create a new application
3. Set "Authorization Callback Domain" to `strava-jam.vercel.app`
4. Note your **Client ID** and **Client Secret**

### 2. Create Upstash Redis Database

1. Go to https://console.upstash.com
2. Create a new Redis database (free tier works)
3. Copy the **REST URL** and **REST Token**

### 3. Deploy to Vercel

```bash
vercel

# Add environment variables
vercel env add STRAVA_CLIENT_ID
vercel env add STRAVA_CLIENT_SECRET
vercel env add WEBHOOK_VERIFY_TOKEN       # any random string
vercel env add REDIRECT_URI               # https://strava-jam.vercel.app/auth
vercel env add UPSTASH_REDIS_REST_URL     # from Upstash
vercel env add UPSTASH_REDIS_REST_TOKEN   # from Upstash

vercel --prod
```

### 4. Authorize with Strava

Visit https://strava-jam.vercel.app/auth - tokens auto-save to Redis.

### 5. Register Webhook

```bash
curl -X POST https://www.strava.com/api/v3/push_subscriptions \
  -d client_id=186208 \
  -d client_secret=YOUR_SECRET \
  -d callback_url=https://strava-jam.vercel.app/webhook \
  -d verify_token=verified
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `STRAVA_CLIENT_ID` | From Strava API settings |
| `STRAVA_CLIENT_SECRET` | From Strava API settings |
| `REDIRECT_URI` | `https://strava-jam.vercel.app/auth` |
| `WEBHOOK_VERIFY_TOKEN` | Any string (use `verified`) |
| `UPSTASH_REDIS_REST_URL` | From Upstash console |
| `UPSTASH_REDIS_REST_TOKEN` | From Upstash console |

## Customization

Edit `api/webhook.py` to modify `DEFAULT_NAMES` or `EMOJIS`.
