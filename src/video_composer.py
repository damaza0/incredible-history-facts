"""
Video composition using MoviePy.
Assembles text, video clips/images, and music into final YouTube Short.
Extended with Ken Burns effect for static images.
"""
from pathlib import Path
from moviepy import (
    VideoFileClip,
    ImageClip,
    AudioFileClip,
    CompositeVideoClip,
    concatenate_videoclips,
)
import numpy as np
import random


class VideoComposer:
    """Composes final YouTube Short from components."""

    def __init__(
        self,
        width: int = 1080,
        height: int = 1920,
        fps: int = 30,
        duration: int = 8,
    ):
        self.width = width
        self.height = height
        self.fps = fps
        self.duration = duration
        # Text takes top portion, video takes bottom portion with padding
        self.bottom_padding = 180  # More padding at bottom of screen
        self.video_height = 750  # Smaller video to accommodate more bottom padding
        self.text_height = height - self.video_height - self.bottom_padding  # ~990px for text

    def compose(
        self,
        text_image_path: Path,
        video_clip_path: Path,
        output_path: Path,
        music_path: Path = None,
    ) -> Path:
        """Compose final video with text on top, video on bottom, and music."""

        # Create black background
        bg_array = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        background = ImageClip(bg_array).with_duration(self.duration)

        # Load and prepare text image (top half)
        text_clip = (
            ImageClip(str(text_image_path))
            .with_duration(self.duration)
            .resized(width=self.width)
            .with_position(("center", 0))
        )

        # Load and prepare video clip (below text, with bottom padding)
        video_clip = VideoFileClip(str(video_clip_path))
        video_clip = self._prepare_video_clip(video_clip)
        # Position video below text area, leaving padding at bottom
        video_y = self.text_height
        video_clip = video_clip.with_position(("center", video_y))

        # Composite the clips
        final = CompositeVideoClip(
            [background, text_clip, video_clip],
            size=(self.width, self.height),
        )

        # Add music if provided
        audio = None
        if music_path and music_path.exists():
            try:
                audio = AudioFileClip(str(music_path))
                # Trim audio to match video duration
                if audio.duration > self.duration:
                    audio = audio.subclipped(0, self.duration)
                final = final.with_audio(audio)
            except Exception as e:
                print(f"    Warning: Could not add music: {e}")

        # Write output
        print(f"    Encoding video to {output_path.name}...")
        final.write_videofile(
            str(output_path),
            fps=self.fps,
            codec="libx264",
            audio_codec="aac",
            preset="medium",
            threads=4,
            logger=None,  # Suppress moviepy output
        )

        # Cleanup
        video_clip.close()
        final.close()
        if audio:
            try:
                audio.close()
            except:
                pass

        return output_path

    def compose_from_image(
        self,
        text_image_path: Path,
        historical_image_path: Path,
        output_path: Path,
        music_path: Path = None,
    ) -> Path:
        """
        Compose final video from a static image with Ken Burns effect.
        Used when only historical images (not video) are available.
        """

        # Create black background
        bg_array = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        background = ImageClip(bg_array).with_duration(self.duration)

        # Load and prepare text image (top half)
        text_clip = (
            ImageClip(str(text_image_path))
            .with_duration(self.duration)
            .resized(width=self.width)
            .with_position(("center", 0))
        )

        # Load historical image and apply Ken Burns effect
        image_clip = self._apply_ken_burns(historical_image_path)
        # Position below text area
        video_y = self.text_height
        image_clip = image_clip.with_position(("center", video_y))

        # Composite the clips
        final = CompositeVideoClip(
            [background, text_clip, image_clip],
            size=(self.width, self.height),
        )

        # Add music if provided
        audio = None
        if music_path and music_path.exists():
            try:
                audio = AudioFileClip(str(music_path))
                # Trim audio to match video duration
                if audio.duration > self.duration:
                    audio = audio.subclipped(0, self.duration)
                final = final.with_audio(audio)
            except Exception as e:
                print(f"    Warning: Could not add music: {e}")

        # Write output
        print(f"    Encoding video to {output_path.name}...")
        final.write_videofile(
            str(output_path),
            fps=self.fps,
            codec="libx264",
            audio_codec="aac",
            preset="medium",
            threads=4,
            logger=None,
        )

        # Cleanup
        image_clip.close()
        final.close()
        if audio:
            try:
                audio.close()
            except:
                pass

        return output_path

    def _apply_ken_burns(self, image_path: Path) -> ImageClip:
        """
        Apply Ken Burns pan/zoom effect to a static image.
        Creates dynamic motion from still image.
        """
        target_width = self.width  # 1080
        target_height = self.video_height  # 750

        # Load image
        img_clip = ImageClip(str(image_path))

        # Calculate initial scaling to be larger than target (for zoom room)
        scale_w = (target_width * 1.3) / img_clip.w
        scale_h = (target_height * 1.3) / img_clip.h
        initial_scale = max(scale_w, scale_h)

        # Get scaled dimensions
        scaled_w = int(img_clip.w * initial_scale)
        scaled_h = int(img_clip.h * initial_scale)

        # Resize image to be larger than needed
        img_clip = img_clip.resized(initial_scale)

        # Choose random Ken Burns effect
        effect = random.choice(["zoom_in", "zoom_out", "pan_left", "pan_right"])
        print(f"    Ken Burns effect: {effect}")

        # Apply the chosen effect
        if effect == "zoom_in":
            # Start at full view, zoom in to center
            def make_frame(get_frame, t):
                progress = t / self.duration
                # Zoom from 100% to 115%
                zoom = 1.0 + (0.15 * progress)
                frame = get_frame(t)

                # Calculate crop for zoom effect
                new_w = int(scaled_w / zoom)
                new_h = int(scaled_h / zoom)
                x1 = (scaled_w - new_w) // 2
                y1 = (scaled_h - new_h) // 2

                # Crop and resize
                cropped = frame[y1:y1 + new_h, x1:x1 + new_w]
                from PIL import Image
                pil_img = Image.fromarray(cropped)
                pil_img = pil_img.resize((target_width, target_height), Image.Resampling.LANCZOS)
                return np.array(pil_img)

            img_clip = img_clip.transform(make_frame)

        elif effect == "zoom_out":
            # Start zoomed in, zoom out
            def make_frame(get_frame, t):
                progress = t / self.duration
                # Zoom from 115% to 100%
                zoom = 1.15 - (0.15 * progress)
                frame = get_frame(t)

                new_w = int(scaled_w / zoom)
                new_h = int(scaled_h / zoom)
                x1 = (scaled_w - new_w) // 2
                y1 = (scaled_h - new_h) // 2

                cropped = frame[y1:y1 + new_h, x1:x1 + new_w]
                from PIL import Image
                pil_img = Image.fromarray(cropped)
                pil_img = pil_img.resize((target_width, target_height), Image.Resampling.LANCZOS)
                return np.array(pil_img)

            img_clip = img_clip.transform(make_frame)

        elif effect == "pan_left":
            # Pan from right to left
            def make_frame(get_frame, t):
                progress = t / self.duration
                frame = get_frame(t)

                # Calculate pan offset (move right to left)
                max_pan = scaled_w - target_width
                x1 = int(max_pan * (1 - progress))  # Start right, move left
                y1 = (scaled_h - target_height) // 2

                cropped = frame[y1:y1 + target_height, x1:x1 + target_width]
                return cropped

            img_clip = img_clip.transform(make_frame)

        elif effect == "pan_right":
            # Pan from left to right
            def make_frame(get_frame, t):
                progress = t / self.duration
                frame = get_frame(t)

                max_pan = scaled_w - target_width
                x1 = int(max_pan * progress)  # Start left, move right
                y1 = (scaled_h - target_height) // 2

                cropped = frame[y1:y1 + target_height, x1:x1 + target_width]
                return cropped

            img_clip = img_clip.transform(make_frame)

        # Set duration and ensure correct size
        img_clip = img_clip.with_duration(self.duration)

        return img_clip

    def _prepare_video_clip(self, clip: VideoFileClip) -> VideoFileClip:
        """Resize and crop video to fit video area exactly (no letterboxing)."""
        target_width = self.width  # 1080
        target_height = self.video_height  # 750

        # Calculate scaling to COVER target area (scale up to fill, then crop)
        scale_w = target_width / clip.w
        scale_h = target_height / clip.h
        scale = max(scale_w, scale_h)  # Use max to ensure full coverage

        # Resize to cover
        clip = clip.resized(scale)

        # Force exact dimensions by center cropping
        x1 = int((clip.w - target_width) / 2)
        y1 = int((clip.h - target_height) / 2)

        # Ensure non-negative coordinates
        x1 = max(0, x1)
        y1 = max(0, y1)

        clip = clip.cropped(
            x1=x1,
            y1=y1,
            width=target_width,
            height=target_height,
        )

        # Loop if needed to fill duration
        if clip.duration < self.duration:
            loops_needed = int(np.ceil(self.duration / clip.duration))
            clips_to_concat = [clip] * loops_needed
            clip = concatenate_videoclips(clips_to_concat)

        # Trim to exact duration
        clip = clip.subclipped(0, self.duration)

        # Remove audio from video (we'll use music instead)
        clip = clip.without_audio()

        return clip
