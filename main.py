#!/usr/bin/env python3
"""
Incredible History Facts - YouTube Shorts Generator

CLI interface for generating viral YouTube Shorts with historical facts.
Uses Internet Archive and Wikimedia Commons for public domain historical media.
"""
import sys
import random
from pathlib import Path
from datetime import datetime

import click

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import settings
from src.fact_generator import FactGenerator
from src.historical_media_fetcher import HistoricalMediaFetcher, HISTORICAL_TOPICS
from src.text_renderer import TextRenderer
from src.music_manager import MusicManager
from src.video_composer import VideoComposer


@click.group()
def cli():
    """Incredible History Facts - YouTube Shorts Generator.

    Generate viral YouTube Shorts featuring fascinating historical facts
    with public domain footage and images.
    """
    pass


@cli.command()
def check():
    """Check configuration and dependencies."""
    click.echo("Checking configuration...\n")

    # Check API keys
    checks = [
        ("OpenAI API Key", bool(settings.openai_api_key), "Required"),
    ]

    all_ok = True
    for name, ok, note in checks:
        if ok:
            status = click.style("OK", fg="green")
        else:
            status = click.style("MISSING", fg="red")
            if "Required" in note:
                all_ok = False
        click.echo(f"  {name}: {status} ({note})")

    # Check directories
    click.echo("\nChecking directories...")
    for name, dir_path in [
        ("Video cache", settings.video_cache_dir),
        ("Image cache", settings.image_cache_dir),
        ("Music cache", settings.music_cache_dir),
        ("Output", settings.output_dir),
    ]:
        dir_path.mkdir(parents=True, exist_ok=True)
        click.echo(f"  {name}: {click.style('OK', fg='green')} ({dir_path})")

    # Check logo
    click.echo("\nChecking assets...")
    if settings.logo_path.exists():
        click.echo(f"  Logo: {click.style('OK', fg='green')} ({settings.logo_path})")
    else:
        click.echo(f"  Logo: {click.style('MISSING', fg='yellow')} ({settings.logo_path})")

    # Check FFmpeg
    click.echo("\nChecking FFmpeg...")
    import subprocess

    try:
        result = subprocess.run(
            ["ffmpeg", "-version"], capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            version = result.stdout.split("\n")[0]
            click.echo(f"  FFmpeg: {click.style('OK', fg='green')} ({version[:50]})")
        else:
            click.echo(f"  FFmpeg: {click.style('ERROR', fg='red')}")
            all_ok = False
    except Exception:
        click.echo(f"  FFmpeg: {click.style('NOT FOUND', fg='red')} (required for video encoding)")
        all_ok = False

    click.echo()
    if all_ok:
        click.echo(click.style("All checks passed! Ready to generate videos.", fg="green"))
    else:
        click.echo(click.style("Some checks failed. Please fix the issues above.", fg="red"))
        click.echo("\nTo get started:")
        click.echo("  1. Copy .env.example to .env")
        click.echo("  2. Add your OPENAI_API_KEY to .env")


@cli.command()
@click.option("--topic", "-t", default=None, help="Historical topic (e.g., 'Julius Caesar', 'WWII')")
@click.option("--duration", "-d", default=8, help="Video duration in seconds (default: 8)")
@click.option("--no-music", is_flag=True, default=False, help="Generate without background music")
@click.option("--output", "-o", default=None, help="Output filename")
def generate(topic, duration, no_music, output):
    """Generate a new YouTube Short with a historical fact."""

    # Validate configuration
    errors = settings.validate()
    if errors:
        for error in errors:
            click.echo(click.style(f"Error: {error}", fg="red"))
        click.echo("\nRun 'python main.py check' for setup instructions.")
        return

    click.echo(click.style("\n=== Incredible History Facts Generator ===\n", fg="cyan", bold=True))

    # Step 1: Select topic and fetch historical media
    click.echo("1. Finding historical media...")
    fetcher = HistoricalMediaFetcher(settings.cache_dir)

    if not topic:
        topic = fetcher.get_random_topic()

    media = fetcher.fetch_for_topic(topic)

    if not media:
        click.echo(click.style(f"   No media found for '{topic}'. Trying another topic...", fg="yellow"))
        # Try a different topic
        for _ in range(3):
            topic = fetcher.get_random_topic()
            media = fetcher.fetch_for_topic(topic)
            if media:
                break

    if not media:
        click.echo(click.style("   Failed to fetch historical media. Try again.", fg="red"))
        return

    click.echo(f"   Topic: {click.style(topic, fg='cyan')}")
    click.echo(f"   Media: {media.media_type} from {media.source}")
    click.echo(f"   Title: {media.title[:60]}...")

    # Step 2: Generate fact that matches the topic
    click.echo("\n2. Generating historical fact...")
    fact_gen = FactGenerator(settings.openai_api_key)
    fact = fact_gen.generate_for_topic(topic)

    click.echo(f"   Hook: {click.style(fact.hook, fg='yellow')}")
    click.echo(f"   Fact: {fact.fact_text}")
    click.echo(f"   Highlights: {', '.join(fact.highlight_words)}")
    click.echo(f"   Category: {fact.category}")

    # Step 3: Get music
    music_track = None
    if not no_music:
        click.echo("\n3. Getting background music...")
        music_mgr = MusicManager("", settings.music_cache_dir)

        # Check for YouTube Audio Library tracks first
        if settings.yt_music_dir.exists():
            mp3_files = list(settings.yt_music_dir.glob("*.mp3"))
            if mp3_files:
                selected_track = random.choice(mp3_files)
                music_track = music_mgr.get_local_track(selected_track)
                click.echo(f"   Track: {click.style(music_track.title, fg='magenta')}")
                click.echo(f"   Source: {click.style('YouTube Audio Library', fg='cyan')}")

        # Fallback to Kevin MacLeod tracks
        if not music_track:
            music_track = music_mgr.get_random_track(min_duration=duration)
            if music_track and music_track.path:
                click.echo(f"   Track: {click.style(music_track.title, fg='magenta')}")
                click.echo(f"   Artist: {music_track.artist}")
    else:
        click.echo("\n3. Skipping music (--no-music flag)")

    # Step 4: Render text with branding
    click.echo("\n4. Rendering text overlay with branding...")
    renderer = TextRenderer(
        height=990,
        font_size_hook=settings.font_size_hook,
        font_size_fact=settings.font_size_fact,
        text_color=settings.text_color,
        bg_color=settings.bg_color,
        logo_path=settings.logo_path,
        channel_name=settings.channel_name,
        channel_handle=settings.channel_handle,
    )
    click.echo(f"   Channel: {settings.channel_name}")
    click.echo(f"   Highlight color: RGB{renderer.highlight_color}")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    text_image_path = settings.output_dir / f"_temp_text_{timestamp}.png"
    renderer.render(fact.hook, fact.fact_text, fact.highlight_words, text_image_path)
    click.echo("   Text image created")

    # Step 5: Compose video
    click.echo("\n5. Composing final video...")
    composer = VideoComposer(
        width=settings.video_width,
        height=settings.video_height,
        duration=duration,
    )

    if output:
        output_path = Path(output)
    else:
        safe_category = fact.category.replace("/", "_").replace(" ", "_").replace(":", "")
        output_path = settings.output_dir / f"history_{safe_category}_{timestamp}.mp4"

    music_path = music_track.path if music_track else None

    # Use appropriate composition method based on media type
    if media.media_type == "video":
        composer.compose(text_image_path, media.path, output_path, music_path)
    else:
        # Use Ken Burns effect for images
        composer.compose_from_image(text_image_path, media.path, output_path, music_path)

    # Cleanup temp files
    if text_image_path.exists():
        text_image_path.unlink()

    # Final output
    click.echo(click.style("\n=== Video Generated Successfully! ===\n", fg="green", bold=True))
    click.echo(f"Output: {click.style(str(output_path), fg='cyan')}")
    click.echo(f"Duration: {duration} seconds")
    click.echo(f"Resolution: {settings.video_width}x{settings.video_height}")

    if music_track and music_track.path:
        click.echo(f"\n{click.style('Music Credit (for YouTube description):', fg='yellow')}")
        click.echo(f"  {music_track.title} by {music_track.artist}")
        click.echo(f"  Source: {music_track.source_url}")


@cli.command()
@click.option("--topic", "-t", default=None, help="Historical topic")
@click.option("--duration", "-d", default=8, help="Video duration in seconds (default: 8)")
@click.option("--privacy", "-p", default="public", type=click.Choice(["public", "private", "unlisted"]),
              help="YouTube video privacy (default: public)")
@click.option("--no-upload", is_flag=True, default=False, help="Generate video without uploading to YouTube")
def auto(topic, duration, privacy, no_upload):
    """Generate and upload a YouTube Short automatically.

    This command is designed for automation (GitHub Actions, cron jobs, etc.).
    It generates a video and uploads it to YouTube with auto-generated metadata.

    Required environment variables for upload:
    - YOUTUBE_CLIENT_ID
    - YOUTUBE_CLIENT_SECRET
    - YOUTUBE_REFRESH_TOKEN

    Run 'python scripts/setup_youtube_oauth.py' to generate these credentials.
    """
    import os

    # Validate configuration
    errors = settings.validate()
    if errors:
        for error in errors:
            click.echo(click.style(f"Error: {error}", fg="red"))
        click.echo("\nRun 'python main.py check' for setup instructions.")
        sys.exit(1)

    # Check YouTube credentials if upload is enabled
    if not no_upload:
        required_vars = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]
        missing = [v for v in required_vars if not os.getenv(v)]
        if missing:
            click.echo(click.style("Error: Missing YouTube credentials:", fg="red"))
            for v in missing:
                click.echo(f"  - {v}")
            click.echo("\nRun 'python scripts/setup_youtube_oauth.py' to generate credentials.")
            click.echo("Then add them to your environment or GitHub Secrets.")
            sys.exit(1)

    click.echo(click.style("\n=== Incredible History Facts Auto Generator ===\n", fg="cyan", bold=True))

    # Step 1: Select topic and fetch historical media
    click.echo("1. Finding historical media...")
    fetcher = HistoricalMediaFetcher(settings.cache_dir)

    if not topic:
        topic = fetcher.get_random_topic()

    media = fetcher.fetch_for_topic(topic)

    # Retry with different topics if needed
    attempts = 0
    while not media and attempts < 3:
        topic = fetcher.get_random_topic()
        media = fetcher.fetch_for_topic(topic)
        attempts += 1

    if not media:
        click.echo(click.style("   Failed to fetch historical media after retries.", fg="red"))
        sys.exit(1)

    click.echo(f"   Topic: {click.style(topic, fg='cyan')}")
    click.echo(f"   Media: {media.media_type} from {media.source}")

    # Step 2: Generate fact
    click.echo("\n2. Generating historical fact...")
    fact_gen = FactGenerator(settings.openai_api_key)
    fact = fact_gen.generate_for_topic(topic)

    click.echo(f"   Hook: {click.style(fact.hook, fg='yellow')}")
    click.echo(f"   Fact: {fact.fact_text}")
    click.echo(f"   Category: {fact.category}")

    # Step 3: Get music
    click.echo("\n3. Getting background music...")
    music_mgr = MusicManager("", settings.music_cache_dir)

    music_track = None

    # Check for YouTube Audio Library tracks first
    if settings.yt_music_dir.exists():
        mp3_files = list(settings.yt_music_dir.glob("*.mp3"))
        if mp3_files:
            selected_track = random.choice(mp3_files)
            music_track = music_mgr.get_local_track(selected_track)
            click.echo(f"   Track: {click.style(music_track.title, fg='magenta')}")

    # Fallback to Kevin MacLeod tracks
    if not music_track:
        music_track = music_mgr.get_random_track(min_duration=duration)
        if music_track and music_track.path:
            click.echo(f"   Track: {click.style(music_track.title, fg='magenta')}")

    # Step 4: Render text
    click.echo("\n4. Rendering text overlay...")
    renderer = TextRenderer(
        height=990,
        font_size_hook=settings.font_size_hook,
        font_size_fact=settings.font_size_fact,
        text_color=settings.text_color,
        bg_color=settings.bg_color,
        logo_path=settings.logo_path,
        channel_name=settings.channel_name,
        channel_handle=settings.channel_handle,
    )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    text_image_path = settings.output_dir / f"_temp_text_{timestamp}.png"
    renderer.render(fact.hook, fact.fact_text, fact.highlight_words, text_image_path)
    click.echo("   Text image created")

    # Step 5: Compose video
    click.echo("\n5. Composing final video...")
    composer = VideoComposer(
        width=settings.video_width,
        height=settings.video_height,
        duration=duration,
    )

    safe_category = fact.category.replace("/", "_").replace(" ", "_").replace(":", "")
    output_path = settings.output_dir / f"history_{safe_category}_{timestamp}.mp4"

    music_path = music_track.path if music_track else None

    # Use appropriate composition method
    if media.media_type == "video":
        composer.compose(text_image_path, media.path, output_path, music_path)
    else:
        composer.compose_from_image(text_image_path, media.path, output_path, music_path)

    # Cleanup temp files
    if text_image_path.exists():
        text_image_path.unlink()

    click.echo(f"   Video saved: {output_path}")

    # Step 6: Generate YouTube metadata
    click.echo("\n6. Generating YouTube metadata...")
    metadata = fact_gen.generate_metadata(
        fact=fact,
        topic=topic,
    )
    click.echo(f"   Title: {click.style(metadata.title, fg='yellow')}")
    click.echo(f"   Tags: {', '.join(metadata.tags[:5])}...")

    # Step 7: Upload to YouTube (if enabled)
    if no_upload:
        click.echo("\n7. Skipping upload (--no-upload flag)")
        click.echo(click.style("\n=== Video Generated Successfully! ===\n", fg="green", bold=True))
        click.echo(f"Output: {output_path}")
    else:
        click.echo(f"\n7. Uploading to YouTube ({privacy})...")

        from src.youtube_uploader import YouTubeUploader, VideoMetadata

        try:
            uploader = YouTubeUploader()

            video_metadata = VideoMetadata(
                title=metadata.title,
                description=metadata.description,
                tags=metadata.tags,
                category_id="27",  # Education
                privacy_status=privacy,
            )

            result = uploader.upload(output_path, video_metadata)

            if result.success:
                click.echo(click.style("\n=== Video Uploaded Successfully! ===\n", fg="green", bold=True))
                click.echo(f"Video URL: {click.style(result.video_url, fg='cyan')}")
                click.echo(f"Video ID: {result.video_id}")
                click.echo(f"Privacy: {privacy}")
            else:
                click.echo(click.style(f"\n=== Upload Failed ===\n", fg="red", bold=True))
                click.echo(f"Error: {result.error_message}")
                sys.exit(1)

        except Exception as e:
            click.echo(click.style(f"\n=== Upload Failed ===\n", fg="red", bold=True))
            click.echo(f"Error: {str(e)}")
            sys.exit(1)


@cli.command()
@click.option("--count", "-n", default=5, help="Number of videos to generate")
@click.option("--duration", "-d", default=8, help="Video duration in seconds")
@click.pass_context
def batch(ctx, count, duration):
    """Generate multiple YouTube Shorts in batch."""
    click.echo(click.style(f"\n=== Batch Generation: {count} videos ===\n", fg="cyan", bold=True))

    for i in range(count):
        click.echo(f"\n{'='*50}")
        click.echo(f"Video {i+1}/{count}")
        click.echo(f"{'='*50}")
        ctx.invoke(generate, duration=duration)

    click.echo(click.style(f"\n=== Batch complete! Generated {count} videos ===", fg="green", bold=True))


@cli.command()
def topics():
    """List all available historical topics."""
    click.echo(click.style("\n=== Available Historical Topics ===\n", fg="cyan", bold=True))

    # Group topics by category
    categories = {
        "World Leaders": [],
        "Ancient Civilizations": [],
        "Wars & Conflicts": [],
        "Historical Events": [],
        "Famous Figures": [],
        "Landmarks & Wonders": [],
    }

    for topic in HISTORICAL_TOPICS:
        topic_lower = topic.lower()
        if any(x in topic_lower for x in ["caesar", "cleopatra", "napoleon", "churchill", "lincoln", "alexander", "genghis", "victoria", "roosevelt", "hitler", "stalin", "kennedy", "king", "gandhi", "mandela"]):
            categories["World Leaders"].append(topic)
        elif any(x in topic_lower for x in ["ancient", "empire", "roman", "greek", "aztec", "mayan", "persian", "ottoman", "byzantine", "viking", "spartan", "pharaoh"]):
            categories["Ancient Civilizations"].append(topic)
        elif any(x in topic_lower for x in ["war", "battle", "revolution", "d-day", "pearl harbor", "hiroshima", "normandy", "gettysburg", "waterloo"]):
            categories["Wars & Conflicts"].append(topic)
        elif any(x in topic_lower for x in ["landing", "titanic", "plague", "industrial", "renaissance", "declaration", "tea party", "berlin wall"]):
            categories["Historical Events"].append(topic)
        elif any(x in topic_lower for x in ["vinci", "einstein", "curie", "tesla", "galileo", "columbus", "polo", "joan", "newton", "darwin", "franklin", "shakespeare"]):
            categories["Famous Figures"].append(topic)
        else:
            categories["Landmarks & Wonders"].append(topic)

    for category, topics in categories.items():
        if topics:
            click.echo(f"\n{click.style(category, fg='yellow', bold=True)}")
            for topic in sorted(topics):
                click.echo(f"  - {topic}")

    click.echo(f"\n{click.style(f'Total: {len(HISTORICAL_TOPICS)} topics', fg='green')}")


if __name__ == "__main__":
    cli()
