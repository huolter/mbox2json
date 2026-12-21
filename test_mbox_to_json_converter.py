import json
import mailbox
import tempfile
import unittest
from contextlib import closing
from email.message import EmailMessage
from pathlib import Path

from mbox_to_json_converter import get_email_body, mbox_to_json


class BodyTests(unittest.TestCase):
    def test_multipart_messages_survive_export_without_plain_body(self):
        html = EmailMessage()
        html["Subject"] = "HTML"
        html.set_content("<p>Hello</p>", subtype="html")
        html.add_attachment(b"private", maintype="text", subtype="plain", filename="note.txt")
        files = EmailMessage()
        files["Subject"] = "Files"
        files.add_attachment(b"data", maintype="application", subtype="octet-stream")
        with tempfile.TemporaryDirectory() as folder:
            source = str(Path(folder) / "mail.mbox")
            output = Path(folder) / "mail.json"
            with closing(mailbox.mbox(source)) as box:
                box.add(html)
                box.add(files)
            mbox_to_json(source, str(output))
            rows = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual([(r["subject"], r["body"].strip()) for r in rows],
                         [("HTML", "<p>Hello</p>"), ("Files", "")])

    def test_nested_plain_text_uses_declared_charset(self):
        message = EmailMessage()
        message.set_content("caf\u00e9", charset="iso-8859-1", cte="base64")
        message.add_alternative("<p>HTML</p>", subtype="html")
        message.add_attachment(b"data", maintype="application", subtype="octet-stream")
        self.assertEqual(get_email_body(message).strip(), "caf\u00e9")

    def test_forwarded_message_is_not_the_cover_body(self):
        nested = EmailMessage()
        nested.set_content("inner")
        outer = EmailMessage()
        outer.set_content("<p>Cover</p>", subtype="html")
        outer.add_attachment(nested)
        self.assertEqual(get_email_body(outer).strip(), "<p>Cover</p>")

    def test_unknown_charset_uses_utf8(self):
        message = EmailMessage()
        message.set_content("hello")
        message.set_param("charset", "unknown-charset")
        self.assertEqual(get_email_body(message).strip(), "hello")
