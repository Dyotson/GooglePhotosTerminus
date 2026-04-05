"""
Local Token Bootstrap Script
-----------------------------
Run this on a machine with a web browser to generate token.json.
This file is NOT used by the Docker container — it is a one-time setup tool.

Usage:
    pip install google-auth-oauthlib google-api-python-client
    python auth.py
"""

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/photoslibrary.readonly"]


def main():
    flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
    creds = flow.run_local_server(port=0)

    with open("token.json", "w") as token:
        token.write(creds.to_json())

    print("✔ token.json generated successfully.")
    print("  Move this file to your server's data/ directory.")


if __name__ == "__main__":
    main()
