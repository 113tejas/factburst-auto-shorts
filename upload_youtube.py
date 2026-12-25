import os
import sys
import json
from pathlib import Path

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def main():
    video = Path(sys.argv[1] if len(sys.argv) > 1 else "short.mp4")

    if not video.is_file():
        raise FileNotFoundError(video)

    metadata = json.loads(
        Path("video_metadata.json").read_text(encoding="utf-8")
    )

    credentials = Credentials.from_authorized_user_info(
        json.loads(os.environ["YOUTUBE_AUTH_JSON"])
    )

    if not credentials.valid:
        credentials.refresh(Request())

    youtube = build(
        "youtube", "v3", credentials=credentials
    )

    suffix = " #Shorts"
    title = metadata["title"].strip()
    if not title.endswith(suffix):
        title = title[:100 - len(suffix)] + suffix

    body = {
        "snippet": {
            "title": title[:100],
            "description": metadata["description"][:5000],
            "categoryId": "27",
            "defaultLanguage": "te"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }
    }

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(
            str(video),
            mimetype="video/mp4",
            resumable=True
        )
    )

    response = request.execute()

    video_id = response["id"]
    visibility = response.get("status", {}).get("privacyStatus")

    print(f"Video: https://youtu.be/{video_id}")
    print(f"Visibility: {visibility}")

    if visibility != "public":
        raise RuntimeError("Check visibility in YouTube Studio.")

    print("Short uploaded successfully!")


if __name__ == "__main__":
    main()
