import os
import random
import time
import json
import logging

from flask import Flask, jsonify
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN_PATH = os.getenv("TOKEN_PATH", "/data/token.json")
CACHE_TTL = int(os.getenv("CACHE_TTL", 3600))  # seconds
PHOTO_WIDTH = int(os.getenv("PHOTO_WIDTH", 1072))
PHOTO_HEIGHT = int(os.getenv("PHOTO_HEIGHT", 1448))

cache = {"items": [], "last_fetched": 0}


def get_service():
    """Build an authenticated Google Photos API client, refreshing the token if expired."""
    creds = Credentials.from_authorized_user_file(
        TOKEN_PATH,
        ["https://www.googleapis.com/auth/photoslibrary.readonly"],
    )

    if creds.expired and creds.refresh_token:
        logger.info("Access token expired — refreshing.")
        creds.refresh(Request())
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

    return build("photoslibrary", "v1", credentials=creds, static_discovery=False)


@app.route("/api/albums", methods=["GET"])
def list_albums():
    """Utility endpoint to discover your internal Album ID."""
    try:
        service = get_service()
        albums = []
        page_token = None

        while True:
            resp = service.albums().list(pageSize=50, pageToken=page_token).execute()
            albums.extend(resp.get("albums", []))
            page_token = resp.get("nextPageToken")
            if not page_token:
                break

        return jsonify(albums)
    except Exception as e:
        logger.exception("Failed to list albums")
        return jsonify({"error": str(e)}), 500


@app.route("/api/photo", methods=["GET"])
def get_photo():
    """Return a random photo from the configured album."""
    global cache
    album_id = os.getenv("ALBUM_ID")

    if not album_id:
        return jsonify({"error": "ALBUM_ID environment variable not set"}), 500

    try:
        if time.time() - cache["last_fetched"] > CACHE_TTL or not cache["items"]:
            logger.info("Cache miss — fetching album manifest from Google Photos API.")
            service = get_service()
            items = []
            page_token = None

            while True:
                resp = (
                    service.mediaItems()
                    .search(
                        body={
                            "albumId": album_id,
                            "pageSize": 100,
                            "pageToken": page_token,
                        }
                    )
                    .execute()
                )
                items.extend(resp.get("mediaItems", []))
                page_token = resp.get("nextPageToken")
                if not page_token:
                    break

            cache["items"] = items
            cache["last_fetched"] = time.time()
            logger.info("Cached %d media items.", len(items))

        if not cache["items"]:
            return jsonify({"error": "No photos found in album"}), 404

        photo = random.choice(cache["items"])
        photo_url = f"{photo['baseUrl']}=w{PHOTO_WIDTH}-h{PHOTO_HEIGHT}"
        raw_date = photo["mediaMetadata"]["creationTime"]

        return jsonify(
            {
                "photo_url": photo_url,
                "relative_date": raw_date.split("T")[0],
            }
        )
    except Exception as e:
        logger.exception("Failed to get photo")
        return jsonify({"error": str(e)}), 500


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "cached_items": len(cache["items"])})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
