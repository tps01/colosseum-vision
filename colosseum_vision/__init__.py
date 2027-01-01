"""Colosseum image and text measurements."""

from importlib import metadata

from colosseum.config.sections import ConfigSectionSpec
from colosseum.logging import get_logger
from colosseum.plugins.lazy import lazy_module
from colosseum.plugins.registry import PluginRegistry

__colosseum_domain__ = "vision"

try:
    __version__ = metadata.version("colosseum-vision")
except metadata.PackageNotFoundError:  # pragma: no cover
    __version__ = "0.0.0"

_logger = get_logger("colosseum.vision")


def register(registry: PluginRegistry) -> None:
    registry.register_namespace("vision", lazy_module("colosseum_vision.api"))
    registry.register_config_section(
        ConfigSectionSpec(
            "vision.indicator",
            "indicator_id",
            required_keys=("name", "color", "region", "size", "landmark", "reference_rgb"),
            optional_keys=("revision", "ring", "tolerance", "brightness", "dominance", "on_area", "off_area", "dark"),
        ),
    )
    registry.register_config_section(
        ConfigSectionSpec(
            "vision.ocr",
            "ocr_id",
            required_keys=("exact_line",),
            optional_keys=("language", "executable"),
        ),
    )
    _logger.debug("Registered col.vision namespace")
