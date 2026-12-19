"""Owned, isolated Gemma 4 layer-writer worker (`reservoir-layer-writer/1`).

Importing this package never loads MLX or a model, so protocol and engine tests run on every CI
host without GPU dependencies. Laptop apparatus; never evidence about Astrid or Minime.
"""

PROTOCOL_VERSION = "reservoir-layer-writer/1"
MODEL_ID = "mlx-community/gemma-4-12B-it-bf16"
DEFAULT_PUSH_LAYER = 25
DEFAULT_READ_LAYER = 34
SENSORY_DIM = 18
MAX_TOKENS = 2048
DEADLINE_SECONDS = 600.0
