import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from common.lang_detect import LanguageDetector


@pytest.fixture
def detector():
    return LanguageDetector()


class TestGermanEmails:
    """Test detection of German emails."""

    def test_formal_german_email(self, detector):
        email = """
        Sehr geehrte Damen und Herren,
        
        vielen Dank für Ihre Anfrage vom 15. September. Wir freuen uns, Ihnen mitteilen 
        zu können, dass Ihr Angebot angenommen wurde.
        
        Mit freundlichen Grüßen,
        Max Müller
        """
        assert detector.detect(email) == "german"

    def test_casual_german_email(self, detector):
        email = """
        Hallo Lisa,
        
        wie geht's dir? Ich wollte nur kurz nachfragen, ob du morgen Zeit hast.
        Lass uns einen Kaffee trinken gehen!
        
        LG,
        Tom
        """
        assert detector.detect(email) == "german"

    def test_business_german_email(self, detector):
        email = """
        Betreff: Projektupdate Q4 2025
        
        Guten Tag Herr Schmidt,
        
        anbei erhalten Sie den aktuellen Statusbericht für das Projekt XYZ. 
        Die Implementierung verläuft planmäßig und wir rechnen mit dem Abschluss 
        bis Ende des Monats.
        
        Beste Grüße
        """
        assert detector.detect(email) == "german"

    def test_german_with_umlauts(self, detector):
        email = "Könnten Sie mir bitte die Präsentation für Übermorgen schicken?"
        assert detector.detect(email) == "german"

    def test_german_short_email(self, detector):
        email = "Danke für die schnelle Antwort!"
        assert detector.detect(email) == "german"


class TestEnglishEmails:
    """Test detection of English emails."""

    def test_formal_english_email(self, detector):
        email = """
        Dear Sir or Madam,
        
        Thank you for your inquiry dated September 15th. We are pleased to inform you 
        that your proposal has been accepted.
        
        Sincerely,
        John Smith
        """
        assert detector.detect(email) == "english"

    def test_casual_english_email(self, detector):
        email = """
        Hey Sarah,
        
        How's it going? Just wanted to check if you're free tomorrow.
        Let's grab a coffee!
        
        Best,
        Mike
        """
        assert detector.detect(email) == "english"

    def test_business_english_email(self, detector):
        email = """
        Subject: Q4 2025 Project Update
        
        Good morning Mr. Johnson,
        
        Please find attached the current status report for Project XYZ. 
        Implementation is proceeding as planned and we expect completion 
        by the end of the month.
        
        Best regards
        """
        assert detector.detect(email) == "english"

    def test_english_short_email(self, detector):
        email = "Thanks for the quick response!"
        assert detector.detect(email) == "english"

    def test_technical_english_email(self, detector):
        email = """
        The API endpoint is returning a 500 error. Can you please check the 
        server logs and let me know what's causing this issue?
        """
        assert detector.detect(email) == "english"


class TestEdgeCases:
    """Test edge cases and challenging scenarios."""

    def test_empty_email(self, detector):
        """Empty emails should default to English."""
        assert detector.detect("") == "english"

    def test_whitespace_only(self, detector):
        """Whitespace-only emails should default to English."""
        assert detector.detect("   \n\n   ") == "english"

    def test_single_word_german(self, detector):
        """Single distinctive German word."""
        assert detector.detect("Entschuldigung") == "german"

    def test_single_word_english(self, detector):
        """Single distinctive English word."""
        assert detector.detect("Hello") == "english"

    def test_numbers_only(self, detector):
        """Email with only numbers should default to English."""
        assert detector.detect("12345 67890") == "english"

    def test_email_with_signature_german(self, detector):
        """German email with English signature block."""
        email = """
        Vielen Dank für Ihre Nachricht. Ich werde mich baldmöglichst bei Ihnen melden.
        
        ---
        John Doe
        Software Engineer
        Email: john@example.com
        Phone: +1-234-567-8900
        """
        assert detector.detect(email) == "german"

    def test_email_with_signature_english(self, detector):
        """English email with email signature."""
        email = """
        Thank you for your message. I will get back to you as soon as possible.
        
        ---
        Max Müller
        Software Entwickler
        Email: max@example.com
        Tel: +49-123-456789
        """
        assert detector.detect(email) == "english"

    def test_mixed_language_mostly_german(self, detector):
        """Email with mixed languages but predominantly German."""
        email = """
        Sehr geehrter Herr Smith,
        
        ich beziehe mich auf unser Meeting letzte Woche. Der Proof of Concept 
        war sehr erfolgreich und wir können mit der Implementation beginnen.
        
        Mit freundlichen Grüßen
        """
        assert detector.detect(email) == "german"

    def test_mixed_language_mostly_english(self, detector):
        """Email with mixed languages but predominantly English."""
        email = """
        Dear Herr Müller,
        
        I'm following up on our meeting last week. The Proof of Concept was 
        very successful and we can begin with the implementation.
        
        Best regards
        """
        assert detector.detect(email) == "english"

    def test_technical_terms_german_context(self, detector):
        """Technical English terms in German email."""
        email = """
        Die API funktioniert nicht richtig. Könnten Sie bitte die Server Logs 
        überprüfen und mir sagen, was das Problem verursacht?
        """
        assert detector.detect(email) == "german"

    def test_urls_and_emails_german(self, detector):
        """German email with URLs and email addresses."""
        email = """
        Bitte besuchen Sie unsere Website unter https://example.com für weitere 
        Informationen. Bei Fragen erreichen Sie mich unter info@example.de
        """
        assert detector.detect(email) == "german"

    def test_urls_and_emails_english(self, detector):
        """English email with URLs and email addresses."""
        email = """
        Please visit our website at https://example.com for more information. 
        If you have questions, you can reach me at info@example.com
        """
        assert detector.detect(email) == "english"

    def test_very_short_ambiguous(self, detector):
        """Very short ambiguous text should default to English."""
        assert detector.detect("ok") == "english"
        assert detector.detect("yes") == "english"
        assert detector.detect("no") == "english"

    @pytest.mark.skip
    def test_german_quoted_reply(self, detector):
        """German email with quoted English reply."""
        email = """
        Vielen Dank für Ihre Antwort.
        
        > On Oct 1, 2025, John Smith wrote:
        > Thank you for your inquiry. We will process your request shortly.
        
        Ich freue mich auf Ihre Rückmeldung.
        """
        # Should detect German as it's the main content
        assert detector.detect(email) == "german"

    @pytest.mark.skip
    def test_english_quoted_reply(self, detector):
        """English email with quoted German reply."""
        email = """
        Thank you for your response.
        
        > Am 1. Oktober 2025 schrieb Max Müller:
        > Vielen Dank für Ihre Anfrage. Wir werden Ihre Anfrage umgehend bearbeiten.
        
        Looking forward to your feedback.
        """
        # Should detect English as it's the main content
        assert detector.detect(email) == "english"

    def test_automated_email_german(self, detector):
        """Automated German system email."""
        email = """
        Dies ist eine automatische Bestätigung. Ihre Bestellung wurde erfolgreich 
        aufgegeben. Bestellnummer: #12345
        
        Diese E-Mail wurde automatisch generiert. Bitte antworten Sie nicht auf diese Nachricht.
        """
        assert detector.detect(email) == "german"

    def test_automated_email_english(self, detector):
        """Automated English system email."""
        email = """
        This is an automated confirmation. Your order has been successfully placed. 
        Order number: #12345
        
        This email was automatically generated. Please do not reply to this message.
        """
        assert detector.detect(email) == "english"

    def test_special_characters_german(self, detector):
        """German email with special characters and formatting."""
        email = """
        *** WICHTIG ***
        
        Sehr geehrte/r Kunde/Kundin,
        
        Ihre Rechnung für den Monat September ist verfügbar.
        Betrag: 149,99€
        
        Mit freundlichen Grüßen
        """
        assert detector.detect(email) == "german"

    def test_special_characters_english(self, detector):
        """English email with special characters and formatting."""
        email = """
        *** IMPORTANT ***
        
        Dear Customer,
        
        Your invoice for September is now available.
        Amount: $149.99
        
        Best regards
        """
        assert detector.detect(email) == "english"

    def test_multilingual_footer_german(self, detector):
        """German email with multilingual disclaimer."""
        email = """
        Vielen Dank für Ihre Bestellung.
        
        ---
        Disclaimer: This email may contain confidential information.
        Haftungsausschluss: Diese E-Mail kann vertrauliche Informationen enthalten.
        """
        assert detector.detect(email) == "german"

    def test_foreign_language_defaults_english(self, detector):
        """Non-German/English email should default to English."""
        french_email = "Bonjour, comment allez-vous? J'espère que vous allez bien."
        assert detector.detect(french_email) == "english"

        spanish_email = "Hola, ¿cómo estás? Espero que estés bien."
        assert detector.detect(spanish_email) == "english"


class TestRealWorldScenarios:
    """Test real-world email scenarios."""

    def test_out_of_office_german(self, detector):
        """German out-of-office reply."""
        email = """
        Abwesenheitsnotiz
        
        Vielen Dank für Ihre E-Mail. Ich bin bis zum 15. Oktober nicht im Büro 
        und habe keinen Zugriff auf meine E-Mails. In dringenden Fällen wenden 
        Sie sich bitte an kollege@example.de
        """
        assert detector.detect(email) == "german"

    def test_out_of_office_english(self, detector):
        """English out-of-office reply."""
        email = """
        Out of Office
        
        Thank you for your email. I am out of the office until October 15th 
        and will have no access to my emails. For urgent matters, please contact 
        colleague@example.com
        """
        assert detector.detect(email) == "english"

    def test_meeting_invitation_german(self, detector):
        """German meeting invitation."""
        email = """
        Betreff: Einladung zum Meeting - Projektbesprechung
        
        Hallo zusammen,
        
        hiermit lade ich euch zum wöchentlichen Projektmeeting ein.
        
        Datum: 5. Oktober 2025
        Uhrzeit: 14:00 - 15:00 Uhr
        Ort: Konferenzraum 3
        
        Bitte bestätigt eure Teilnahme.
        """
        assert detector.detect(email) == "german"

    def test_meeting_invitation_english(self, detector):
        """English meeting invitation."""
        email = """
        Subject: Meeting Invitation - Project Discussion
        
        Hello everyone,
        
        I would like to invite you to our weekly project meeting.
        
        Date: October 5, 2025
        Time: 2:00 PM - 3:00 PM
        Location: Conference Room 3
        
        Please confirm your attendance.
        """
        assert detector.detect(email) == "english"

    def test_invoice_german(self, detector):
        """German invoice email."""
        email = """
        Ihre Rechnung Nr. 2025-1234
        
        Sehr geehrte Damen und Herren,
        
        anbei erhalten Sie Ihre Rechnung für die erbrachten Dienstleistungen.
        
        Rechnungsbetrag: 1.250,00 EUR
        Fälligkeitsdatum: 31.10.2025
        
        Bitte überweisen Sie den Betrag auf das angegebene Konto.
        """
        assert detector.detect(email) == "german"

    def test_invoice_english(self, detector):
        """English invoice email."""
        email = """
        Your Invoice No. 2025-1234
        
        Dear Customer,
        
        Please find attached your invoice for services rendered.
        
        Invoice Amount: $1,250.00
        Due Date: October 31, 2025
        
        Please transfer the amount to the specified account.
        """
        assert detector.detect(email) == "english"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
