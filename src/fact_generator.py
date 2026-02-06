"""
Historical fact generation using OpenAI GPT API.
Generates shocking/interesting historical facts for YouTube Shorts.
"""
import json
from dataclasses import dataclass
from typing import List
from openai import OpenAI


@dataclass
class GeneratedFact:
    """A generated historical fact with metadata."""

    hook: str  # Attention-grabbing first line
    fact_text: str  # The main fact content
    highlight_words: list[str]  # Words to highlight in color
    category: str  # e.g., "ancient history", "world war", "leaders"


@dataclass
class YouTubeMetadata:
    """Metadata for YouTube upload."""

    title: str  # Video title (max 100 chars)
    description: str  # Full description with hashtags
    tags: List[str]  # Discovery tags


class FactGenerator:
    """Generates historical facts using OpenAI GPT."""

    SYSTEM_PROMPT = """You are a viral content creator for YouTube Shorts about HISTORY. You create SHOCKING, MIND-BLOWING historical facts that make people stop scrolling.

Your facts should be:
1. SHOCKING or SURPRISING - things that make people say "wait, WHAT?!"
2. NOT TAUGHT IN SCHOOL - hidden history, dark secrets, surprising connections
3. VERY SHORT - must be readable in 5-8 seconds (max 30-45 words)
4. 100% HISTORICALLY ACCURATE - must be verifiable

You MUST respond with valid JSON in this exact format:
{
    "hook": "A 2-6 word attention grabber specific to the fact (end with colon)",
    "fact_text": "The actual fact in 2-3 SHORT sentences. Make it punchy and memorable.",
    "highlight_words": ["word1", "word2", "word3", "word4"],
    "category": "category_name"
}

For highlight_words: Pick 3-4 words that are most shocking/impactful.
For category: ancient history, medieval, world war, leaders, civilizations, events, science history, or other."""

    HISTORY_MATCH_PROMPT = """You are a viral content creator for YouTube Shorts about HISTORY.
Generate a MIND-BLOWING fact about: {topic}

The fact should make viewers STOP SCROLLING and think "I never knew that!"

PRIORITY - FACT TYPES (in order of preference):
1. HIDDEN HISTORY - things they didn't teach in school
2. DARK SECRETS - the disturbing truth behind historical events
3. MYTH-BUSTING - common historical beliefs that are WRONG
4. SHOCKING NUMBERS - death tolls, timelines, scale of events
5. IRONIC TWISTS - unexpected connections or outcomes
6. PERSONAL DETAILS - surprising facts about famous figures

HISTORICAL FACT EXAMPLES:
- "Cleopatra lived closer in time to the iPhone than to the building of the pyramids."
- "Oxford University is older than the Aztec Empire."
- "The fax machine was invented the same year people were traveling the Oregon Trail."
- "Napoleon wasn't actually short. He was 5'7\" - average for his time. British propaganda made it up."
- "The last guillotine execution in France was in 1977 - the same year Star Wars came out."
- "Vikings never wore horned helmets. That myth came from 19th century opera costumes."
- "Ancient Romans used crushed mouse brains as toothpaste."
- "Abraham Lincoln was a champion wrestler with a 299-1 record."

CRITICAL RULES:
1. Facts MUST be 100% historically accurate and verifiable
2. Focus SPECIFICALLY on the topic: {topic}
3. Make it surprising - NOT boring textbook facts everyone knows
4. 2-3 punchy sentences (30-45 words max)
5. Hook should be SPECIFIC to this historical topic
6. NEVER say "tag a friend" or ask questions

HOOK EXAMPLES (must be specific to the topic):
- "Napoleon wasn't short:" (specific to Napoleon)
- "Cleopatra's shocking timeline:" (specific to Cleopatra)
- "Vikings never had horns:" (specific to Vikings)
- "The pyramids are older than:" (specific to pyramids)
- "Lincoln was a wrestler:" (specific to Lincoln)
- "Romans brushed with mice:" (specific to Rome)

BAD HOOKS (too generic):
- "This is insane:"
- "You won't believe this:"
- "History teachers lied:"

You MUST respond with valid JSON only:
{{
    "hook": "A SHORT hook (2-6 words) specific to {topic}. End with colon.",
    "fact_text": "The historical fact in 2-3 sentences (30-45 words). No questions.",
    "highlight_words": ["word1", "word2", "word3", "word4"],
    "category": "category_name"
}}"""

    def __init__(self, api_key: str):
        self.client = OpenAI(api_key=api_key)

    def _clean_text(self, text: str) -> str:
        """Remove AI-style formatting like em dashes, fancy quotes, etc."""
        # Replace em dashes and en dashes with regular dashes
        text = text.replace("—", " - ")  # em dash
        text = text.replace("–", " - ")  # en dash
        # Replace fancy quotes with regular quotes
        text = text.replace(""", '"').replace(""", '"')
        text = text.replace("'", "'").replace("'", "'")
        # Remove double spaces that might result
        while "  " in text:
            text = text.replace("  ", " ")
        return text.strip()

    def generate_for_topic(self, topic: str) -> GeneratedFact:
        """Generate a historical fact for a specific topic."""
        prompt = self.HISTORY_MATCH_PROMPT.format(topic=topic)

        response = self.client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "You create viral YouTube Shorts about history. Always respond with valid JSON only. NEVER use em dashes (—) or en dashes (–). Use commas or periods instead.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.9,
            max_tokens=400,
        )

        content = response.choices[0].message.content

        # Handle potential markdown code blocks
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        data = json.loads(content.strip())

        return GeneratedFact(
            hook=self._clean_text(data["hook"]),
            fact_text=self._clean_text(data["fact_text"]),
            highlight_words=data["highlight_words"],
            category=data["category"],
        )

    METADATA_PROMPT = """Based on this historical fact, generate YouTube Shorts metadata that will maximize views and engagement.

Historical Topic: {topic}
Fact Hook: {hook}
Fact Text: {fact_text}
Category: {category}

RULES:
1. Title: MUST be under 70 characters, include 1 emoji, be curiosity-driving
2. Description: Include the fact and relevant hashtags (#Shorts #History are REQUIRED). Keep it short.
3. Tags: 8-12 relevant keywords for discovery (no hashtags, just words)

TITLE TIPS:
- Use numbers when possible ("99% of people don't know...")
- Create curiosity gap ("The truth about...")
- Reference the historical topic specifically
- Use power words (shocking, secret, hidden, truth, never)

Respond with JSON only:
{{
    "title": "Catchy title with emoji (under 70 chars)",
    "description": "Short description with hashtags",
    "tags": ["tag1", "tag2", "tag3", ...]
}}"""

    def generate_metadata(
        self,
        fact: GeneratedFact,
        topic: str = "",
    ) -> YouTubeMetadata:
        """Generate YouTube metadata for a historical fact."""
        prompt = self.METADATA_PROMPT.format(
            topic=topic,
            hook=fact.hook,
            fact_text=fact.fact_text,
            category=fact.category,
        )

        response = self.client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "You create viral YouTube metadata for history content. Respond with JSON only. No markdown.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=500,
        )

        content = response.choices[0].message.content

        # Handle markdown code blocks
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        data = json.loads(content.strip())

        # Ensure required elements
        title = data["title"][:100]  # YouTube limit
        description = data["description"]

        # Ensure required hashtags
        if "#Shorts" not in description:
            description = description.rstrip() + "\n\n#Shorts"
        if "#History" not in description:
            description = description.rstrip() + " #History"

        # Add subscribe CTA
        if "Subscribe" not in description:
            description += "\n\nSubscribe for more interesting facts!"

        return YouTubeMetadata(
            title=self._clean_text(title),
            description=description[:5000],  # YouTube limit
            tags=data.get("tags", [])[:30],
        )

    def generate(self, topic: str = None) -> GeneratedFact:
        """Generate a random historical fact, optionally about a topic."""
        if topic:
            return self.generate_for_topic(topic)

        # Generic historical fact
        user_prompt = "Generate a SHOCKING historical fact that will blow people's minds. Something they never learned in school."

        response = self.client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": self.SYSTEM_PROMPT + "\n\nNEVER use em dashes (—) or en dashes (–). Use commas or periods instead.",
                },
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.95,
            max_tokens=400,
        )

        content = response.choices[0].message.content

        # Handle potential markdown code blocks
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        data = json.loads(content.strip())

        return GeneratedFact(
            hook=self._clean_text(data["hook"]),
            fact_text=self._clean_text(data["fact_text"]),
            highlight_words=data["highlight_words"],
            category=data["category"],
        )
