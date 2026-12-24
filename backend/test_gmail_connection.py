
from app.services.gmail_service import get_gmail_profile


if __name__ == "__main__":
    try:
        print("Connecting AURA to Gmail...")

        profile = get_gmail_profile()

        print("\nGMAIL CONNECTION SUCCESSFUL")
        print("Connected account:", profile["email_address"])
        print("Total messages:", profile["messages_total"])
        print("Total threads:", profile["threads_total"])

    except Exception as error:
        print("\nGMAIL CONNECTION FAILED")
        print("Error:", str(error))
