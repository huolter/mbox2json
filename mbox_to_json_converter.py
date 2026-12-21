import mailbox
from contextlib import closing
import json
import email
from email.utils import parsedate_to_datetime
import time
from datetime import datetime
from typing import Optional, Dict, List
import argparse

def parse_date(date_string: str) -> Optional[str]:
    """Parse date string to ISO format."""
    try:
        return parsedate_to_datetime(date_string).isoformat()
    except ValueError:
        try:
            return datetime.strptime(date_string, "%d-%b-%Y %H:%M").isoformat()
        except ValueError:
            print(f"Warning: Unable to parse date '{date_string}'. Using None instead.")
            return None

def extract_email_data(message: email.message.Message) -> Dict[str, Optional[str]]:
    """Extract relevant data from an email message."""
    return {
        "from": str(message["from"]),
        "to": str(message["to"]),
        "subject": str(message["subject"]),
        "date": parse_date(str(message["date"])) if message["date"] else None,
        "body": get_email_body(message)
    }

def get_email_body(message: email.message.Message) -> str:
    """Prefer plain text, falling back to HTML or an empty body."""
    pending = [message]
    html = None
    while pending:
        part = pending.pop()
        if part.get_content_disposition() == "attachment":
            continue
        # Only descend into MIME containers, not attached message/rfc822 mail.
        if part.get_content_maintype() == "multipart" and part.is_multipart():
            pending.extend(reversed(part.get_payload()))
        elif part.get_content_type() == "text/plain":
            return decode_text(part)
        elif part.get_content_type() == "text/html" and html is None:
            html = part
    return decode_text(html) if html is not None else ""


def decode_text(part: email.message.Message) -> str:
    payload = part.get_payload(decode=True) or b""
    try:
        return payload.decode(part.get_content_charset() or "utf-8", errors="replace")
    except (LookupError, UnicodeError):
        return payload.decode("utf-8", errors="replace")


def mbox_to_json(mbox_file: str, json_file: str) -> None:
    """Convert an mbox file to JSON format."""
    print(f"Converting {mbox_file} to JSON...")
    emails: List[Dict[str, Optional[str]]] = []
    start_time = time.time()
    with closing(mailbox.mbox(mbox_file)) as mbox:
        total_emails = len(mbox)
        for i, message in enumerate(mbox, 1):
            if i % 100 == 0 or i == total_emails:
                print(f"Processing email {i}/{total_emails} ({i/total_emails*100:.2f}%)")
            try:
                emails.append(extract_email_data(message))
            except Exception as e:
                print(f"Error processing email {i}: {str(e)}")

    print(f"Writing {len(emails)} emails to {json_file}...")
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(emails, f, ensure_ascii=False, indent=2)
    
    end_time = time.time()
    print(f"JSON conversion completed in {end_time - start_time:.2f} seconds.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convert mbox file to JSON")
    parser.add_argument("-i", "--input", default="mail.mbox", help="Input mbox file (default: mail.mbox)")
    parser.add_argument("-o", "--output", default="mail_output.json", help="Output JSON file (default: mail_output.json)")
    args = parser.parse_args()

    mbox_to_json(args.input, args.output)
