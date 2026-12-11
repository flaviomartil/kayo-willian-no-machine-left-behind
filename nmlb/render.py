import re
import unicodedata


def clean(value):
    value = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)
    return "".join(
        c for c in value if not unicodedata.category(c).startswith("C")
    ).strip()
