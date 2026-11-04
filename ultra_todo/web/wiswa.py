"""Extraction of settings from ``.wiswa.jsonnet`` files."""
from __future__ import annotations

from typing import Any
import json
import re

__all__ = ('parse_wiswa',)

_TOP_LEVEL_RE = re.compile(r"^  (?P<key>[A-Za-z_]\w*|'[^']+')(?P<plus>\+)?:\s*(?P<value>.*?),?$",
                           re.MULTILINE)
_COMMENT_RE = re.compile(r'(?:^|(?<=\s))//[^\n]*', re.MULTILINE)
_SINGLE_QUOTED_RE = re.compile(r"'((?:[^'\\]|\\.)*)'")
_ESCAPE_OR_DOUBLE_QUOTE_RE = re.compile(r'\\(.)|"')


def _escape_for_json(match: re.Match[str]) -> str:
    if match.group(1) is None:
        return '\\"'
    return "'" if match.group(1) == "'" else match.group(0)


def _to_json_string(match: re.Match[str]) -> str:
    # Jsonnet escapes are JSON escapes plus \'. JSON rejects \'. A bare double quote must be
    # escaped inside a JSON string.
    return '"' + _ESCAPE_OR_DOUBLE_QUOTE_RE.sub(_escape_for_json, match.group(1)) + '"'


def _literal(value: str) -> Any:
    """
    Convert a Jsonnet literal to a Python value.

    Returns
    -------
    Any
        The value, or ``None`` when the text is not a plain literal (an expression, an object,
        or a value spanning lines).
    """
    match value:
        case 'true':
            return True
        case 'false':
            return False
        case 'null':
            return None
    if value.startswith(('{', 'std.', 'utils.', 'self.', 'import')) or value.endswith(('{', '[')):
        return None
    try:
        return json.loads(_SINGLE_QUOTED_RE.sub(_to_json_string, value))
    except json.JSONDecodeError:
        return None


def parse_wiswa(text: str) -> dict[str, Any]:
    """
    Extract the top-level literal settings of a ``.wiswa.jsonnet`` file.

    Parameters
    ----------
    text : str
        File content.

    Returns
    -------
    dict[str, Any]
        Mapping of setting names to values. Keys with non-literal values (objects, function
        calls) are listed under ``_overridden``.
    """
    settings: dict[str, Any] = {}
    overridden: list[str] = []
    for m in _TOP_LEVEL_RE.finditer(_COMMENT_RE.sub('', text)):
        key = m.group('key').strip("'")
        if (value := _literal(m.group('value').strip().removesuffix(','))) is None:
            overridden.append(key)
        else:
            settings[key] = value
    settings['_overridden'] = sorted(set(overridden))
    return settings
