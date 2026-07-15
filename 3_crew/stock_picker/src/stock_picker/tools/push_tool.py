import requests
import os
from crewai.tools import tool

@tool("Send Push Notification")
def send_push_notification(message: str):
    """
    Use this Tool to Send a push notification to the user.
    Args:
        message: The message to send to the user as a push notification.
    Returns:
        The response from the Pushover API indicating the status of the push notification.
    """

    url = "https://api.pushover.net/1/messages.json"
    payload = {
        "token": os.getenv("PUSHOVER_TOKEN"),
        "user": os.getenv("PUSHOVER_USER"),
        "message": message,
    }
    response = requests.post(url, data=payload).status_code
    return f"Push notification sent with status code: {response}"