"""Makes a copy of a database dump with made-up names, addresses, phones and numbers in it."""
from .learn import mask_from, settings
from .mask import Mask

__all__ = ["Mask", "mask_from", "settings"]
