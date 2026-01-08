"""
Strava webhook handler.
Listens for activity events and renames activities with default names.
"""

import os
import json
import random
import time
import requests
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
from upstash_redis import Redis

STRAVA_API_BASE = "https://www.strava.com/api/v3"
STRAVA_TOKEN_URL = "https://www.strava.com/oauth/token"

DEFAULT_NAMES = [
    "Morning Run", "Afternoon Run", "Evening Run", "Night Run", "Lunch Run",
    "Morning Ride", "Afternoon Ride", "Evening Ride", "Night Ride", "Lunch Ride",
    "Morning Swim", "Afternoon Swim", "Evening Swim", "Night Swim", "Lunch Swim",
    "Morning Walk", "Afternoon Walk", "Evening Walk", "Night Walk", "Lunch Walk",
    "Morning Hike", "Afternoon Hike", "Evening Hike", "Night Hike", "Lunch Hike",
    "Morning Workout", "Afternoon Workout", "Evening Workout", "Night Workout",
    "Morning Weight Training", "Afternoon Weight Training", "Evening Weight Training",
    "Morning Yoga", "Afternoon Yoga", "Evening Yoga",
]

EMOJIS = [
    "\U0001F3C3", "\U0001F6B4", "\U0001F3CA", "\U0001F6B6", "\U0001F9D7",
    "\U0001F305", "\U0001F304", "\U0001F307", "\U0001F303", "\U0001F31E", "\U0001F31D",
    "\U0001F308", "\u2600\uFE0F", "\U0001F324\uFE0F", "\U0001F327\uFE0F", "\u2744\uFE0F",
    "\U0001F525", "\u26A1", "\U0001F4AA", "\U0001F3C6", "\U0001F947", "\U0001F389",
    "\U0001F38A", "\u2728", "\U0001F31F", "\U0001F4AB",
    "\U0001F406", "\U0001F40E", "\U0001F985", "\U0001F99C", "\U0001F422",
    "\U0001F969", "\U0001F966", "\U0001F34C", "\u2615", "\U0001F375",
    "\U0001F680", "\U0001F6F8", "\U0001F3AF", "\U0001F3B2", "\U0001F9E9",
]


def get_redis():
    url = os.environ.get("UPSTASH_REDIS_REST_URL")
    token = os.environ.get("UPSTASH_REDIS_REST_TOKEN")
    if url and token:
        return Redis(url=url, token=token)
    return None


def get_tokens():
    r = get_redis()
    if r:
        access = r.get("strava_access_token")
        refresh = r.get("strava_refresh_token")
        if access and refresh:
            return {"access_token": access, "refresh_token": refresh}
    return {
        "access_token": os.environ.get("STRAVA_ACCESS_TOKEN"),
        "refresh_token": os.environ.get("STRAVA_REFRESH_TOKEN"),
    }


def save_tokens(access_token, refresh_token):
    r = get_redis()
    if r:
        r.set("strava_access_token", access_token)
        r.set("strava_refresh_token", refresh_token)


def get_env():
    return {
        "client_id": os.environ.get("STRAVA_CLIENT_ID"),
        "client_secret": os.environ.get("STRAVA_CLIENT_SECRET"),
        "verify_token": os.environ.get("WEBHOOK_VERIFY_TOKEN", "strava_webhook_verify"),
    }


def refresh_access_token():
    env = get_env()
    tokens = get_tokens()

    response = requests.post(STRAVA_TOKEN_URL, data={
        "client_id": env["client_id"],
        "client_secret": env["client_secret"],
        "refresh_token": tokens["refresh_token"],
        "grant_type": "refresh_token",
    })

    if response.status_code == 200:
        data = response.json()
        save_tokens(data["access_token"], data["refresh_token"])
        return data["access_token"]
    return None


def get_activity(activity_id):
    tokens = get_tokens()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    response = requests.get(f"{STRAVA_API_BASE}/activities/{activity_id}", headers=headers)

    if response.status_code == 200:
        return response.json()
    elif response.status_code == 401:
        new_token = refresh_access_token()
        if new_token:
            response = requests.get(
                f"{STRAVA_API_BASE}/activities/{activity_id}",
                headers={"Authorization": f"Bearer {new_token}"}
            )
            if response.status_code == 200:
                return response.json()
    return None


def update_activity_name(activity_id, new_name):
    tokens = get_tokens()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    response = requests.put(
        f"{STRAVA_API_BASE}/activities/{activity_id}",
        headers=headers,
        json={"name": new_name}
    )

    print(f"Update response: {response.status_code} - {response.text}")

    if response.status_code == 401:
        print("Token expired, refreshing...")
        new_token = refresh_access_token()
        if new_token:
            response = requests.put(
                f"{STRAVA_API_BASE}/activities/{activity_id}",
                headers={"Authorization": f"Bearer {new_token}"},
                json={"name": new_name}
            )
            print(f"Retry response: {response.status_code} - {response.text}")
    return response.status_code == 200


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        hub_mode = params.get("hub.mode", [None])[0]
        hub_challenge = params.get("hub.challenge", [None])[0]
        hub_verify_token = params.get("hub.verify_token", [None])[0]

        env = get_env()

        if hub_mode == "subscribe" and hub_verify_token == env["verify_token"]:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"hub.challenge": hub_challenge}).encode())
        else:
            self.send_response(403)
            self.end_headers()

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        try:
            event = json.loads(body)
        except json.JSONDecodeError:
            self.send_response(400)
            self.end_headers()
            return

        if event.get("object_type") == "activity" and event.get("aspect_type") == "create":
            self._process_new_activity(event.get("object_id"))

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "ok"}).encode())

    def _process_new_activity(self, activity_id):
        time.sleep(2)

        print(f"Processing activity: {activity_id}")

        activity = get_activity(activity_id)
        if not activity:
            print(f"Failed to fetch activity {activity_id}")
            return

        name = activity.get("name", "")
        print(f"Activity name: '{name}', is_default: {name in DEFAULT_NAMES}")

        if name in DEFAULT_NAMES:
            new_name = f"{name} {random.choice(EMOJIS)}"
            print(f"Renaming to: {new_name}")
            update_activity_name(activity_id, new_name)
