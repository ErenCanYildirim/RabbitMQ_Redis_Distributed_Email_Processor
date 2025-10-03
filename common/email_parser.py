from email import policy
from email.parser import BytesParser, Parser
from email.message import EmailMessage
from html.parser import HTMLParser
from typing import List, Optional
from dataclasses import dataclass
import re
import logging

logger = logging.getLogger(__name__)


@dataclass
class ParsedEmail:
    """Data class to hold parsed email information."""

    subject: str
    from_address: str
    to_addresses: List[str]
    body: str
    body_type: str  # 'plain' or 'html'


class HTMLTextExtractor(HTMLParser):
    """Extracts plain text from HTML content"""

    def __init__(self):
        self.text_parts = []
        self.skip_tags = {"script", "style", "head"}
        self.current_skip_tag = None
        super().__init__()

    def handle_starttag(self, tag, attrs):
        if tag in self.skip_tags:
            self.current_skip_tag = tag

    def handle_endtag(self, tag):
        if tag in self.skip_tags and self.current_skip_tag == tag:
            self.current_skip_tag = None

    def handle_data(self, data):
        if self.current_skip_tag is None:
            stripped = data.strip()
            if stripped:
                self.text_parts.append(stripped)

    def get_text(self) -> str:
        return " ".join(self.text_parts)


class EmailParser:

    def __init__(self):
        self.policy = policy.default

    def parse_from_bytes(self, email_bytes: bytes) -> ParsedEmail:
        logger.debug(f"Parsing email from bytes, size: {len(email_bytes)} bytes")

        if not email_bytes or len(email_bytes) < 10:
            logger.error("Email rejected: too short or empty")
            raise ValueError("Invalid email: too short or empty")

        try:
            msg = BytesParser(policy=self.policy).parsebytes(email_bytes)

            if not isinstance(msg, EmailMessage):
                logger.error("Failed to parse valid email structure")
                raise ValueError("Failed to parse valid email structure")

            if not msg.keys():
                logger.error("Email rejected: no headers found")
                raise ValueError("Invalid email: no headers found")

            logger.info(
                f"Successfully parsed email with subject: {msg.get('subject', 'No subject')}"
            )
            return self._extract_fields(msg)

        except ValueError:
            raise
        except Exception as e:
            logger.exception(f"Unexpected error parsing email: {str(e)}")
            raise ValueError(f"Failed to parse email from bytes: {str(e)}")

    def parse_from_string(self, email_string: str) -> ParsedEmail:
        logger.debug(f"Parsing email from string, length: {len(email_string)} chars")

        if not email_string or len(email_string) < 10:
            logger.error("Email rejected: too short or empty")
            raise ValueError("Invalid email: too short or empty")

        try:
            msg = Parser(policy=self.policy).parsestr(email_string)

            if not isinstance(msg, EmailMessage):
                logger.error("Failed to parse valid email structure")
                raise ValueError("Failed to parse valid email structure")

            logger.info(
                f"Successfully parsed email with subject: {msg.get('subject', 'No subject')}"
            )
            return self._extract_fields(msg)

        except ValueError:
            raise
        except Exception as e:
            logger.exception(f"Unexpected error parsing email: {str(e)}")
            raise ValueError(f"Failed to parse email from string: {str(e)}")

    def parse_from_file(self, filepath: str) -> ParsedEmail:
        logger.info(f"Parsing email from file: {filepath}")

        try:
            with open(filepath, "rb") as f:
                return self.parse_from_bytes(f.read())
        except FileNotFoundError:
            logger.error(f"File not found: {filepath}")
            raise
        except Exception as e:
            logger.exception(f"Error reading file {filepath}: {str(e)}")
            raise ValueError(f"Failed to parse email from file: {str(e)}")

    def _extract_fields(self, msg: EmailMessage) -> ParsedEmail:
        subject = self._get_subject(msg)
        from_address = self._get_from_address(msg)
        to_addresses = self._get_to_addresses(msg)
        body, body_type = self._get_body(msg)

        return ParsedEmail(
            subject=subject,
            from_address=from_address,
            to_addresses=to_addresses,
            body=body,
            body_type=body_type,
        )

    def _get_subject(self, msg: EmailMessage) -> str:
        subject = msg.get("subject", "")
        return str(subject).strip() if subject else ""

    def _get_from_address(self, msg: EmailMessage) -> str:
        from_header = msg.get("from", "")
        if not from_header:
            return ""

        # Extract email from "Name <email@example.com>" format
        email_match = re.search(r"<([^>]+)>|([^\s<>]+@[^\s<>]+)", str(from_header))
        if email_match:
            return email_match.group(1) or email_match.group(2)

        return str(from_header).strip()

    def _get_to_addresses(self, msg: EmailMessage) -> List[str]:
        to_header = msg.get("to", "")
        if not to_header:
            return []

        addresses = []
        to_str = str(to_header)

        email_pattern = r"<([^>]+)>|([^\s<>,]+@[^\s<>,]+)"
        matches = re.finditer(email_pattern, to_str)

        for match in matches:
            email = match.group(1) or match.group(2)
            if email:
                addresses.append(email.strip())

        return addresses if addresses else [to_str.strip()]

    def _get_body(self, msg: EmailMessage) -> tuple[str, str]:
        """
        Extract email body
        Returns tuple of (body_content, body_type).
        """
        plain_body = None
        html_body = None

        # Walk through message parts
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition", ""))

                # Skip attachments
                if "attachment" in content_disposition:
                    continue

                if content_type == "text/plain" and plain_body is None:
                    plain_body = self._decode_body_part(part)
                elif content_type == "text/html" and html_body is None:
                    html_body = self._decode_body_part(part)
        else:
            # Single part message
            content_type = msg.get_content_type()
            if content_type == "text/plain":
                plain_body = self._decode_body_part(msg)
            elif content_type == "text/html":
                html_body = self._decode_body_part(msg)

        # Return plain text if available, otherwise convert HTML to text
        if plain_body:
            return plain_body.strip(), "plain"
        elif html_body:
            return self._html_to_text(html_body).strip(), "html"
        else:
            return "", "plain"

    def _decode_body_part(self, part: EmailMessage) -> Optional[str]:
        try:
            payload = part.get_payload(decode=True)
            if payload is None:
                logger.debug("No payload found in message part")
                return None

            charset = part.get_content_charset() or "utf-8"
            logger.debug(f"Decoding with charset: {charset}")

            try:
                return payload.decode(charset)
            except (UnicodeDecodeError, LookupError) as e:
                logger.warning(
                    f"Failed to decode with {charset}, falling back to utf-8: {e}"
                )
                try:
                    return payload.decode("utf-8")
                except UnicodeDecodeError as e2:
                    logger.warning(
                        f"Failed to decode with utf-8, falling back to latin-1: {e2}"
                    )
                    return payload.decode("latin-1", errors="replace")
        except Exception as e:
            logger.error(f"Error decoding body part: {e}")
            return None

    def _html_to_text(self, html: str) -> str:
        try:
            extractor = HTMLTextExtractor()
            extractor.feed(html)
            return extractor.get_text()
        except Exception:
            logger.warning(f"HTML parsing failed, using fallback regex: {e}")
            return re.sub(r"<[^>]+>", " ", html)


# Example usage
if __name__ == "__main__":
    example_email = """From: John Doe <john@example.com>
    To: jane@example.com, Bob Smith <bob@example.com>
    Subject: Test Email
    Content-Type: text/plain; charset="utf-8"

    Hello, this is a test email body.
    """

    parser = EmailParser()
    parsed = parser.parse_from_string(example_email)

    print(f"Subject: {parsed.subject}")
    print(f"From: {parsed.from_address}")
    print(f"To: {parsed.to_addresses}")
    print(f"Body: {parsed.body}")
    print(f"Body Type: {parsed.body_type}")
