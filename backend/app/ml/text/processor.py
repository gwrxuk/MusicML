"""Text processing pipeline for NLP tasks."""

import re
from typing import Optional

import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)


class TextProcessor:
    """Process text for NLP analysis."""

    def __init__(self):
        self._nlp = None
        self._keyword_extractor = None

    @property
    def nlp(self):
        """Lazy load spaCy model."""
        if self._nlp is None:
            import spacy
            try:
                self._nlp = spacy.load("en_core_web_sm")
            except OSError:
                # Download model if not available
                import subprocess
                subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"])
                self._nlp = spacy.load("en_core_web_sm")
        return self._nlp

    def extract_keywords(
        self,
        text: str,
        max_keywords: int = 20,
    ) -> list[str]:
        """Extract keywords from text using NLP."""
        doc = self.nlp(text)

        # Extract nouns and proper nouns
        keywords = set()
        for token in doc:
            if token.pos_ in ["NOUN", "PROPN"] and not token.is_stop:
                keywords.add(token.lemma_.lower())

        # Extract noun chunks
        for chunk in doc.noun_chunks:
            if len(chunk.text.split()) <= 3:
                keywords.add(chunk.text.lower())

        # Sort by frequency in text
        keyword_list = list(keywords)
        keyword_freq = {kw: text.lower().count(kw) for kw in keyword_list}
        keyword_list.sort(key=lambda x: keyword_freq[x], reverse=True)

        return keyword_list[:max_keywords]

    def extract_named_entities(self, text: str) -> list[dict]:
        """Extract named entities from text."""
        doc = self.nlp(text)

        entities = []
        for ent in doc.ents:
            entities.append(
                {
                    "text": ent.text,
                    "label": ent.label_,
                    "start": ent.start_char,
                    "end": ent.end_char,
                }
            )

        logger.info("Extracted named entities", count=len(entities))
        return entities

    def analyze_sentiment(self, text: str) -> dict:
        """Analyze sentiment of text."""
        # Simple rule-based sentiment
        # In production, use a proper sentiment model
        doc = self.nlp(text)

        positive_words = {
            "good", "great", "excellent", "amazing", "wonderful", "fantastic",
            "awesome", "love", "beautiful", "best", "happy", "fun", "enjoy",
            "perfect", "brilliant", "outstanding", "superb", "impressive",
        }
        negative_words = {
            "bad", "terrible", "awful", "horrible", "worst", "hate", "boring",
            "disappointing", "poor", "ugly", "sad", "angry", "annoying",
            "frustrating", "mediocre", "waste", "problem", "issue",
        }

        tokens = [token.lemma_.lower() for token in doc if not token.is_stop]

        positive_count = sum(1 for t in tokens if t in positive_words)
        negative_count = sum(1 for t in tokens if t in negative_words)
        total = positive_count + negative_count

        if total == 0:
            return {"sentiment": "neutral", "score": 0.5}

        score = positive_count / total

        if score > 0.6:
            sentiment = "positive"
        elif score < 0.4:
            sentiment = "negative"
        else:
            sentiment = "neutral"

        return {
            "sentiment": sentiment,
            "score": score,
            "positive_count": positive_count,
            "negative_count": negative_count,
        }

    def summarize(
        self,
        text: str,
        max_sentences: int = 3,
    ) -> str:
        """Generate extractive summary of text."""
        doc = self.nlp(text)
        sentences = list(doc.sents)

        if len(sentences) <= max_sentences:
            return text

        # Score sentences based on keyword frequency
        word_freq = {}
        for token in doc:
            if not token.is_stop and not token.is_punct:
                word = token.lemma_.lower()
                word_freq[word] = word_freq.get(word, 0) + 1

        sentence_scores = []
        for sent in sentences:
            score = sum(
                word_freq.get(token.lemma_.lower(), 0)
                for token in sent
                if not token.is_stop and not token.is_punct
            )
            # Normalize by sentence length
            score = score / (len(sent) + 1)
            sentence_scores.append((sent, score))

        # Sort by score and take top sentences
        sentence_scores.sort(key=lambda x: x[1], reverse=True)
        top_sentences = sentence_scores[:max_sentences]

        # Sort by original order
        top_sentences.sort(key=lambda x: x[0].start)

        summary = " ".join(str(sent) for sent, _ in top_sentences)
        return summary

    def clean_transcription(self, text: str) -> str:
        """Clean and normalize transcription text."""
        # Remove multiple spaces
        text = re.sub(r"\s+", " ", text)

        # Remove filler words (common in speech)
        fillers = ["um", "uh", "er", "ah", "like", "you know", "basically"]
        for filler in fillers:
            text = re.sub(rf"\b{filler}\b", "", text, flags=re.IGNORECASE)

        # Normalize punctuation
        text = re.sub(r"\s+([.,!?])", r"\1", text)

        # Remove extra spaces
        text = re.sub(r"\s+", " ", text).strip()

        return text

    def detect_language(self, text: str) -> dict:
        """Detect the language of text."""
        # Simple heuristic using character patterns
        # In production, use langdetect or similar
        try:
            from langdetect import detect, detect_langs

            lang = detect(text)
            langs = detect_langs(text)

            return {
                "language": lang,
                "confidence": langs[0].prob if langs else 0.0,
                "alternatives": [
                    {"lang": l.lang, "prob": l.prob}
                    for l in langs[1:3]
                ],
            }
        except Exception:
            return {"language": "en", "confidence": 0.5, "alternatives": []}

    def extract_topics(
        self,
        text: str,
        num_topics: int = 5,
    ) -> list[str]:
        """Extract main topics from text."""
        doc = self.nlp(text)

        # Use noun chunks as topic candidates
        topic_candidates = {}
        for chunk in doc.noun_chunks:
            topic = chunk.root.lemma_.lower()
            if len(topic) > 2 and not chunk.root.is_stop:
                topic_candidates[topic] = topic_candidates.get(topic, 0) + 1

        # Sort by frequency
        topics = sorted(topic_candidates.items(), key=lambda x: x[1], reverse=True)
        return [topic for topic, _ in topics[:num_topics]]

    def generate_tags(
        self,
        title: str,
        description: Optional[str] = None,
        transcription: Optional[str] = None,
        max_tags: int = 10,
    ) -> list[str]:
        """Generate tags from video metadata and transcription."""
        # Combine all text
        texts = [title]
        if description:
            texts.append(description)
        if transcription:
            texts.append(transcription[:2000])  # Limit transcription length

        combined = " ".join(texts)

        # Extract keywords
        keywords = self.extract_keywords(combined, max_keywords=max_tags * 2)

        # Extract named entities
        entities = self.extract_named_entities(combined)
        entity_texts = [
            e["text"].lower()
            for e in entities
            if e["label"] in ["PERSON", "ORG", "GPE", "EVENT", "PRODUCT"]
        ]

        # Combine and deduplicate
        tags = list(dict.fromkeys(keywords + entity_texts))

        return tags[:max_tags]

