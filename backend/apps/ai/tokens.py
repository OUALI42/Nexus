import math

# Rough rule for French text: about 4 characters per token. The exact count is
# returned by the provider after each call; this estimate is only used to stay
# under the limits *before* sending anything.
CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN)
