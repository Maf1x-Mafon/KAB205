"""Read ordered lesson titles without executing course HTML or JavaScript."""

import json
import re
from html.parser import HTMLParser


_VOID = set('area base br col embed hr img input link meta param source track wbr'.split())
_IGNORED = {'script', 'style', 'template'}
_HEADINGS = {'h1', 'h2', 'h3', 'h4'}
_BREAKS = {'br', 'p', 'div', 'li'}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.ignored = []

    def handle_starttag(self, tag, attrs):
        if tag in _IGNORED:
            self.ignored.append(tag)
        elif not self.ignored and tag in _BREAKS:
            self.parts.append(' ')

    def handle_endtag(self, tag):
        if self.ignored:
            if tag == self.ignored[-1]:
                self.ignored.pop()
        elif tag in _BREAKS:
            self.parts.append(' ')

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)


def _plaintext(value):
    if not isinstance(value, str):
        return ''
    parser = _Text()
    parser.feed(value)
    parser.close()
    return ' '.join(''.join(parser.parts).split())


class _Lessons(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.pages = []
        self.scripts = []
        self.script = None
        self.heading = None

    def handle_starttag(self, tag, attrs):
        ignored = any(item[0] in _IGNORED for item in self.stack)
        if tag == 'script' and not ignored:
            self.script = []
        page = None
        if not ignored:
            if tag in {'article', 'section'} and 'lesson-page' in (dict(attrs).get('class') or '').split():
                page = len(self.pages)
                self.pages.append('')
            if tag in _HEADINGS:
                self._finish_heading()
                owner = next((item[1] for item in reversed(self.stack) if item[1] is not None), None)
                if page is not None:
                    owner = page
                if owner is not None and not self.pages[owner]:
                    self.heading = (tag, owner, [])
            elif self.heading and tag in _BREAKS:
                self.heading[2].append(' ')
        if tag not in _VOID:
            self.stack.append((tag, page))

    def handle_endtag(self, tag):
        if tag == 'script' and self.script is not None:
            self.scripts.append(''.join(self.script))
            self.script = None
        index = next((i for i in range(len(self.stack) - 1, -1, -1) if self.stack[i][0] == tag), None)
        if index is None:
            return
        closing = self.stack[index:]
        if self.heading and (any(item[1] == self.heading[1] for item in closing) or any(item[0] == self.heading[0] for item in closing)):
            self._finish_heading()
        del self.stack[index:]

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID:
            self.handle_endtag(tag)

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)
        if self.heading and not any(item[0] in _IGNORED for item in self.stack):
            self.heading[2].append(data)

    def _finish_heading(self):
        if self.heading:
            _, owner, parts = self.heading
            self.pages[owner] = ' '.join(''.join(parts).split())
            self.heading = None


def lesson_titles(source):
    """Return document-order titles, with a numbered fallback for every lesson."""
    parser = _Lessons()
    parser.feed(source)
    parser.close()
    parser._finish_heading()
    decoder = json.JSONDecoder()
    for script in parser.scripts:
        for match in re.finditer(r'\bconst\s+lessons\s*=\s*(?=\[)', script):
            try:
                items, _ = decoder.raw_decode(script, match.end())
            except (ValueError, RecursionError):
                continue
            if not isinstance(items, list) or not items:
                continue
            titles = []
            for item in items:
                if isinstance(item, list):
                    value = item[1] if len(item) > 1 else ''
                elif isinstance(item, dict):
                    title = _plaintext(item.get('title')) or _plaintext(item.get('name'))
                    titles.append(title or f'Урок {len(titles) + 1}')
                    continue
                else:
                    value = item
                titles.append(_plaintext(value) or f'Урок {len(titles) + 1}')
            return titles
    return [title or f'Урок {i}' for i, title in enumerate(parser.pages, 1)]


def title_at(titles, number):
    """Look up a one-based lesson number, including legacy totals beyond the source."""
    return titles[number - 1] if 1 <= number <= len(titles) else f'Урок {number}'
