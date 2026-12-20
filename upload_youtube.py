
import os
import json
import sys
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# YouTube authentication
auth_data = json.loads(os.environ["YOUTUBE_AUTH_JSON"])
credentials = Credentials.from_authorized_user_info(
    auth_data,
    scopes=["https://www.googleapis.com/auth/youtube.upload"]
)

if credentials.expired and credentials.refresh_token:
    credentials.refresh(Request())

youtube = build("youtube", "v3", credentials=credentials)

# Generated video
video_file = sys.argv[1]

if not os.path.isfile(video_file):
    raise FileNotFoundError(video_file)

# Video details
title = os.getenv("VIDEO_TITLE", "Amazing Telugu Facts #Shorts")
description = os.getenv(
    "VIDEO_DESCRIPTION",
    "Discover interesting facts with FactBurst Daily!\n"
    "#TeluguFacts #FactBurstDaily #Shorts"
)

request = youtube.videos().insert(
    part="snippet,status",
    body={
        "snippet": {
            "title": title,
            "description": description,
            "tags": ["Telugu Facts", "FactBurst Daily", "Shorts"],
            "categoryId": "27"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }
    },
    media_body=MediaFileUpload(
        video_file,
        mimetype="video/mp4",
        resumable=True
    )
)

response = request.execute()
print("Video uploaded successfully!")
print("https://www.youtube.com/watch?v=" + response["id"])

response = request.execute()

print("Video uploaded successfully!")
print("https://www.youtube.com/watch?v=" + response["id"])
