# -*- coding: utf-8 -*-
"""AIO v1 optional IPTV bouquets. Bundled by AIO Panel and MyUpdater."""
from __future__ import absolute_import, unicode_literals

import hashlib
import json
import os
import re
import sys
import tempfile
from threading import Thread

try:
    from urllib.parse import urlsplit
except ImportError:
    from urlparse import urlsplit

BASE = 'https://raw.githubusercontent.com/OliOli2013/PanelAIO-Lists/main/database/v1/'
CATALOG = BASE + 'bouquets.json'
KEYS = ('pl', 'pol', 'music', 'documentary', 'news', 'kids', 'europe', 'world')
LIMIT = 4 * 1024 * 1024
HEX = re.compile(r'^[0-9a-f]{64}\Z')
CONTROL = re.compile(r'[\x00-\x1f\x7f-\x9f\u2028\u2029]')
ATTR = re.compile(r'([\w-]+)\s*=\s*"([^"]*)"')
VALID_ID = re.compile(r'^[A-Za-z0-9_.+@-]{1,160}\Z')


class Conflict(ValueError):
    """An existing file or reference is owned by someone else."""


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _get(url, limit):
    import ssl
    try:
        from urllib.request import build_opener, HTTPSHandler, HTTPRedirectHandler, Request
    except ImportError:
        from urllib2 import build_opener, HTTPSHandler, HTTPRedirectHandler, Request

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    if url != CATALOG and url not in [BASE + 'bouquets/' + k + '.m3u' for k in KEYS]:
        raise ValueError('catalogue URL')
    opener = build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
    response = opener.open(Request(url, headers={'User-Agent': 'AIO-Bouquets/1'}), timeout=15)
    try:
        if response.getcode() != 200 or response.geturl() != url:
            raise ValueError('unexpected catalogue response')
        raw = response.read(limit + 1)
        if not raw or len(raw) > limit:
            raise ValueError('response size')
        return raw
    finally:
        response.close()


def validate(row):
    if not isinstance(row, dict):
        raise ValueError('invalid row')
    key = next((k for k in KEYS if row.get('id') == 'aio_world_' + k), None)
    if (not key or row.get('type') != 'M3U' or
            row.get('bouquet_id') != 'userbouquet.aio_world_' + key + '.tv' or
            row.get('url') != BASE + 'bouquets/' + key + '.m3u' or
            not isinstance(row.get('name'), type('')) or not row['name'].strip() or
            len(row['name']) > 100 or CONTROL.search(row['name']) or
            type(row.get('count')) is not int or not 1 <= row['count'] <= 10000 or
            not isinstance(row.get('sha256'), type('')) or not HEX.match(row['sha256'])):
        raise ValueError('invalid catalogue entry')
    return row


def catalogue():
    rows = json.loads(_get(CATALOG, 65536).decode('utf-8-sig'))
    if not isinstance(rows, list) or not 1 <= len(rows) <= len(KEYS):
        raise ValueError('invalid catalogue')
    if len(set(validate(row)['id'] for row in rows)) != len(rows):
        raise ValueError('duplicate bouquet')
    unique, hashes = [], set()
    for row in rows:
        if row['sha256'] not in hashes:
            unique.append(row)
            hashes.add(row['sha256'])
    return unique


def _valid_url(url, allow_http=False):
    schemes = ('https://', 'http://') if allow_http else ('https://',)
    if (not url.startswith(schemes) or len(url) > 4096 or
            re.search(r'[\s\x00-\x1f\x7f|\\#<>"]|%(?:0a|0d|00|7c)', url, re.I)):
        return False
    try:
        parsed = urlsplit(url)
        return bool(parsed.hostname and parsed.username is None and
                    (parsed.port is None or 0 < parsed.port <= 65535))
    except ValueError:
        return False


def service_ref(identity):
    # The upper 16 bits of the namespace are outside orbital positions 0..3600.
    key = _sha(identity.encode('utf-8'))
    return '4097:0:1:%X:%X:A10:EEEEA10:0:0:0:' % (
        int(key[:4], 16) or 1, int(key[4:8], 16) or 1)


def _title(value):
    return ' '.join(CONTROL.sub(' ', value or '').split())[:180] or 'IPTV'


def parse_m3u(raw, title, managed=False):
    """Count services, not output lines. Never carry metadata into the next URL."""
    if not raw or (managed and len(raw) > LIMIT):
        raise ValueError('M3U size')
    lines = raw.decode('utf-8-sig', 'strict' if managed else 'replace').splitlines()
    if managed and (not lines or not lines[0].strip().startswith('#EXTM3U')):
        raise ValueError('M3U header')
    return parse_lines(lines, title, managed=managed)


def parse_lines(lines, title, managed=False):
    # The existing list importer also accepts HTTP stations. This option never
    # applies to the managed catalogue, the playlist download or the logos.
    out = ['#NAME ' + _title(title)]
    channels, refs, urls, identities = [], {}, set(), set()
    meta, label, blocked, skipped = {}, '', False, 0
    for value in lines:
        line = value.strip()
        if not line:
            continue
        if line.upper().startswith('#EXTINF:'):
            # Ignore commas inside quoted attributes, but preserve commas in titles.
            sep = re.match(r'^((?:[^",]|"[^"]*")*),(.*)$', line)
            meta = {k.lower(): v for k, v in ATTR.findall(sep.group(1))} if sep else {}
            label = _title(sep.group(2)) if sep else ''
            blocked = not sep or bool(re.search(r'\b(?:http-|user-agent|referr?er|headers?|cookie|license[-_])', ATTR.sub(
                lambda m: m.group(1) + '=', sep.group(1)), re.I))
            continue
        if line.startswith('#'):
            if line.upper().startswith(('#EXTVLCOPT:', '#EXTHTTP:', '#KODIPROP:', '#EXT-X-', '#HTTP', '#EXTOPT:')):
                blocked = True
            continue
        identity = meta.get('tvg-id', '').strip()
        logo = meta.get('tvg-logo', '')
        name = label or 'IPTV'
        reject = (blocked or not _valid_url(line, allow_http=not managed) or line in urls or
                  (managed and (not VALID_ID.match(identity) or identity in identities)))
        meta, label, blocked = {}, '', False
        if reject:
            skipped += 1
            continue
        ref = service_ref(identity) if managed else '4097:0:1:0:0:0:0:0:0:0:'
        if managed and ref in refs and refs[ref] != identity:
            raise Conflict('duplicate service reference')
        refs[ref] = identity
        urls.add(line)
        identities.add(identity)
        channels.append({'id': identity, 'name': name, 'ref': ref, 'logo': logo if _valid_url(logo) else ''})
        out.extend(['#SERVICE ' + ref + line.replace(':', '%3a') + ':' + name, '#DESCRIPTION ' + name])
    if not channels:
        raise ValueError('Brak obsługiwanych kanałów w M3U')
    return ('\n'.join(out) + '\n').encode('utf-8'), channels, skipped


def prepare(row):
    validate(row)
    data = _get(row['url'], LIMIT)
    if _sha(data) != row['sha256']:
        raise ValueError('playlist checksum')
    result = parse_m3u(data, row['name'], managed=True)
    if len(result[1]) + result[2] != row['count']:
        raise ValueError('playlist count')
    return result


def _read(path):
    if not os.path.lexists(path):
        return None
    if os.path.islink(path) or not os.path.isfile(path) or os.path.getsize(path) > 2 * LIMIT:
        raise Conflict('unsupported file')
    with open(path, 'rb') as handle:
        return handle.read(2 * LIMIT + 1)


def _owned(name, content, metadata):
    try:
        doc = json.loads(metadata.decode('utf-8'))
        return (doc.get('version') == 1 and doc['bouquet'] == name and
                doc['sha256'] == _sha(content) and isinstance(doc['channels'], list))
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def _check_refs(root, bid, channels):
    refs = {row['ref']: row['id'] for row in channels}
    for other in os.listdir(root):
        if other == bid or not other.startswith('userbouquet.') or not other.endswith(('.tv', '.radio')):
            continue
        path = os.path.join(root, other)
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        known = None
        with open(path, 'rb') as handle:
            for line in handle:
                if not line.startswith(b'#SERVICE ') or b':eeeea10:' not in line.lower():
                    continue
                parts = line[9:].split(b':', 10)
                if len(parts) < 11:
                    continue
                ref = (b':'.join(parts[:10]) + b':').decode('ascii', 'ignore').upper()
                if ref not in refs:
                    continue
                if known is None:
                    metadata = _read(path + '.aio.json')
                    if not _owned(other, _read(path), metadata):
                        raise Conflict('external service reference')
                    doc = json.loads(metadata.decode('utf-8'))
                    known = {ch['ref']: ch['id'] for ch in doc['channels']}
                if known.get(ref) != refs[ref]:
                    raise Conflict('conflicting channel IDs')


def _stage(path, data):
    fd, tmp = tempfile.mkstemp(prefix='.aio-bouquet-', dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, os.stat(path).st_mode & 0o777 if os.path.isfile(path) else 0o644)
        return tmp
    except Exception:
        os.unlink(tmp)
        raise


def _replace(changes):
    # Keep temporary files on the destination filesystem, including rollback copies.
    staged, applied, backups = {}, [], {}
    try:
        for path, old, new in changes:
            staged[path] = _stage(path, new)
            if old is not None:
                backups[path] = _stage(path, old)
        for path, old, new in changes:
            if _read(path) != old:
                raise Conflict('concurrent modification')
            os.rename(staged[path], path)
            applied.append(path)
    except Exception:
        for path in reversed(applied):
            if path in backups:
                os.rename(backups.pop(path), path)
            else:
                os.unlink(path)
        raise
    finally:
        for tmp in list(staged.values()) + list(backups.values()):
            if os.path.exists(tmp):
                os.unlink(tmp)


def install(row, prepared, root='/etc/enigma2'):
    """Only update a v1 bouquet if its bytes still match the last AIO import."""
    import fcntl
    bid = validate(row)['bouquet_id']
    content, channels, skipped = prepared
    target = os.path.join(root, bid)
    mapping = target + '.aio.json'
    index = os.path.join(root, 'bouquets.tv')
    lock = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old, meta, current = _read(target), _read(mapping), _read(index)
        if ((old is not None and not _owned(bid, old, meta)) or
                (old is None and meta is not None and not _owned(bid, content, meta))):
            raise Conflict('unknown or edited bouquet')
        _check_refs(root, bid, channels)
        data = json.dumps({'version': 1, 'bouquet': bid, 'sha256': _sha(content),
                           'channels': channels}, sort_keys=True, ensure_ascii=False,
                          separators=(',', ':')).encode('utf-8')
        changes = [(target, old, content), (mapping, meta, data)]
        if not re.search(br'(?im)^#SERVICE\s+[^\r\n]*?FROM BOUQUET\s+"' +
                         re.escape(bid.encode('ascii')) + br'"', current or b''):
            base = current if current is not None else b'#NAME Bouquets (TV)\n'
            if base and not base.endswith(b'\n'):
                base += b'\n'
            link = '#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "%s" ORDER BY bouquet\n' % bid
            changes.append((index, current, base + link.encode('ascii')))
        _replace([item for item in changes if item[1] != item[2]])
        return len(channels), skipped
    finally:
        os.close(lock)


def open_picker(screen, session, status_key, lang='PL'):
    """On-demand catalogue. Downloads and file I/O never run on the GUI thread."""
    from Screens.ChoiceBox import ChoiceBox
    from Screens.MessageBox import MessageBox
    from twisted.internet import reactor
    from enigma import eDVBDB

    if getattr(screen, '_aio_loading', False):
        return
    initial_tab = getattr(screen, 'active_tab', None)

    def active():
        return (not getattr(screen, '_closed', False) and
                getattr(screen, 'active_tab', None) == initial_tab and
                getattr(screen, 'execing', True))

    def text(pl, en):
        value = pl if lang == 'PL' else en
        return value.encode('utf-8') if sys.version_info[0] == 2 else value

    def async_job(notice, job, success, failure):
        if screen._aio_loading or getattr(screen, '_closed', False):
            return
        screen._aio_loading = True
        status = screen[status_key]
        previous = status.getText()
        status.setText(notice)

        def finish(result, error):
            screen._aio_loading = False
            if getattr(screen, '_closed', False):
                return
            if status.getText() == notice:
                status.setText(previous)
            if not active():
                return
            if error:
                session.open(MessageBox, error, type=MessageBox.TYPE_ERROR, timeout=12)
            else:
                success(result)

        def worker():
            try:
                result, error = job(), None
            except Conflict:
                result, error = None, text('Konflikt pliku lub identyfikatora. Sprawdź własne zmiany w bukiecie.',
                                           'File or channel ID conflict. Check your local bouquet edits.')
            except Exception:
                result, error = None, failure
            reactor.callFromThread(finish, result, error)

        try:
            task = Thread(target=worker)
            task.daemon = True
            task.start()
        except Exception:
            finish(None, failure)

    def installed(result):
        count, omitted = result
        message = text('Zapisano kanałów: %d. Pominięto: %d.', 'Channels saved: %d. Skipped: %d.') % (count, omitted)
        try:
            eDVBDB.getInstance().reloadBouquets()
        except Exception:
            message += text('\nUruchom ponownie GUI, aby wczytać bukiet.', '\nRestart GUI to load the bouquet.')
        session.open(MessageBox, message, type=MessageBox.TYPE_INFO, timeout=8)

    def select(rows):
        choices = []
        for i, row in enumerate(rows):
            title = '%s (%d)' % (row['name'], row['count'])
            choices.append((text(title, title), i))

        def choose(choice):
            if not choice or choice not in choices or getattr(screen, '_closed', False):
                return
            row = rows[choice[1]]

            def preview(prepared):
                def confirm(yes):
                    if yes:
                        async_job(text('Zapisuję bukiet…', 'Saving bouquet…'),
                                  lambda: install(row, prepared), installed,
                                  text('Nie udało się zapisać bukietu.', 'Unable to save the bouquet.'))

                prompt = ('%s\n\n' % row['name'] +
                          ('Kanały: %d. Pominięto: %d.\nDodać lub odświeżyć tylko ten bukiet AIO?'
                           if lang == 'PL' else 'Channels: %d. Skipped: %d.\nAdd or refresh only this AIO bouquet?')
                          % (len(prepared[1]), prepared[2]))
                session.openWithCallback(confirm, MessageBox, text(prompt, prompt),
                                         type=MessageBox.TYPE_YESNO, default=False)

            async_job(text('Sprawdzam kanały…', 'Checking channels…'), lambda: prepare(row), preview,
                      text('Nie udało się pobrać lub zweryfikować bukietu. Otwórz katalog ponownie.',
                           'Download or verification failed. Reopen the catalogue.'))

        session.openWithCallback(choose, ChoiceBox, list=choices,
                                 title=text('AIO IPTV — wybierz bukiet', 'AIO IPTV — choose a bouquet'))

    screen._aio_loading = False
    async_job(text('Pobieram katalog AIO IPTV…', 'Loading AIO IPTV catalogue…'), catalogue, select,
              text('Katalog AIO IPTV niedostępny. Sprawdź połączenie, zegar i certyfikaty.',
                   'AIO IPTV unavailable. Check your connection, clock and certificates.'))
