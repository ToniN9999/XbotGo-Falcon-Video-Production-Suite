"""Application composition root for native V4."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.infrastructure.media_toolchain import MediaToolchain
from xbotgo.services.camera_service import CameraService
from xbotgo.services.clip_service import ClipService
from xbotgo.services.combined_highlights_service import CombinedHighlightsService
from xbotgo.services.full_match_service import FullMatchService
from xbotgo.services.marker_service import MarkerService
from xbotgo.services.thumbnail_service import ThumbnailService
from xbotgo.workers.task_manager import TaskManager


@dataclass
class AppServices:
    app_directory: Path
    config: ConfigManager
    logging: LoggingManager
    media_tools: MediaToolchain
    tasks: TaskManager
    camera: CameraService
    markers: MarkerService
    clips: ClipService
    combined_highlights: CombinedHighlightsService
    full_match: FullMatchService
    thumbnail: ThumbnailService


def build_services(app_directory: str | Path | None = None) -> AppServices:
    """Create application-wide services after QApplication has been created."""
    app_dir = (
        Path(app_directory).resolve()
        if app_directory is not None
        else Path(__file__).resolve().parents[1]
    )
    project_root = app_dir.parent

    logging_manager = LoggingManager(app_dir / "logs")
    logger = logging_manager.configure()

    config = ConfigManager(project_root / "football_suite_config.json")
    config.load()
    for warning in config.warnings:
        logger.warning(warning)

    media_tools = MediaToolchain(app_dir)
    tasks = TaskManager()
    camera = CameraService(config.path, logger.getChild("camera"))
    markers = MarkerService(config.path, media_tools, logger.getChild("markers"))
    clips = ClipService(config.path, media_tools, logger.getChild("clips"))
    combined_highlights = CombinedHighlightsService(
        config, media_tools, logger=logger.getChild("combined-highlights")
    )
    full_match = FullMatchService(
        config, media_tools, logger=logger.getChild("full-match")
    )
    thumbnail = ThumbnailService(media_tools, logger.getChild("thumbnail"))
    logger.info("XbotGO V4.6.2 application services initialised.")
    return AppServices(
        app_dir, config, logging_manager, media_tools, tasks,
        camera, markers, clips, combined_highlights, full_match, thumbnail,
    )
