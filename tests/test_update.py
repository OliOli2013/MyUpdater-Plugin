import ast
import io
import json
import os
import re
import shutil
import tempfile
import unittest
from unittest.mock import Mock, MagicMock, mock_open, patch
from pathlib import Path

root = Path(__file__).resolve().parents[1]
src = next(root.glob('usr/**/plugin_enhanced.py')).read_text()
scope = dict(MessageBox=Mock(),io=io,os=os,tempfile=tempfile,re=re,json=json,shutil=shutil,
             PLUGIN_TMP_PATH='/tmp',subprocess=Mock(),log=Mock(),reactor=Mock(),fileExists=os.path.exists,
             VER=(root/'version.txt').read_text().strip(),reload_settings_python=Mock())
for node in ast.walk(ast.parse(src)):
    if isinstance(node,ast.FunctionDef) and node.name in ('msg','get_repo_lists','get_s4a_lists','merge_channel_lists','version_key','runChannelListSelected','_install_parsed_bouquet','_onUpdate'):
        exec(compile(ast.Module(body=[node],type_ignores=[]),'plugin.py','exec'), scope)


class Imports(unittest.TestCase):
    def test_restore_s4a_and_deduplicate(self):
        with patch.object(io,'open',mock_open(read_data='bzyk83_url: https://example.invalid/bzyk.zip\nbzyk83_version: 2026-12-17\njakitaki_1x1_url: https://example.invalid/jakitaki.zip\n')):
            other = scope['get_s4a_lists']()
        self.assertTrue(any('Bzyk83' in title for title, _ in other))
        primary = [('JakiTaki 13E - JakiTaki (2026-11-27)', 'archive:https://github.com/x/y/raw/main/j.zip'),
                   ('JakiTaki 13E UHD', 'archive:https://example.invalid/uhd.zip')]
        result = scope['merge_channel_lists'](primary, other+[('copy', 'archive:https://raw.githubusercontent.com/x/y/main/j.zip')])
        self.assertEqual(len(result),3)
        self.assertTrue(any('Bzyk83' in title for title, _ in result))

    def test_compare(self):
        obj=MagicMock()
        check=scope['_onUpdate']
        for val in ('V5.4 Enhanced','5.4.0','V5.3 Enhanced','5.3.0','V5.2 Enhanced','html'):
            check(obj,val,'url')
        obj.session.openWithCallback.assert_not_called()
        check(obj,'V5.10 Enhanced','url')
        obj.session.openWithCallback.assert_called_once()

    def test_addresses(self):
        url='https://example.invalid:8080/lista.m3u?q=1&b=2'
        for kind,method in [('M3U','install_m3u_as_bouquet'), ('BOUQUET','install_bouquet_reference')]:
            data=dict(type=kind,url=url,name='Polska: TV',bouquet_id='userbouquet.test.tv')
            with patch.object(io,'open',mock_open(read_data=json.dumps([data,data]))):
                items=scope['get_repo_lists']()
            self.assertEqual(len(items),1)
            obj=MagicMock()
            scope['runChannelListSelected'](obj,items[0])
            getattr(obj,method).assert_called_once_with(items[0][0],url,data['bouquet_id'],data['name'])

    def test_import_and_reload(self):
        with tempfile.TemporaryDirectory() as d:
            obj=MagicMock(wait_message_box=None)
            source=Path(d)/'input'
            source.write_text('#NAME Telewizja')
            tree=ast.parse(src.replace('"/etc/enigma2"', repr(d)))
            node=next(f for f in ast.walk(tree) if getattr(f,'name',None)=='_install_parsed_bouquet')
            env=dict(scope,reload_settings_python=Mock())
            exec(compile(ast.Module(body=[node],type_ignores=[]),'plugin.py','exec'),env)
            for _ in range(2):
                env['_install_parsed_bouquet'](obj,str(source),'userbouquet.test.tv')
            self.assertEqual((Path(d)/'bouquets.tv').read_text().count('userbouquet.test.tv'),1)
            self.assertEqual(env['reload_settings_python'].call_count,2)

    def test_failure_does_not_reload(self):
        obj=MagicMock(wait_message_box=None)
        with patch.object(tempfile,'mkstemp',side_effect=IOError('full')):
            scope['_install_parsed_bouquet'](obj,'unused','userbouquet.test.tv')
        scope['reload_settings_python'].assert_not_called()
