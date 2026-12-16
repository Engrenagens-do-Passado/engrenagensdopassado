"""Run with python3 -B test_server.py. All requests use a temporary loopback instance."""
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase, main
from unittest.mock import patch
import import_capture
import json
import server


class ReviewTest(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        server.ROOT = root = Path(tmp.name)
        server.FOOTAGE = root/'footage'
        server.STATE = root/'targets.json'
        (root/'media').mkdir()
        (root/'media/reference.mp4').write_bytes(b'abcdefgh')
        cls.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Review)
        cls.addClassCleanup(cls.http.server_close)
        cls.addClassCleanup(cls.http.shutdown)
        Thread(target=cls.http.serve_forever, daemon=True).start()

    def setUp(self):
        (server.ROOT/'media/test.mp4').write_bytes(b'12345678')
        rows = [dict(id=str(i), start=i*10, title=str(i), clip='', offset=0, note='', thumb='a')
                for i in range(3)]
        server.STATE.write_text(json.dumps(dict(revision=0, rows=rows, duration=30)))

    def request(self, path='/api/targets', data=None, status=200, method='GET', **headers):
        host, port = self.http.server_address
        client = HTTPConnection(host, port, timeout=5)
        if data is not None:
            method = 'POST'
            headers.setdefault('Origin', f'http://{host}:{port}')
            headers['Content-Type'] = 'application/json'
            data = json.dumps(data)
        client.request(method, path, data, headers)
        response = client.getresponse()
        self.tag = response.getheader('ETag')
        self.assertEqual(status, response.status)
        body = response.read()
        client.close()
        return json.loads(body) if path == '/api/targets' and status == 200 else body

    def test_polling(self):
        doc = self.request()
        tag = self.tag
        self.assertTrue(tag)
        self.assertEqual(self.request(status=304, **{'If-None-Match':tag}), b'')
        self.assertEqual(self.tag, tag)
        self.request(data=dict(id='1', action='note', note='mudou', revision=0))
        edited = self.request(**{'If-None-Match':tag})
        self.assertNotEqual(self.tag, tag)
        self.assertEqual(edited['clipVersions'], doc['clipVersions'])
        media = server.ROOT/'media'
        tag = self.tag
        incoming = media/'incoming.part'
        incoming.write_bytes(b'87654321')
        self.request(status=304, **{'If-None-Match':tag})
        incoming.replace(media/'test.mp4')
        updated = self.request(**{'If-None-Match':tag})
        self.assertNotEqual(updated['clipVersions'], doc['clipVersions'])
        self.assertEqual(updated['revision'], edited['revision'])
        self.assertEqual(self.request('/media/test.mp4?v=2', Range='bytes=0-2', status=206), b'876')

    def test_auto_cover(self):
        # Isolate the importer's media and API, keeping the real atomic publish and HTTP edit.
        doc = json.loads(server.STATE.read_text())
        doc['rows'][0].update(id='cover', clip='dev8.mp4', offset=0.125)
        server.STATE.write_text(json.dumps(doc))
        video = server.ROOT/'dev8.mp4'
        video.write_bytes(b'capture')
        probe = b'{"streams":[{"codec_name":"h264","duration":12}]}'
        with patch.object(import_capture, 'MEDIA', server.ROOT/'media'), \
             patch.object(import_capture, 'api', lambda change=None:self.request(data=change)), \
             patch.object(import_capture.subprocess, 'check_output', return_value=probe):
            import_capture.publish('cover',video,auto_cover=True)
            result = self.request()
            name = result['rows'][0]['clip']
            self.addCleanup((server.ROOT/'media'/name).unlink)
            self.assertRegex(name, r'^dev8-[0-9a-f]{16}\.mp4$')
            self.assertEqual(result['rows'][0]['offset'], 0.125)
            self.assertEqual(self.request('/media/'+name), b'capture')
            import_capture.publish('cover',video,auto_cover=True)
            self.assertEqual(self.request()['revision'], 1)
            self.request(data=dict(id='cover',action='clip',clip='test.mp4',revision=1))
            import_capture.publish('cover',video,auto_cover=True)
            self.assertEqual(self.request()['rows'][0]['clip'], 'test.mp4')

    def test_ranges_and_paths(self):
        path = '/media/reference.mp4'
        self.assertEqual(self.request(path, method='HEAD'), b'')
        self.assertEqual(self.request(path, Range='bytes=1-3', status=206), b'bcd')
        self.assertEqual(self.request(path, Range='bytes=-3', status=206), b'fgh')
        self.assertEqual(self.request(path, Range='bytes=6-', status=206), b'gh')
        for header in ('bytes=8-', 'bytes=-', 'bytes=7-3'):
            self.request(path, Range=header, status=416)
        self.request('/media/%2e%2e/targets.json',status=404)
        self.request('/server.py',status=404)

    def test_footage(self):
        root = server.FOOTAGE
        (root/'marcus').mkdir(parents=True)
        (root/'thumbs').mkdir()
        key = 'marcus/20261216-011650Z-marcus-123456789abc.mp4'
        (root/key).write_bytes(b'abcdefgh')
        (root/'marcus/private.mp4').write_bytes(b'ignored')
        (root/'thumbs'/(Path(key).stem+'.jpg')).write_bytes(b'image')
        result = json.loads(self.request('/api/footage'))
        self.assertEqual(result,[dict(key=key,size=8,thumb=True,diagnostic=False)])
        self.request('/api/footage',status=304,**{'If-None-Match':self.tag})
        (root/'diagnostics.txt').write_text(key+'\n')
        self.assertTrue(json.loads(self.request('/api/footage'))[0]['diagnostic'])
        self.assertEqual(self.request('/footage/'+key,Range='bytes=3-5',status=206),b'def')
        self.assertEqual(self.request('/poster/'+key),b'image')
        self.request('/footage/marcus/private.mp4',status=404)
        self.request('/footage/%2e%2e/targets.json',status=404)
        self.request('/footage/diagnostics.txt',status=404)

    def test_flycast_preview(self):
        key = 'dc/20261216-181440Z-dc-bastiao-123456789abc.mp4'
        path = server.FOOTAGE/key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'abcdefgh')
        self.addCleanup(path.unlink)
        self.assertIn(key, [item['key'] for item in json.loads(self.request('/api/footage'))])
        self.assertEqual(self.request('/footage/'+key, Range='bytes=2-4', status=206), b'cde')
        self.request('/footage/dc/Engrenagens.elf', status=404)

    def test_gopher64_replay(self):
        key = 'n64/20261216-181854Z-n64-steps-v1-1797445065265350116-100e57269340.mp4'
        path = server.FOOTAGE/key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'abcdefgh')
        self.addCleanup(path.unlink)
        item = next(t for t in json.loads(self.request('/api/footage')) if t['key']==key)
        self.assertTrue(item['diagnostic'])
        self.assertEqual(self.request('/footage/'+key, Range='bytes=2-4', status=206), b'cde')
        self.request('/footage/n64/Engrenagens.z64', status=404)
        self.request('/footage/n64/steps.mp4', status=404)

    def test_gamecube_preview(self):
        key = 'gamecube/20261216-181457Z-gamecube-bastiao-1797444877160819103-123456789abc.mp4'
        path = server.FOOTAGE/key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'abcdefgh')
        self.addCleanup(path.unlink)
        self.assertIn(key, [item['key'] for item in json.loads(self.request('/api/footage'))])
        self.assertEqual(self.request('/footage/'+key, Range='bytes=1-4', status=206), b'bcde')
        self.request('/footage/gamecube/game.gcm', status=404)
        self.request('/footage/gamecube/bastiao.mp4', status=404)

    def test_walk_recordings(self):
        root = server.FOOTAGE/'walk'
        root.mkdir(parents=True)
        for name in ('walk','walk-clean','walk-session'):
            key = f'walk/20261216-015240Z-{name}-123456789abc.mp4'
            (server.FOOTAGE/key).write_bytes(b'abcdefgh')
            self.assertEqual(self.request('/footage/'+key,Range='bytes=0-2',status=206),b'abc')
        takes = json.loads(self.request('/api/footage'))
        self.assertEqual(len([t for t in takes if t['key'].startswith('walk/')]),3)

    def test_motion(self):
        routes = json.loads(self.request('/api/motion'))
        self.assertEqual(set(routes), {'passarela','portao'})
        for route in routes.values():
            ticks = [sample[0] for sample in route['pad']]
            self.assertEqual(ticks,sorted(set(ticks)))
            self.assertEqual(ticks[0],0)
            self.assertLess(ticks[-1],621)
            self.assertTrue(all(n in ticks for n,label in route['cues']))

    def test_obs_metrics_follow_the_video_hash(self):
        directory=server.ROOT/'data'
        directory.mkdir(exist_ok=True)
        metrics=directory/'metrics-abcdef123456.json'
        metrics.write_text('{"track":')
        self.addCleanup(metrics.unlink)
        keys=['obs/20261216-122300Z-obs-replay-abcdef123456.mp4',
              'obs/20261216-122347Z-obs-cpu100-123456abcdef.mp4']
        for key in keys:
            path=server.FOOTAGE/key
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(b'abc')
            self.addCleanup(path.unlink)
        def videos():
            return {v['key']:v for v in json.loads(self.request('/api/footage'))}
        self.assertNotIn('metrics',videos()[keys[0]])
        previous=self.tag
        sample=dict(track='2973951393', samples=[[550,590,1373,64,7800]])
        metrics.write_text(json.dumps(sample))
        takes=videos()
        self.assertNotEqual(previous,self.tag)
        self.assertEqual(takes[keys[0]]['metrics'],sample)
        self.assertNotIn('metrics',takes[keys[1]])

    def test_obs_requires_the_archived_video(self):
        key='obs/20261216-023338Z-obs-pc-123456789abc.mp4'
        source=server.FOOTAGE/key
        source.parent.mkdir(exist_ok=True,parents=True)
        session=server.ROOT/'data/obs.json'
        session.parent.mkdir(exist_ok=True)
        session.write_text(json.dumps(dict(video=key,duration=120.05)))
        self.addCleanup(session.unlink)
        self.assertNotIn('obs',json.loads(self.request('/api/motion')))
        source.write_bytes(b'012345')
        self.addCleanup(source.unlink)
        self.assertEqual(json.loads(self.request('/api/motion'))['obs']['video'],key)
        passage=server.ROOT/'data/passage.json'
        passage.write_text(json.dumps(dict(video=key,start=98,duration=30)))
        self.addCleanup(passage.unlink)
        tracks=json.loads(self.request('/api/motion'))
        self.assertEqual((tracks['obs']['duration'],tracks['passage']['start']),(120.05,98))
        self.assertEqual(self.request('/footage/'+key,Range='bytes=2-3',status=206),b'23')
        self.request('/footage/inputs/private.csv',status=404)

    def test_trimmed_start(self):
        doc = self.request()
        doc['rows'][0]['start'] = 3.125
        server.STATE.write_text(json.dumps(doc))
        edit = dict(id='0', action='edit', start=3.125, end=9, title='Title', revision=0)
        self.request(data=dict(edit, start=0), status=400)
        self.request(data=dict(edit, start=4), status=400)
        result = self.request(data=edit)
        self.assertEqual([r['start'] for r in result['rows']], [3.125,9,20])

    def test_edits(self):
        self.assertEqual(self.request()['clips'], ['test.mp4'])
        edit = dict(id='1', action='edit', start=8, end=21, title='Teste', revision=0)
        self.request(data=edit, Origin='http://elsewhere', status=403)
        self.request(data=dict(edit, end=31), status=400)
        self.request(data=dict(edit, start=22), status=400)
        self.request(data=edit)
        self.request(data=edit, status=409)
        self.request(data=dict(id='1', action='clip', clip='../test.mp4', revision=1),status=400)
        self.request(data=dict(id='1', action='clip', clip='test.mp4', revision=1))
        self.request(data=dict(id='1', action='offset', offset=-1.2, revision=2))
        self.request(data=dict(id='1', action='note', note='Anotação', revision=3))
        self.request(data=dict(id='1', action='split', title='Parte 2', start=15, revision=4))
        doc = self.request()
        self.assertEqual([r['start'] for r in doc['rows']], [0,8,15,21])
        self.assertEqual(doc['rows'][1]['offset'], -1.2)
        self.assertEqual(doc['rows'][1]['note'], 'Anotação')
        self.assertEqual(doc['rows'][2]['clip'], '')
        self.assertEqual(doc['revision'], 5)


if __name__ == '__main__':
    main()
