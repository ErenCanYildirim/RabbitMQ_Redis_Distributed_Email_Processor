import unittest
from io import BytesIO
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import tempfile
import os

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from common.email_parser import HTMLTextExtractor, EmailParser


class TestEmailParser(unittest.TestCase):
    """Comprehensive unit tests for EmailParser class."""

    def setUp(self):
        """Set up test fixtures."""
        self.parser = EmailParser()

    def test_simple_plain_text_email(self):
        """Test parsing a simple plain text email."""
        email_content = """From: sender@example.com
To: recipient@example.com
Subject: Hello World
Content-Type: text/plain; charset="utf-8"

This is a simple test email body.
"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertEqual(parsed.subject, "Hello World")
        self.assertEqual(parsed.from_address, "sender@example.com")
        self.assertEqual(parsed.to_addresses, ["recipient@example.com"])
        self.assertEqual(parsed.body, "This is a simple test email body.")
        self.assertEqual(parsed.body_type, "plain")

    def test_email_with_name_in_from(self):
        """Test parsing email with name in From header."""
        email_content = """From: John Doe <john@example.com>
To: jane@example.com
Subject: Test
Content-Type: text/plain

Body content
"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertEqual(parsed.from_address, "john@example.com")

    def test_multiple_recipients(self):
        """Test parsing email with multiple recipients."""
        email_content = """From: sender@example.com
To: recipient1@example.com, recipient2@example.com, John <john@example.com>
Subject: Multiple Recipients
Content-Type: text/plain

Test body
"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertEqual(len(parsed.to_addresses), 3)
        self.assertIn("recipient1@example.com", parsed.to_addresses)
        self.assertIn("recipient2@example.com", parsed.to_addresses)
        self.assertIn("john@example.com", parsed.to_addresses)

    def test_html_email(self):
        """Test parsing HTML email."""
        msg = MIMEText(
            "<html><body><h1>Title</h1><p>This is a paragraph.</p></body></html>",
            "html",
        )
        msg["From"] = "sender@example.com"
        msg["To"] = "recipient@example.com"
        msg["Subject"] = "HTML Email"

        parsed = self.parser.parse_from_bytes(msg.as_bytes())

        self.assertEqual(parsed.subject, "HTML Email")
        self.assertIn("Title", parsed.body)
        self.assertIn("paragraph", parsed.body)
        self.assertEqual(parsed.body_type, "html")

    def test_multipart_email_plain_and_html(self):
        """Test multipart email with both plain and HTML parts."""
        msg = MIMEMultipart("alternative")
        msg["From"] = "sender@example.com"
        msg["To"] = "recipient@example.com"
        msg["Subject"] = "Multipart Email"

        plain_part = MIMEText("Plain text version", "plain")
        html_part = MIMEText("<html><body>HTML version</body></html>", "html")

        msg.attach(plain_part)
        msg.attach(html_part)

        parsed = self.parser.parse_from_bytes(msg.as_bytes())

        # Should prefer plain text over HTML
        self.assertEqual(parsed.body, "Plain text version")
        self.assertEqual(parsed.body_type, "plain")

    def test_multipart_email_html_only(self):
        """Test multipart email with only HTML part."""
        msg = MIMEMultipart("alternative")
        msg["From"] = "sender@example.com"
        msg["To"] = "recipient@example.com"
        msg["Subject"] = "HTML Only"

        html_part = MIMEText(
            "<html><body><p>HTML content only</p></body></html>", "html"
        )
        msg.attach(html_part)

        parsed = self.parser.parse_from_bytes(msg.as_bytes())

        self.assertIn("HTML content only", parsed.body)
        self.assertEqual(parsed.body_type, "html")

    def test_email_with_attachment(self):
        """Test that attachments are ignored and body is extracted."""
        msg = MIMEMultipart()
        msg["From"] = "sender@example.com"
        msg["To"] = "recipient@example.com"
        msg["Subject"] = "Email with Attachment"

        body = MIMEText("This is the email body", "plain")
        msg.attach(body)

        # Add attachment
        attachment = MIMEBase("application", "octet-stream")
        attachment.set_payload(b"fake file content")
        encoders.encode_base64(attachment)
        attachment.add_header("Content-Disposition", "attachment", filename="test.txt")
        msg.attach(attachment)

        parsed = self.parser.parse_from_bytes(msg.as_bytes())

        self.assertEqual(parsed.body, "This is the email body")
        self.assertNotIn("fake file content", parsed.body)

    def test_empty_subject(self):
        """Test email with no subject."""
        email_content = """From: sender@example.com
To: recipient@example.com
Content-Type: text/plain

Body without subject
"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertEqual(parsed.subject, "")
        self.assertEqual(parsed.body, "Body without subject")

    def test_empty_body(self):
        """Test email with no body."""
        email_content = """From: sender@example.com
To: recipient@example.com
Subject: Empty Body
Content-Type: text/plain

"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertEqual(parsed.subject, "Empty Body")
        self.assertEqual(parsed.body, "")

    def test_missing_from_address(self):
        """Test email with missing From header."""
        email_content = """To: recipient@example.com
Subject: No From
Content-Type: text/plain

Test body
"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertEqual(parsed.from_address, "")

    def test_missing_to_address(self):
        """Test email with missing To header."""
        email_content = """From: sender@example.com
Subject: No To
Content-Type: text/plain

Test body
"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertEqual(parsed.to_addresses, [])

    def test_unicode_subject(self):
        """Test email with Unicode characters in subject."""
        msg = MIMEText("Body content", "plain", "utf-8")
        msg["From"] = "sender@example.com"
        msg["To"] = "recipient@example.com"
        msg["Subject"] = "Test 你好 Привет 🎉"

        parsed = self.parser.parse_from_bytes(msg.as_bytes())

        self.assertIn("你好", parsed.subject)
        self.assertIn("Привет", parsed.subject)
        self.assertIn("🎉", parsed.subject)

    def test_unicode_body(self):
        """Test email with Unicode characters in body."""
        msg = MIMEText("Hello 世界 Мир 🌍", "plain", "utf-8")
        msg["From"] = "sender@example.com"
        msg["To"] = "recipient@example.com"
        msg["Subject"] = "Unicode Test"

        parsed = self.parser.parse_from_bytes(msg.as_bytes())

        self.assertIn("世界", parsed.body)
        self.assertIn("Мир", parsed.body)
        self.assertIn("🌍", parsed.body)

    def test_html_with_scripts_and_styles(self):
        """Test that script and style tags are removed from HTML."""
        html_content = """
        <html>
        <head><style>body { color: red; }</style></head>
        <body>
        <script>alert('test');</script>
        <p>Visible content</p>
        </body>
        </html>
        """
        msg = MIMEText(html_content, "html")
        msg["From"] = "sender@example.com"
        msg["To"] = "recipient@example.com"
        msg["Subject"] = "HTML with scripts"

        parsed = self.parser.parse_from_bytes(msg.as_bytes())

        self.assertIn("Visible content", parsed.body)
        self.assertNotIn("alert", parsed.body)
        self.assertNotIn("color: red", parsed.body)

    def test_parse_from_file(self):
        """Test parsing email from file."""
        email_content = """From: sender@example.com
To: recipient@example.com
Subject: File Test
Content-Type: text/plain

Body from file
"""
        # Create temporary file
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".eml") as f:
            f.write(email_content)
            temp_path = f.name

        try:
            parsed = self.parser.parse_from_file(temp_path)

            self.assertEqual(parsed.subject, "File Test")
            self.assertEqual(parsed.body, "Body from file")
        finally:
            os.unlink(temp_path)

    def test_parse_from_file_not_found(self):
        """Test that FileNotFoundError is raised for non-existent file."""
        with self.assertRaises(FileNotFoundError):
            self.parser.parse_from_file("/nonexistent/file.eml")

    def test_invalid_email_bytes(self):
        """Test that ValueError is raised for invalid email bytes."""
        with self.assertRaises(ValueError):
            self.parser.parse_from_bytes(b"\x00\x01\x02\x03invalid")

    def test_whitespace_trimming(self):
        """Test that whitespace is properly trimmed."""
        email_content = """From: sender@example.com
To: recipient@example.com
Subject:    Spaces in subject   
Content-Type: text/plain

   
   Body with extra whitespace   
   
"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertEqual(parsed.subject, "Spaces in subject")
        self.assertEqual(parsed.body, "Body with extra whitespace")

    def test_parsed_email_dataclass(self):
        """Test ParsedEmail dataclass attributes."""
        email_content = """From: test@example.com
To: user@example.com
Subject: Dataclass Test
Content-Type: text/plain

Test
"""
        parsed = self.parser.parse_from_string(email_content)

        # Test that all attributes exist
        self.assertTrue(hasattr(parsed, "subject"))
        self.assertTrue(hasattr(parsed, "from_address"))
        self.assertTrue(hasattr(parsed, "to_addresses"))
        self.assertTrue(hasattr(parsed, "body"))
        self.assertTrue(hasattr(parsed, "body_type"))

        # Test types
        self.assertIsInstance(parsed.subject, str)
        self.assertIsInstance(parsed.from_address, str)
        self.assertIsInstance(parsed.to_addresses, list)
        self.assertIsInstance(parsed.body, str)
        self.assertIsInstance(parsed.body_type, str)

    def test_long_body_content(self):
        """Test email with long body content."""
        long_body = "A" * 10000
        msg = MIMEText(long_body, "plain")
        msg["From"] = "sender@example.com"
        msg["To"] = "recipient@example.com"
        msg["Subject"] = "Long Email"

        parsed = self.parser.parse_from_bytes(msg.as_bytes())

        self.assertEqual(len(parsed.body), 10000)
        self.assertEqual(parsed.body, long_body)

    def test_special_characters_in_addresses(self):
        """Test email addresses with special characters."""
        email_content = """From: user+tag@example.com
To: recipient.name@sub-domain.example.com
Subject: Special Chars
Content-Type: text/plain

Test
"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertEqual(parsed.from_address, "user+tag@example.com")
        self.assertIn("recipient.name@sub-domain.example.com", parsed.to_addresses)

    def test_multiline_body(self):
        """Test email with multiline body content."""
        email_content = """From: sender@example.com
To: recipient@example.com
Subject: Multiline
Content-Type: text/plain

Line 1
Line 2
Line 3
"""
        parsed = self.parser.parse_from_string(email_content)

        self.assertIn("Line 1", parsed.body)
        self.assertIn("Line 2", parsed.body)
        self.assertIn("Line 3", parsed.body)


class TestHTMLTextExtractor(unittest.TestCase):
    """Unit tests for HTMLTextExtractor class."""

    def test_simple_html(self):
        """Test extraction from simple HTML."""
        extractor = HTMLTextExtractor()
        extractor.feed("<p>Hello World</p>")
        self.assertEqual(extractor.get_text(), "Hello World")

    def test_nested_html(self):
        """Test extraction from nested HTML."""
        extractor = HTMLTextExtractor()
        extractor.feed("<div><p>Paragraph 1</p><p>Paragraph 2</p></div>")
        text = extractor.get_text()
        self.assertIn("Paragraph 1", text)
        self.assertIn("Paragraph 2", text)

    def test_script_tag_ignored(self):
        """Test that script tags are ignored."""
        extractor = HTMLTextExtractor()
        extractor.feed("<script>var x = 1;</script><p>Visible</p>")
        text = extractor.get_text()
        self.assertNotIn("var x", text)
        self.assertIn("Visible", text)

    def test_style_tag_ignored(self):
        """Test that style tags are ignored."""
        extractor = HTMLTextExtractor()
        extractor.feed("<style>body { color: red; }</style><p>Visible</p>")
        text = extractor.get_text()
        self.assertNotIn("color", text)
        self.assertIn("Visible", text)

    def test_empty_html(self):
        """Test extraction from empty HTML."""
        extractor = HTMLTextExtractor()
        extractor.feed("<div></div>")
        self.assertEqual(extractor.get_text(), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
