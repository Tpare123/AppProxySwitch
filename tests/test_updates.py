import io
import json
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from updates import API, WEB, Checker, parse_release, VERSION


def sample(v=VERSION):
    name = f'AppProxySwitch-{v}-win64-Setup.exe'
    return dict(tag_name='v'+v, draft=False, prerelease=False,
                html_url=WEB+'/releases/tag/v'+v,
                assets=[dict(name=name, size=42, state='uploaded', digest='sha256:'+'a'*64,
                             browser_download_url=WEB+'/releases/download/v'+v+'/'+name)])


class Updates(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(parse_release(sample(), '1.0.0').status, 'new')
        self.assertEqual(parse_release(sample(), '0.9.9').status, 'new')
        self.assertEqual(parse_release(sample(), '1.0.0-beta.8').status, 'new')
        self.assertEqual(parse_release(sample(VERSION)).status, 'current')
        self.assertEqual(parse_release(sample('1.10.0'),'1.9.0').status, 'new')
        self.assertEqual(parse_release(sample(),'2.0.0').status, 'ahead')

    def test_wrong_source_or_package(self):
        for change in [dict(prerelease=True),dict(draft=True),dict(tag_name='v2.0.0-beta.1'),
                       dict(html_url='https://example.invalid'),dict(assets=[])]:
            with self.assertRaises(ValueError):
                parse_release(dict(sample(), **change))
        for change in [dict(digest=None),dict(size=0),dict(state='open'),dict(name='wrong-arm64.exe'),
                       dict(browser_download_url='https://evil.invalid/a.exe')]:
            bad=sample()
            bad['assets'][0].update(change)
            with self.assertRaises(ValueError):parse_release(bad)

    def test_rate_limit(self):
        request=Mock(side_effect=HTTPError(API,429,'',{'Retry-After':'60'},None))
        checker=Checker(request)
        for _ in range(2):self.assertEqual(checker.check().status,'limited')
        request.assert_called_once()

    def test_in_memory_etag(self):
        response=io.BytesIO(json.dumps(sample()).encode())
        response.headers={'ETag':'"etag"'}
        request=Mock(side_effect=[response,HTTPError(API,304,'',{},None)])
        checker=Checker(request)
        self.assertEqual(checker.check().status,'current')
        self.assertEqual(checker.check().status,'current')
        self.assertEqual(request.call_args.args[0].get_header('If-none-match'),'"etag"')
        self.assertEqual(request.call_args.args[0].full_url,API)

    def test_failures(self):
        for ex,status in [(OSError(),'offline'),(TimeoutError(),'offline'),
                          (HTTPError(API,404,'',{},None),'missing')]:
            self.assertEqual(Checker(Mock(side_effect=ex)).check().status,status)
        for body in [b'{}',b'bad json',b'[]',b'x'*600000]:
            self.assertEqual(Checker(Mock(return_value=io.BytesIO(body))).check().status,'invalid')
