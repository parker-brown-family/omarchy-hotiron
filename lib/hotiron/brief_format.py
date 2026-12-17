"""The brief file format, copied from the briefing skill by tools/vendor-briefing.py.
Do not edit: change it there and run the tool again. MIT, Parker Brown.
Source: agent-skills 0b369cb6898f93d5c7a4b7d7235c01108d912dff, briefing/scripts/brief.py"""
import hashlib
import json
import os
import re
import tempfile
from html.parser import HTMLParser


def read(path):
    return path.read_bytes().decode('utf-8')


SAFE_ID = re.compile(r'^[a-z][a-z0-9-]*$')
MIRROR = re.compile(r'<!--\nREADER NOTES —.*?-->', re.S)
CONTENT = re.compile(r'<!--brief-content-->(.*?)<!--/brief-content-->', re.S)
VOID_TAGS = set('area base br col embed hr img input link meta param source track wbr'.split())
class Refusal(ValueError):
    pass


def digest(text):
    return 'sha256:' + hashlib.sha256(text.encode()).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2).replace('</', '<\\/').replace('<!', '\\u003c!')


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids, self.targets, self.links, self.headings, self.figures = [], [], [], [], []
        self.opening = False
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if attrs.get('id'):
            self.ids.append(attrs['id'])
        if 'data-brief-anchor' in attrs:
            anchor = attrs['data-brief-anchor']
            if not anchor or attrs.get('id') != anchor or not SAFE_ID.fullmatch(anchor):
                raise Refusal('a data-brief-anchor must equal its explicit, lowercase id')
            self.targets.append(anchor)
            self.opening = self.opening or tag == 'h1' or bool({'opening', 'lede'} & set((attrs.get('class') or '').split()))
        if tag == 'h2':
            self.headings.append(attrs.get('data-brief-anchor'))
        if tag == 'figure':
            self.figures.append(attrs.get('data-brief-anchor'))
        if tag == 'a' and attrs.get('href'):
            self.links.append(attrs['href'])
        if tag in ('img', 'source') and attrs.get('src'):
            self.links.append(attrs['src'])


class Content(HTMLParser):
    """Hash authored meaning after browser snapshot serialization, without its note UI."""
    def __init__(self, text, keep_nav=False):
        super().__init__()
        self.parts, self.skip, self.keep_nav, self.duplicated = [], 0, keep_nav, False
        self.skip_tag = None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        if len({key for key, _ in attrs}) != len(attrs):
            self.duplicated = True  # a browser shows the first of two same-named attributes; this parser keeps the last
        attrs = {key: '' if value is None else value for key, value in attrs}
        if self.skip:
            if tag == self.skip_tag:
                self.skip += 1
            return
        if ('data-reader-ui' in attrs or
                tag == 'nav' and 'sections' in attrs.get('class', '').split() and not self.keep_nav):
            if tag not in VOID_TAGS:
                self.skip, self.skip_tag = 1, tag
            return
        for name in ('data-nid', 'data-ntitle'):
            attrs.pop(name, None)
        if 'data-depth' in attrs:
            attrs.pop('hidden', None)  # Evidence depth is a reader control.
        if tag == 'details':
            attrs.pop('open', None)
        if 'class' in attrs:
            classes = set(attrs['class'].split()) - {'notable', 'has-note', 'concurrable', 'has-concur', 'concur-jolt'}
            if classes:
                attrs['class'] = ' '.join(sorted(classes))
            else:
                del attrs['class']
        if tag != 'tbody' or attrs:
            self.parts.append(('start', tag, sorted(attrs.items())))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip_tag:
                self.skip -= 1
            return
        if tag != 'tbody':
            self.parts.append(('end', tag))

    def handle_data(self, data):
        if not self.skip and data.strip():
            # A browser save turns CRLF into LF; the fingerprint must not see the difference.
            self.parts.append(('text', data.replace('\r\n', '\n').replace('\r', '\n')))


def content_revision(text, identity, purpose):
    regions = list(CONTENT.finditer(text))
    if len(regions) != 1:
        raise Refusal('expected one brief-content region around authored header and main')
    return digest(json.dumps([identity, purpose, Content(regions[0][1]).parts], ensure_ascii=False))


class Scripts(HTMLParser):
    """Locate actual script (or style) elements, ignoring tag-shaped words inside their data."""
    def __init__(self, text, tag='script'):
        super().__init__()
        self.text, self.tag, self.blocks, self.active = text, tag, [], None
        self.offsets = [0] + [match.end() for match in re.finditer('\n', text)]
        self.feed(text)

    def position(self):
        line, column = self.getpos()
        return self.offsets[line - 1] + column

    def handle_starttag(self, tag, attrs):
        if tag == self.tag:
            start = self.position()
            self.active = (dict(attrs), start, start + len(self.get_starttag_text()))

    def handle_endtag(self, tag):
        if tag == self.tag and self.active is not None:
            start = self.position()
            end = self.text.find('>', start) + 1
            self.blocks.append((*self.active, start, end))
            self.active = None


def island(text, name):
    scripts = Scripts(text)
    matches = [block for block in scripts.blocks if block[0].get('id') == name]
    if len(matches) != 1 or (scripts.active and scripts.active[0].get('id') == name):
        raise Refusal(f'{name}: expected exactly one island')
    attrs, start, content_start, content_end, end = matches[0]
    payload = text[content_start:content_end]
    if name.startswith('report-'):
        if attrs.get('data-format') != '1':
            raise Refusal(f'{name}: unsupported annotation format')
    try:
        value = json.loads(payload)
    except ValueError as exc:
        raise Refusal(f'{name}: malformed JSON') from exc
    if not isinstance(value, dict):
        raise Refusal(f'{name}: expected object')
    return text[start:end], value


def notes(text):
    nb, nm = island(text, 'report-notes')
    cb, cm = island(text, 'report-concurs')
    if not all(isinstance(v, list) and all(isinstance(n, dict) and isinstance(n.get('text'), str) for n in v) for v in nm.values()):
        raise Refusal('report-notes: expected lists of reader comments')
    if not all(isinstance(v, str) for v in cm.values()):
        raise Refusal('report-concurs: expected timestamp strings')
    return nb, nm, cb, cm


def atomic(path, text, expected=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(text.encode())
            stream.flush()
            os.fsync(stream.fileno())
        # mkstemp makes 0600; a page is for readers, so keep its old mode or honour the umask.
        if path.exists():
            os.chmod(temporary, path.stat().st_mode & 0o777)
        else:
            umask = os.umask(0)
            os.umask(umask)
            os.chmod(temporary, 0o666 & ~umask)
        # Refuse a concurrent annotation write instead of replacing it with an older copy.
        actual = path.read_bytes() if path.exists() else None
        if actual != expected:
            raise Refusal('output changed during build; retry from the latest file')
        os.replace(temporary, path)
        if os.name == 'posix':
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
