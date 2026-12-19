"""Validate the flat Unreal rich-text runs used by localized tooltip templates.

This checks syntax, not a UI renderer. Self-closing decorators (e.g. img) do
not open style runs; </> ends a named run. Reject nesting so dynamically
formatted <UPG> values cannot be swallowed inside an unclosed status style.
"""
import re

TAG = re.compile(r'<[^>]*>')
OPEN = re.compile(r'<([A-Za-z_][\w.-]*)(?:\s+[^<>]*)?>')


def validate_richtext(text: str) -> None:
    opened = None
    for match in TAG.finditer(text):
        tag = match.group()
        if tag == '</>':
            if opened is None:
                raise ValueError(f'orphan rich-text closing tag at {match.start()}')
            opened = None
        elif tag.endswith('/>'):
            continue
        elif OPEN.fullmatch(tag):
            if opened is not None:
                raise ValueError(f'nested rich-text style {tag} inside {opened}')
            opened = tag
        else:
            raise ValueError(f'unsupported rich-text token: {tag}')
    if opened is not None:
        raise ValueError(f'unclosed rich-text style: {opened}')
