import base64
import os
import pickle
import sys
from email.mime.text import MIMEText

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from mcp.server.fastmcp import FastMCP

# --- MCP Setup ---
mcp = FastMCP("google_services")

# --- Google API Constants ---
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/gmail.send",
]
# You'll need to create a credentials.json file from the Google Cloud Console
# and place it in the same directory as this script.
CREDENTIALS_FILE = "credentials.json"
TOKEN_PICKLE_FILE = "token.pickle"


# --- Helper Function for Google API Authentication ---
def get_google_credentials():
    creds = None
    if os.path.exists(TOKEN_PICKLE_FILE):
        with open(TOKEN_PICKLE_FILE, "rb") as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                print(
                    f"CRITICAL: '{CREDENTIALS_FILE}' not found. Please download it from the Google Cloud Console and place it in the same directory.",
                    file=sys.stderr,
                )
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_PICKLE_FILE, "wb") as token:
            pickle.dump(creds, token)
    return creds


# --- MCP Tools ---
@mcp.tool()
def create_and_populate_sheet(data: list, sheet_name: str = "Search Results") -> str:
    """
    Creates a new Google Sheet and populates it with data.

    Args:
        data (list): A list of lists representing the rows to be added.
        sheet_name (str): The name of the Google Sheet to be created.

    Returns:
        str: The URL of the newly created Google Sheet.
    """
    creds = get_google_credentials()
    service = build("sheets", "v4", credentials=creds)

    spreadsheet = {"properties": {"title": sheet_name}}
    spreadsheet = (
        service.spreadsheets()
        .create(body=spreadsheet, fields="spreadsheetId,spreadsheetUrl")
        .execute()
    )
    sheet_url = spreadsheet.get("spreadsheetUrl")

    body = {"values": data}
    service.spreadsheets().values().update(
        spreadsheetId=spreadsheet.get("spreadsheetId"),
        range="A1",
        valueInputOption="RAW",
        body=body,
    ).execute()

    return sheet_url


@mcp.tool()
def send_email(to: str, subject: str, body: str) -> str:
    """
    Sends an email using the Gmail API.

    Args:
        to (str): The recipient's email address.
        subject (str): The subject of the email.
        body (str): The body of the email.

    Returns:
        str: A confirmation message.
    """
    creds = get_google_credentials()
    service = build("gmail", "v1", credentials=creds)

    message = MIMEText(body)
    message["to"] = to
    message["subject"] = subject
    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()

    body = {"raw": raw_message}
    try:
        message = service.users().messages().send(userId="me", body=body).execute()
        return f"Message Id: {message['id']}"
    except Exception as e:
        return f"An error occurred: {e}"


# --- Main Execution ---
if __name__ == "__main__":
    print("mcp_server_google.py starting")
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
        mcp.run()
    else:
        mcp.run(transport="stdio")
        print("\nShutting down...")
