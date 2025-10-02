from typing import Literal, Optional
import re


class LanguageDetector:

    GERMAN_CHARS = set("äöüßÄÖÜ")

    GERMAN_MARKERS = {
        "der",
        "die",
        "das",
        "und",
        "ist",
        "nicht",
        "auch",
        "sich",
        "ich",
        "sie",
        "aber",
        "eine",
        "einem",
        "einen",
        "eines",
        "wird",
        "wurde",
        "wurden",
        "können",
        "müssen",
        "sollten",
        "für",
        "über",
        "durch",
        "bei",
        "nach",
        "von",
        "zu",
        "vor",
        "werden",
        "sein",
        "haben",
        "dass",
        "mit",
        "aus",
        "auf",
    }

    ENGLISH_MARKERS = {
        "the",
        "and",
        "is",
        "are",
        "was",
        "were",
        "have",
        "has",
        "will",
        "would",
        "could",
        "should",
        "can",
        "may",
        "might",
        "this",
        "that",
        "these",
        "those",
        "with",
        "from",
        "about",
        "been",
        "being",
        "which",
        "there",
        "their",
        "what",
        "when",
    }

    def __init__(self, use_spacy: bool = True, use_fasttext: bool = True):
        self._spacy_available = False
        self._langdetect_available = False
        self._fasttext_available = False

        if use_spacy:
            try:
                import spacy
                from spacy.language import Language

                try:
                    self._nlp_de = spacy.load("de_core_news_sm")
                    self._spacy_available = True
                except OSError:
                    pass

                try:
                    self._nlp_en = spacy.load("en_core_web_sm")
                    self._spacy_available = self._spacy_available and True
                except OSError:
                    self._spacy_available = False

            except ImportError:
                pass

        try:
            from langdetect import detect, LangDetectException, DetectorFactory

            DetectorFactory.seed = 0
            self._detect = detect
            self._LangDetectException = LangDetectException
            self._langdetect_available = True
        except ImportError:
            pass

    def _detect_with_spacy(self, text: str) -> Optional[Literal["german", "english"]]:
        if not self._spacy_available or len(text.split()) < 3:
            return None

        try:
            doc_de = self._nlp_de(text[:1000])
            doc_en = self._nlp_en(text[:1000])

            de_score = sum(
                [
                    len([ent for ent in doc_de.ents]),
                    len([token for token in doc_de if token.pos_ != "X"]),
                    len([token for token in doc_de if token.dep_ != "dep"]),
                ]
            )

            en_score = sum(
                [
                    len([ent for ent in doc_en.ents]),
                    len([token for token in doc_en if token.pos_ != "X"]),
                    len([token for token in doc_en if token.dep_ != "dep"]),
                ]
            )

            if abs(de_score - en_score) > len(text.split()) * 0.5:
                return "german" if de_score > en_score else "english"

        except Exception:
            pass

        return None

    def _detect_with_langdetect(
        self, text: str
    ) -> Optional[Literal["german", "english"]]:
        if not self._langdetect_available:
            return None

        try:
            lang_code = self._detect(text)
            if lang_code == "de":
                return "german"
            elif lang_code == "en":
                return "english"
        except Exception:
            pass

        return None

    def _detect_with_heuristics(self, text: str) -> Literal["german", "english"]:
        if any(char in text for char in self.GERMAN_CHARS):
            return "german"

        words = re.findall(r"\b\w+\b", text.lower())
        if not words:
            return "english"

        german_score = sum(1 for word in words if word in self.GERMAN_MARKERS)
        english_score = sum(1 for word in words if word in self.ENGLISH_MARKERS)

        if german_score > english_score:
            return "german"

        return "english"

    def detect(self, text: str, verbose: bool = False) -> Literal["german", "english"]:
        if not text or not text.strip():
            return "english"

        text = text.strip()

        votes = {}

        if len(text.split()) >= 5:
            result = self._detect_with_spacy(text)
            if result:
                votes["spacy"] = result
                if verbose:
                    print(f"spaCy detected: {result}")

        result = self._detect_with_langdetect(text)
        if result:
            votes["langdetect"] = result
            if verbose:
                print(f"langdetect detected: {result}")

        if votes:
            german_votes = sum(1 for v in votes.values() if v == "german")
            english_votes = sum(1 for v in votes.values() if v == "english")

            if german_votes > english_votes:
                if verbose:
                    print(f"Final decision: german ({german_votes} votes)")
                return "german"
            elif english_votes > german_votes:
                if verbose:
                    print(f"Final decision: english ({english_votes} votes)")
                return "english"

        result = self._detect_with_heuristics(text)
        if verbose:
            print(f"Heuristics detected: {result}")
        return result

    def is_german(self, text: str) -> bool:
        return self.detect(text) == "german"

    def is_english(self, text: str) -> bool:
        return self.detect(text) == "english"

    def get_available_methods(self) -> list[str]:
        methods = []
        if self._spacy_available:
            methods.append("spacy")
        if self._fasttext_available:
            methods.append("fasttext")
        if self._langdetect_available:
            methods.append("langdetect")
        methods.append("heuristics")
        return methods


if __name__ == "__main__":
    detector = LanguageDetector()

    print("Available detection methods:", detector.get_available_methods())
    print("\n" + "=" * 60 + "\n")

    test_cases = [
        "Hello, how are you today?",
        "Guten Tag, wie geht es Ihnen?",
        "The quick brown fox jumps over the lazy dog.",
        "Der schnelle braune Fuchs springt über den faulen Hund.",
        "This is a comprehensive test of the language detection system.",
        "Das ist ein umfassender Test des Spracherkennungssystems.",
        "Machine learning models are trained on large datasets.",
        "Maschinelle Lernmodelle werden auf großen Datensätzen trainiert.",
        "Ich möchte einen Kaffee bestellen.",
        "I would like to order a coffee.",
        "Bonjour, comment allez-vous?",  # French -> defaults to English
        "こんにちは",  # Japanese -> defaults to English
    ]

    for text in test_cases:
        result = detector.detect(text, verbose=False)
        print(f"{result.upper():8} | {text[:50]}")
