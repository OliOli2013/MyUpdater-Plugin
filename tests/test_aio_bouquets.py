# -*- coding: utf-8 -*-
"""Offline regressions for optional AIO bouquets and interoperability."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(next(ROOT.rglob('aio_bouquets.py')).parent))
import aio_bouquets as aio

SAMPLE = ('#EXTM3U\n#EXTINF:-1 tvg-id="Kanal.pl@HD" tvg-logo="https://example.org/logo.png" '
          'group-title="Movies, Music",Kanał, HD\nhttps://example.org:9001/show?q=one&v=2\n').encode()


def row(key='pl', data=SAMPLE, count=1):
    return {'id': 'aio_world_' + key, 'name': 'AIO – Polska', 'type': 'M3U',
            'bouquet_id': 'userbouquet.aio_world_' + key + '.tv', 'count': count,
            'sha256': hashlib.sha256(data).hexdigest(),
            'url': aio.BASE + 'bouquets/' + key + '.m3u'}


def prepare(item, data=SAMPLE):
    with patch.object(aio, '_get', return_value=data):
        return aio.prepare(item)


class BouquetImport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.item = row()
        self.index = self.root / 'bouquets.tv'
        self.index.write_bytes(b'#NAME TV\r\n#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "userbouquet.mine.tv" ORDER BY bouquet')
        self.tv = self.root / self.item['bouquet_id']
        self.meta = Path(str(self.tv) + '.aio.json')

    def test_strict_catalogue(self):
        with patch.object(aio, '_get', return_value=json.dumps([row(), row('pol')]).encode()):
            self.assertEqual(aio.catalogue(), [row()])
        for change in (dict(url='https://example.org/x'), dict(count=True), dict(sha256='x'),
                       dict(bouquet_id='../a.tv'), dict(name='a\nb'), dict(id='legacy')):
            with self.assertRaises(ValueError):
                aio.validate(dict(row(), **change))
        for bad in (dict(count=3), dict(sha256='0'*64)):
            with self.assertRaises(ValueError):
                prepare(dict(row(), **bad))

    def test_existing_m3u_retains_http_but_managed_requires_https(self):
        mixed = SAMPLE + b'#EXTINF:-1 tvg-id="Old.pl@SD",Old HTTP\nhttp://example.org:8080/a?x=1&y=2\n'
        body, channels, skipped = aio.parse_lines(iter(mixed.decode().splitlines()), 'Legacy')
        self.assertEqual((len(channels), skipped), (2, 0))
        self.assertIn(b'http%3a//example.org%3a8080/a?x=1&y=2', body)
        self.assertIn(b'https%3a//example.org%3a9001/show', body)
        managed, accepted, skipped = prepare(row(data=mixed, count=2), mixed)
        self.assertEqual((len(accepted), skipped), (1, 1))
        self.assertNotIn(b'http%3a//', managed)

    def test_parser(self):
        data = SAMPLE + b''.join([
            b'#EXTINF:-1 tvg-id="dup.pl",Copy\nhttps://example.org:9001/show?q=one&v=2\n',
            b'#EXTINF:-1 tvg-id="A.pl",A\n#EXTVLCOPT:http-user-agent=X\nhttps://example.org/a\n',
            b'#EXTINF:-1 tvg-id="B.pl",B\n#EXTHTTP:{"Cookie":"x"}\nhttps://example.org/b\n',
            b'#EXTINF:-1 tvg-id="C.pl" http-referrer="x",C\nhttps://example.org/c\n',
            b'#EXTINF:-1 tvg-id="D.pl",D\nhttps://example.org/d|User-Agent=X\n',
            b'#EXTINF:-1 tvg-id="E.pl",E\nhttp://example.org/e\n',
            b'#EXTINF:-1 tvg-id="F.pl",F\nhttps://a:b@example.org/f\n',
            b'#EXTINF:-1 tvg-id="G.pl",G\nhttps://example.org/%0a#SERVICE\n',
            b'#EXTINF:-1 tvg-id="H.pl",H\n#KODIPROP:inputstream.adaptive.license_key=x\nhttps://example.org/h\n'])
        body, channels, skipped = prepare(row(data=data, count=10), data)
        self.assertEqual((len(channels), skipped, body.count(b'#SERVICE ')), (1, 9, 1))
        self.assertIn(b'https%3a//example.org%3a9001/show?q=one&v=2', body)
        self.assertEqual(channels[0]['name'], 'Kanał, HD')
        self.assertEqual(channels[0]['id'], 'Kanal.pl@HD')
        self.assertEqual(len(channels[0]['ref'].split(':')), 11)
        self.assertEqual(channels[0]['logo'], 'https://example.org/logo.png')

    def test_install_reinstall_and_preserve(self):
        original = self.index.read_bytes()
        mine = self.root / 'userbouquet.mine.tv'
        mine.write_bytes(b'#NAME Mine\n#SERVICE 1:0:1:3E26:2EE0:13E:820000:0:0:0:\n')
        before = mine.read_bytes()
        first = prepare(self.item)
        self.assertEqual(aio.install(self.item, first, str(self.root)), (1, 0))
        data = SAMPLE.replace(b'/show', b'/new')
        latest = row(data=data)
        self.assertEqual(aio.install(latest, prepare(latest, data), str(self.root)), (1, 0))
        self.assertIn(b'/new', self.tv.read_bytes())
        self.assertEqual(mine.read_bytes(), before)
        self.assertTrue(self.index.read_bytes().startswith(original))
        self.assertEqual(self.index.read_bytes().count(self.tv.name.encode()), 1)
        doc = json.loads(self.meta.read_bytes())
        self.assertEqual(doc['sha256'], hashlib.sha256(self.tv.read_bytes()).hexdigest())
        self.assertEqual(doc['channels'], first[1])
        self.assertNotIn('/new', self.meta.read_text())
        aio.install(row('world'), first, str(self.root))
        self.tv.write_bytes(b'#NAME Local')
        with self.assertRaises(aio.Conflict):
            aio.install(latest, first, str(self.root))
        self.assertEqual(self.tv.read_bytes(), b'#NAME Local')

    def test_foreign_file_symlink_ref_and_collision(self):
        parsed = prepare(self.item)
        self.tv.write_bytes(b'mine')
        with self.assertRaises(aio.Conflict):
            aio.install(self.item, parsed, str(self.root))
        self.tv.unlink()
        self.tv.symlink_to(self.index)
        with self.assertRaises(aio.Conflict):
            aio.install(self.item, parsed, str(self.root))
        self.tv.unlink()
        (self.root / 'userbouquet.other.tv').write_bytes(parsed[0])
        with self.assertRaises(aio.Conflict):
            aio.install(self.item, parsed, str(self.root))
        with patch.object(aio, 'service_ref', return_value='same:'):
            with self.assertRaises(aio.Conflict):
                aio.parse_m3u(SAMPLE + SAMPLE.replace(b'Kanal', b'Drugi').replace(b'/show', b'/other'), 'X', True)

    def test_index_failure_rolls_back(self):
        original = self.index.read_bytes()
        rename = os.rename
        def fail_index(source, target):
            if target == str(self.index):
                raise OSError('simulated full filesystem')
            rename(source, target)
        with patch.object(aio.os, 'rename', side_effect=fail_index):
            with self.assertRaises(OSError):
                aio.install(self.item, prepare(self.item), str(self.root))
        self.assertEqual(self.index.read_bytes(), original)
        self.assertEqual(list(self.root.iterdir()), [self.index])


    def test_https_allowlist_limit_and_redirect(self):
        import urllib.request
        with patch.object(urllib.request, 'build_opener') as build:
            stream = build.return_value.open.return_value
            stream.getcode.return_value = 200
            stream.geturl.return_value = aio.CATALOG
            stream.read.return_value = b'123'
            self.assertEqual(aio._get(aio.CATALOG, 4), b'123')
            stream.close.assert_called_once()
            self.assertEqual(stream.read.call_args.args[0], 5)
            self.assertIsNone(build.call_args.args[0].redirect_request())
            with self.assertRaises(ValueError):
                aio._get(aio.CATALOG, 1)
            with self.assertRaises(ValueError):
                aio._get(aio.CATALOG + '?redirect', 4)
            stream.geturl.return_value = 'http://example.org'
            with self.assertRaises(ValueError):
                aio._get(aio.CATALOG, 4)

    def test_picker_confirm_cancel_close(self):
        jobs = []
        class Screen(dict):
            _closed = False
        class Task:
            def __init__(self, target):
                self.start = lambda: jobs.append(target)
        class Message:
            TYPE_ERROR, TYPE_INFO, TYPE_YESNO = 1, 2, 3

        screen = Screen(info=Mock())
        session = Mock()
        db = Mock()
        imports = {'Screens.ChoiceBox': SimpleNamespace(ChoiceBox=object),
                   'Screens.MessageBox': SimpleNamespace(MessageBox=Message),
                   'enigma': SimpleNamespace(eDVBDB=db),
                   'twisted.internet': SimpleNamespace(reactor=SimpleNamespace(
                       callFromThread=lambda fn, *args: fn(*args)))}
        def fetch(url, limit):
            return json.dumps([row()]).encode() if url == aio.CATALOG else SAMPLE
        with patch.dict(sys.modules, imports), patch.object(aio, 'Thread', Task), \
                patch.object(aio, '_get', side_effect=fetch), patch.object(aio, 'install', return_value=(1, 0)) as write:
            for _ in range(2):
                aio.open_picker(screen, session, 'info')
            self.assertEqual(len(jobs), 1)
            jobs.pop()()
            call = session.openWithCallback.call_args
            choose, selection = call.args[0], call.kwargs['list'][0]
            choose(None)
            self.assertFalse(jobs)
            choose(selection)
            jobs.pop()()
            confirm = session.openWithCallback.call_args
            self.assertFalse(confirm.kwargs['default'])
            confirm.args[0](False)
            self.assertFalse(jobs)
            write.assert_not_called()
            confirm.args[0](True)
            jobs.pop()()
            write.assert_called_once()
            db.getInstance.return_value.reloadBouquets.assert_called_once()
            session.openWithCallback.reset_mock()
            aio.open_picker(screen, session, 'info')
            screen._closed = True
            jobs.pop()()
            session.openWithCallback.assert_not_called()


if __name__ == '__main__':
    unittest.main()
