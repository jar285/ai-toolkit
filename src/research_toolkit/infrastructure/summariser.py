"""OpenAI summarisation adapter — implements SummarisationGateway.

Falls back to a simple extractive summary when no API key is available.
"""

from __future__ import annotations

import logging

from tenacity import retry, stop_after_attempt, wait_exponential

from research_toolkit.domain.ports import SummarisationGateway

logger = logging.getLogger("research_toolkit.infrastructure.summariser")


class OpenAISummariser(SummarisationGateway):
    """Use OpenAI chat completions for summarisation and scoring."""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        self._api_key = api_key
        self._model = model

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=5), reraise=True)
    async def summarise(self, text: str, *, query_context: str = "") -> str:
        import openai

        client = openai.AsyncOpenAI(api_key=self._api_key, timeout=15.0)
        prompt = (
            "You are a research assistant. Summarise the following text concisely, "
            "preserving key facts, figures, and conclusions.\n\n"
        )
        if query_context:
            prompt += f"Research context: {query_context}\n\n"
        prompt += f"Text:\n{text[:12_000]}"

        resp = await client.chat.completions.create(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.2,
        )
        return resp.choices[0].message.content or ""

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=5), reraise=True)
    async def score_confidence(self, text: str, *, query_context: str = "") -> float:
        import openai

        client = openai.AsyncOpenAI(api_key=self._api_key, timeout=15.0)
        prompt = (
            "Rate the following text on a scale from 0.0 to 1.0 for "
            "authority, accuracy, and relevance. "
            "Reply with ONLY a decimal number, nothing else.\n\n"
        )
        if query_context:
            prompt += f"Research context: {query_context}\n\n"
        prompt += f"Text:\n{text[:8_000]}"

        resp = await client.chat.completions.create(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=10,
            temperature=0.0,
        )
        raw = (resp.choices[0].message.content or "0.5").strip()
        try:
            score = float(raw)
            return max(0.0, min(1.0, score))
        except ValueError:
            logger.warning("Could not parse confidence score: %s — defaulting to 0.5", raw)
            return 0.5


class FallbackSummariser(SummarisationGateway):
    """Extractive fallback when no OpenAI key is configured.

    Uses HTML stripping, keyword relevance scoring, and sentence ranking
    to produce usable summaries without any AI API.
    """

    @staticmethod
    def _strip_html(text: str) -> str:
        """Remove HTML tags and collapse whitespace."""
        import re

        # Remove script/style blocks entirely
        text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.DOTALL | re.IGNORECASE)
        # Remove all remaining tags
        text = re.sub(r"<[^>]+>", " ", text)
        # Decode common entities
        for entity, char in [("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"),
                              ("&quot;", '"'), ("&#39;", "'"), ("&nbsp;", " ")]:
            text = text.replace(entity, char)
        # Collapse whitespace
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _rank_sentences(sentences: list[str], query_terms: list[str]) -> list[str]:
        """Rank sentences by keyword relevance and return top ones."""
        if not query_terms:
            return sentences[:7]

        scored = []
        for sent in sentences:
            lower = sent.lower()
            # Score: count of query terms that appear in the sentence
            hits = sum(1 for t in query_terms if t in lower)
            # Boost for longer, more informative sentences
            length_bonus = min(len(sent) / 200.0, 0.5)
            scored.append((hits + length_bonus, sent))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in scored[:7]]

    async def summarise(self, text: str, *, query_context: str = "") -> str:
        cleaned = self._strip_html(text)
        # Split on sentence boundaries
        raw_sentences = cleaned.replace("\n", " ").split(". ")
        sentences = [s.strip() for s in raw_sentences if len(s.strip()) > 20]
        if not sentences:
            return cleaned[:500]

        query_terms = [t.lower() for t in query_context.split() if len(t) > 2]
        top = self._rank_sentences(sentences, query_terms)
        return ". ".join(top).strip() + "."

    async def score_confidence(self, text: str, *, query_context: str = "") -> float:
        cleaned = self._strip_html(text)
        # Combine length heuristic with keyword relevance
        length_score = min(len(cleaned) / 5000, 0.4)

        # Keyword relevance: what fraction of query terms appear in the text
        if query_context:
            terms = [t.lower() for t in query_context.split() if len(t) > 2]
            if terms:
                lower_text = cleaned.lower()
                hits = sum(1 for t in terms if t in lower_text)
                relevance = hits / len(terms)
            else:
                relevance = 0.3
        else:
            relevance = 0.3

        # Final score: base 0.1 + length component + relevance component
        return round(min(0.1 + length_score + relevance * 0.5, 1.0), 2)
