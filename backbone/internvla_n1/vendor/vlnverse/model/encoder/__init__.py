"""Load optional baseline encoders only when requested."""
import importlib
_ENCODERS = {
    'PositionalEncoding': 'bert_backbone',
    'DistanceNetwork': 'distance_encoder',
    'ImageEncoder': 'image_clip_encoder',
    'InstructionEncoder': 'instruction_encoder',
    'InstructionLongCLIPEncoder': 'instruction_longCLIP_encoder',
    'LanguageEncoder': 'instruction_roberta_encoder',
    'VisionLanguageEncoder': 'vision_language_encoder',
}
def __getattr__(name):
    if name in _ENCODERS:
        return getattr(importlib.import_module('.' + _ENCODERS[name], __name__), name)
    raise AttributeError(name)
__all__ = list(_ENCODERS)
