"""Shared console logging so background screening work is visible in the
terminal running uvicorn, instead of being a silent black box."""
import logging
import sys

logger = logging.getLogger("hiring_hub")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
