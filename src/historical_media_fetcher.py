"""
Historical media fetcher using Internet Archive and Wikimedia Commons.
Fetches public domain videos and images for historical content.
"""
import json
import random
import re
import time
import requests
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, List
from urllib.parse import quote, urlparse


@dataclass
class HistoricalMedia:
    """Metadata for fetched historical media."""
    path: Path
    url: str
    media_type: str  # "video" or "image"
    duration: int    # For videos, or 0 for images
    width: int
    height: int
    source: str      # "archive_org" or "wikimedia"
    title: str       # Original title/description
    topic: str       # The historical topic this relates to


# Curated list of historical topics
HISTORICAL_TOPICS = [
    # World Leaders & Politicians
    "Julius Caesar", "Cleopatra", "Napoleon Bonaparte", "Winston Churchill",
    "Abraham Lincoln", "Alexander the Great", "Genghis Khan", "Queen Victoria",
    "Franklin D Roosevelt", "Adolf Hitler", "Joseph Stalin", "Theodore Roosevelt",
    "John F Kennedy", "Martin Luther King", "Mahatma Gandhi", "Nelson Mandela",

    # Ancient Civilizations
    "Ancient Egypt", "Roman Empire", "Ancient Greece", "Aztec Empire",
    "Mayan civilization", "Persian Empire", "Ottoman Empire", "Byzantine Empire",
    "Ancient Rome", "Pharaohs of Egypt", "Spartans", "Vikings",

    # Major Wars & Conflicts
    "World War I", "World War II", "American Civil War", "French Revolution",
    "Russian Revolution", "Cold War", "Vietnam War", "Napoleonic Wars",
    "Battle of Gettysburg", "Battle of Waterloo", "Normandy invasion",

    # Historical Events
    "D-Day 1944", "Pearl Harbor attack", "Moon landing 1969", "Fall of Berlin Wall",
    "Titanic sinking", "Black Death plague", "Industrial Revolution", "Renaissance",
    "Signing Declaration of Independence", "Boston Tea Party", "Hiroshima atomic bomb",

    # Famous Historical Figures
    "Leonardo da Vinci", "Albert Einstein", "Marie Curie", "Nikola Tesla",
    "Galileo Galilei", "Christopher Columbus", "Marco Polo", "Joan of Arc",
    "Isaac Newton", "Charles Darwin", "Benjamin Franklin", "William Shakespeare",

    # Ancient Wonders & Places
    "Great Pyramids of Giza", "Colosseum Rome", "Great Wall of China",
    "Machu Picchu", "Stonehenge", "Parthenon Athens", "Pompeii",
]

# Topics that should prefer images (pre-film era)
IMAGE_PREFERRED_TOPICS = [
    "Ancient Egypt", "Roman Empire", "Ancient Greece", "Aztec Empire",
    "Mayan civilization", "Persian Empire", "Byzantine Empire", "Vikings",
    "Julius Caesar", "Cleopatra", "Alexander the Great", "Genghis Khan",
    "Leonardo da Vinci", "Galileo Galilei", "Christopher Columbus", "Marco Polo",
    "Joan of Arc", "Isaac Newton", "William Shakespeare", "Spartans",
    "Great Pyramids", "Colosseum", "Parthenon", "Stonehenge", "Pompeii",
    "Renaissance", "Black Death", "Pharaohs",
]

# Search query mappings for better Archive.org results
ARCHIVE_SEARCH_MAPPINGS = {
    "World War II": "world war 2 OR ww2 OR wwii",
    "World War I": "world war 1 OR ww1 OR wwi OR great war",
    "Winston Churchill": "churchill",
    "Franklin D Roosevelt": "roosevelt OR fdr",
    "D-Day 1944": "d-day OR normandy 1944",
    "Pearl Harbor attack": "pearl harbor 1941",
    "Moon landing 1969": "apollo 11 OR moon landing",
    "Adolf Hitler": "hitler",
    "Cold War": "cold war OR soviet",
    "Vietnam War": "vietnam war",
    "John F Kennedy": "kennedy OR jfk",
    "Martin Luther King": "martin luther king OR mlk",
    "Hiroshima atomic bomb": "hiroshima OR atomic bomb 1945",
}


class ArchiveOrgClient:
    """Internet Archive API client for historical videos."""

    SEARCH_URL = "https://archive.org/advancedsearch.php"
    METADATA_URL = "https://archive.org/metadata"
    DOWNLOAD_URL = "https://archive.org/download"

    # Preferred collections for historical content
    PREFERRED_COLLECTIONS = [
        "prelinger",              # Prelinger Archives - historical films
        "newsandpublicaffairs",   # News footage
        "opensource_movies",      # Public domain films
        "wwii",                   # WWII specific
        "democracy_now_vid",      # Historical documentaries
    ]

    # Valid video formats (in priority order)
    VALID_FORMATS = [".mp4", "h.264", "MPEG4", "512Kb MPEG4", ".ogv"]

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # Words that indicate non-historical content to filter out
    EXCLUDE_WORDS = [
        "game", "gameplay", "playthrough", "speedrun", "let's play",
        "anime", "cartoon", "animation", "music video", "concert",
        "tutorial", "how to", "review", "unboxing", "vlog",
        "fantasy", "minecraft", "pokemon", "mario", "zelda",
    ]

    def search(self, query: str, max_results: int = 30) -> List[dict]:
        """Search Archive.org for historical videos."""
        # Build search query - focus on documentary/newsreel content
        # If query contains OR, don't wrap in quotes (it's already a complex query)
        if " OR " in query:
            search_query = f'({query}) AND mediatype:movies'
        else:
            search_query = f'"{query}" AND mediatype:movies'

        params = {
            "q": search_query,
            "output": "json",
            "rows": max_results * 2,  # Get extra to filter
            "fl[]": ["identifier", "title", "description", "year", "downloads"],
            "sort[]": "year asc",  # Oldest first (more likely historical)
        }

        try:
            response = requests.get(self.SEARCH_URL, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            results = data.get("response", {}).get("docs", [])

            # Filter out non-historical content
            filtered = []
            for r in results:
                title = (r.get("title") or "").lower()
                desc = (r.get("description") or "").lower()
                combined = title + " " + desc

                # Skip if contains exclusion words
                if any(word in combined for word in self.EXCLUDE_WORDS):
                    continue

                # Prefer items with year before 1990 (more likely historical)
                year = r.get("year")
                if year and str(year).isdigit() and int(year) < 1990:
                    filtered.insert(0, r)  # Prioritize older content
                else:
                    filtered.append(r)

            filtered = filtered[:max_results]
            print(f"    Archive.org: Found {len(filtered)} results for '{query}'")
            return filtered

        except Exception as e:
            print(f"    Archive.org search error: {e}")
            return []

    def get_video_url(self, identifier: str) -> Optional[tuple]:
        """Get downloadable video URL from item identifier.

        Returns: (video_url, filename) or None
        """
        try:
            response = requests.get(f"{self.METADATA_URL}/{identifier}", timeout=30)
            response.raise_for_status()
            metadata = response.json()

            files = metadata.get("files", [])

            # Find best video file
            for fmt in self.VALID_FORMATS:
                for f in files:
                    name = f.get("name", "")
                    file_format = f.get("format", "")
                    if fmt in name.lower() or fmt.lower() in file_format.lower():
                        # Skip very large files (>100MB) or very small (<1MB)
                        size = int(f.get("size", 0))
                        if 1_000_000 < size < 100_000_000:
                            video_url = f"{self.DOWNLOAD_URL}/{identifier}/{name}"
                            return (video_url, name)

            return None

        except Exception as e:
            print(f"    Error getting video URL: {e}")
            return None

    def download(self, video_url: str, filename: str) -> Optional[Path]:
        """Download video from Archive.org."""
        # Create safe filename
        safe_name = re.sub(r'[^\w\-.]', '_', filename)
        cache_path = self.cache_dir / f"archive_{safe_name}"

        # Check cache
        if cache_path.exists():
            print(f"    Using cached: {cache_path.name}")
            return cache_path

        try:
            print(f"    Downloading from Archive.org...")
            response = requests.get(video_url, stream=True, timeout=120)
            response.raise_for_status()

            with open(cache_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            print(f"    Downloaded: {cache_path.name}")
            return cache_path

        except Exception as e:
            print(f"    Download error: {e}")
            if cache_path.exists():
                cache_path.unlink()
            return None


class WikimediaClient:
    """Wikimedia Commons API client for historical images."""

    API_URL = "https://commons.wikimedia.org/w/api.php"

    # Required User-Agent for Wikimedia API (must identify as a bot/app)
    HEADERS = {
        "User-Agent": "IncredibleHistoryFactsBot/1.0 (https://github.com/damaza0/incredible-history-facts; damaza0@github.com) python-requests/2.31"
    }

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def search(self, query: str, limit: int = 20) -> List[dict]:
        """Search Wikimedia Commons for historical images."""
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"{query}",  # Search term
            "gsrlimit": limit,
            "gsrnamespace": "6",  # File namespace only
            "prop": "imageinfo",
            "iiprop": "url|size",
            "iiurlwidth": 1920,  # Request resized version
            "format": "json",
        }

        try:
            response = requests.get(self.API_URL, params=params, headers=self.HEADERS, timeout=30)
            response.raise_for_status()
            data = response.json()

            pages = data.get("query", {}).get("pages", {})
            results = list(pages.values())

            # Filter for usable images
            valid_results = []
            for r in results:
                info = r.get("imageinfo", [{}])[0]
                width = info.get("width", 0)
                height = info.get("height", 0)
                # Only use images that are large enough and roughly portrait or square
                if width >= 800 and height >= 600:
                    valid_results.append(r)

            print(f"    Wikimedia: Found {len(valid_results)} usable images for '{query}'")
            return valid_results

        except Exception as e:
            print(f"    Wikimedia search error: {e}")
            return []

    def download(self, image_info: dict) -> Optional[Path]:
        """Download image from Wikimedia Commons."""
        try:
            info = image_info.get("imageinfo", [{}])[0]

            # Prefer the resized thumbnail URL if available
            image_url = info.get("thumburl") or info.get("url")
            if not image_url:
                return None

            # Create safe filename
            title = image_info.get("title", "image").replace("File:", "")
            safe_name = re.sub(r'[^\w\-.]', '_', title)[:50]
            ext = Path(urlparse(image_url).path).suffix or ".jpg"
            cache_path = self.cache_dir / f"wiki_{safe_name}{ext}"

            # Check cache
            if cache_path.exists():
                print(f"    Using cached: {cache_path.name}")
                return cache_path

            print(f"    Downloading from Wikimedia...")
            response = requests.get(image_url, stream=True, timeout=60, headers=self.HEADERS)
            response.raise_for_status()

            with open(cache_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            print(f"    Downloaded: {cache_path.name}")
            return cache_path

        except Exception as e:
            print(f"    Wikimedia download error: {e}")
            return None


class HistoricalMediaFetcher:
    """Fetches historical media from multiple sources."""

    def __init__(self, cache_dir: Path):
        self.video_cache = cache_dir / "videos"
        self.image_cache = cache_dir / "images"
        self.archive_client = ArchiveOrgClient(self.video_cache)
        self.wikimedia_client = WikimediaClient(self.image_cache)
        self.used_topics = set()

    def get_random_topic(self) -> str:
        """Get a random historical topic, avoiding recent repeats."""
        available = [t for t in HISTORICAL_TOPICS if t not in self.used_topics]

        # Reset if we've used most topics
        if len(available) < 5:
            self.used_topics.clear()
            available = HISTORICAL_TOPICS.copy()

        topic = random.choice(available)
        self.used_topics.add(topic)
        return topic

    def _should_prefer_images(self, topic: str) -> bool:
        """Check if topic should prefer images (pre-film era)."""
        topic_lower = topic.lower()
        for img_topic in IMAGE_PREFERRED_TOPICS:
            if img_topic.lower() in topic_lower or topic_lower in img_topic.lower():
                return True
        return False

    def _get_search_query(self, topic: str) -> str:
        """Get optimized search query for topic."""
        # Check for specific mapping
        for key, query in ARCHIVE_SEARCH_MAPPINGS.items():
            if key.lower() in topic.lower() or topic.lower() in key.lower():
                return query
        return topic

    def fetch_for_topic(self, topic: str, prefer_video: bool = True) -> Optional[HistoricalMedia]:
        """
        Fetch media for a historical topic.

        Strategy:
        1. If modern topic (20th century+), try Archive.org for video
        2. If ancient/pre-film topic, go straight to Wikimedia images
        3. Fall back to Wikimedia if no video found
        """
        print(f"  Searching for: {topic}")

        # Check if this topic should prefer images
        should_use_images = self._should_prefer_images(topic)

        # Try Archive.org for video (unless pre-film era topic)
        if not should_use_images and prefer_video:
            media = self._try_archive_org(topic)
            if media:
                return media

        # Fall back to Wikimedia images
        media = self._try_wikimedia(topic)
        if media:
            return media

        # Last resort: try Archive.org even for ancient topics
        if should_use_images:
            media = self._try_archive_org(topic)
            if media:
                return media

        print(f"    No media found for '{topic}'")
        return None

    def _try_archive_org(self, topic: str) -> Optional[HistoricalMedia]:
        """Try to fetch video from Archive.org."""
        search_query = self._get_search_query(topic)
        results = self.archive_client.search(search_query)

        # Try each result until we find a downloadable video
        for result in results[:10]:  # Limit attempts
            identifier = result.get("identifier")
            title = result.get("title", "Historical footage")

            video_info = self.archive_client.get_video_url(identifier)
            if video_info:
                video_url, filename = video_info
                video_path = self.archive_client.download(video_url, filename)

                if video_path and video_path.exists():
                    # Get video duration using moviepy (lazy import)
                    try:
                        from moviepy import VideoFileClip
                        with VideoFileClip(str(video_path)) as clip:
                            duration = int(clip.duration)
                            width = clip.size[0]
                            height = clip.size[1]
                    except Exception:
                        duration = 30  # Assume 30s if can't read
                        width = 1920
                        height = 1080

                    return HistoricalMedia(
                        path=video_path,
                        url=video_url,
                        media_type="video",
                        duration=duration,
                        width=width,
                        height=height,
                        source="archive_org",
                        title=title,
                        topic=topic,
                    )

        return None

    def _try_wikimedia(self, topic: str) -> Optional[HistoricalMedia]:
        """Try to fetch image from Wikimedia Commons."""
        results = self.wikimedia_client.search(topic)

        # Try each result until we find a downloadable image
        for result in results[:5]:  # Limit attempts
            image_path = self.wikimedia_client.download(result)

            if image_path and image_path.exists():
                info = result.get("imageinfo", [{}])[0]
                title = result.get("title", "Historical image").replace("File:", "")

                return HistoricalMedia(
                    path=image_path,
                    url=info.get("url", ""),
                    media_type="image",
                    duration=0,
                    width=info.get("width", 1920),
                    height=info.get("height", 1080),
                    source="wikimedia",
                    title=title,
                    topic=topic,
                )

        return None

    def fetch_random(self, prefer_video: bool = True) -> Optional[HistoricalMedia]:
        """Fetch media for a random historical topic."""
        # Try up to 3 topics
        for _ in range(3):
            topic = self.get_random_topic()
            media = self.fetch_for_topic(topic, prefer_video)
            if media:
                return media

        return None
