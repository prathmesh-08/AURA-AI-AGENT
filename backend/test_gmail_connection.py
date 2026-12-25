
from app.services.gmail_service import (
    get_gmail_profile,
    get_latest_emails,
    search_emails,
    get_email_details
)


def main():
    print("\n========== AURA GMAIL TEST ==========\n")

    try:
        # 1. Gmail profile
        profile = get_gmail_profile()

        print("CONNECTED ACCOUNT:", profile["email_address"])
        print("TOTAL MESSAGES:", profile["messages_total"])

        # 2. Latest emails
        print("\n========== LATEST EMAILS ==========")

        emails = get_latest_emails(max_results=5)

        for index, email in enumerate(emails, start=1):
            print(f"\nEmail {index}")
            print("Sender:", email["sender"])
            print("Subject:", email["subject"])
            print("Date:", email["date"])
            print("Snippet:", email["snippet"][:150])

        # 3. Search emails
        print("\n========== EMAIL SEARCH ==========")

        results = search_emails(
            query="in:inbox",
            max_results=5
        )

        print("Search results:", len(results))

        for email in results:
            print("-", email["subject"], "|", email["sender"])

        # 4. Read one complete email
        if emails:
            print("\n========== EMAIL BODY TEST ==========")

            first_email = get_email_details(emails[0]["id"])

            print("Subject:", first_email["subject"])
            print("Body preview:", first_email["body"][:500])

        print("\nGMAIL READING AND SEARCH TEST SUCCESSFUL")

    except Exception as error:
        print("\nGMAIL TEST FAILED")
        print("Error:", str(error))


if __name__ == "__main__":
    main()
