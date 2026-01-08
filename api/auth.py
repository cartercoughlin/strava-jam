"""
Strava OAuth authentication endpoints.
"""

import os
import json
import requests
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
from upstash_redis import Redis

STRAVA_AUTH_URL = "https://www.strava.com/oauth/authorize"
STRAVA_TOKEN_URL = "https://www.strava.com/oauth/token"


def get_redis():
    url = os.environ.get("UPSTASH_REDIS_REST_URL")
    token = os.environ.get("UPSTASH_REDIS_REST_TOKEN")
    if url and token:
        return Redis(url=url, token=token)
    return None


def save_tokens(access_token, refresh_token):
    r = get_redis()
    if r:
        r.set("strava_access_token", access_token)
        r.set("strava_refresh_token", refresh_token)
        return True
    return False


def get_env():
    return {
        "client_id": os.environ.get("STRAVA_CLIENT_ID"),
        "client_secret": os.environ.get("STRAVA_CLIENT_SECRET"),
        "redirect_uri": os.environ.get("REDIRECT_URI"),
    }


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if "code" not in params:
            self._redirect_to_strava()
        else:
            self._handle_callback(params)

    def _redirect_to_strava(self):
        env = get_env()
        if not env["client_id"]:
            self._send_error("STRAVA_CLIENT_ID not configured")
            return

        auth_url = (
            f"{STRAVA_AUTH_URL}"
            f"?client_id={env['client_id']}"
            f"&redirect_uri={env['redirect_uri']}"
            f"&response_type=code"
            f"&scope=activity:read_all,activity:write"
        )
        self.send_response(302)
        self.send_header("Location", auth_url)
        self.end_headers()

    def _handle_callback(self, params):
        env = get_env()
        code = params["code"][0]

        response = requests.post(STRAVA_TOKEN_URL, data={
            "client_id": env["client_id"],
            "client_secret": env["client_secret"],
            "code": code,
            "grant_type": "authorization_code",
        })

        if response.status_code != 200:
            self._send_error(f"Token exchange failed: {response.text}")
            return

        token_data = response.json()
        saved = save_tokens(token_data.get("access_token"), token_data.get("refresh_token"))
        self._send_success(token_data, saved)

    def _send_success(self, token_data, saved):
        status = "Tokens saved to Redis!" if saved else "Redis not configured"
        css = "success" if saved else "warning"
        html = f"""<!DOCTYPE html>
<html>
<head><title>Strava Auth Success</title>
<style>body{{font-family:sans-serif;max-width:600px;margin:50px auto;padding:20px}}.box{{background:#f5f5f5;padding:15px;border-radius:8px;margin:10px 0}}.success{{background:#d4edda;color:#155724;padding:10px;border-radius:8px}}.warning{{background:#fff3cd;color:#856404;padding:10px;border-radius:8px}}</style>
</head>
<body>
<h1>Authorization Successful!</h1>
<div class="{css}">{status}</div>
<div class="box"><strong>Athlete ID:</strong> {token_data.get('athlete', {}).get('id', 'N/A')}</div>
<p>Tokens will automatically refresh when needed.</p>
</body></html>"""
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(html.encode())

    def _send_error(self, message):
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"error": message}).encode())
