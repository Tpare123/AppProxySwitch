"""Manual release discovery. Never download or execute an installer here."""
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from http.client import HTTPException
import json
import re
import time
from urllib.error import HTTPError
from urllib.request import Request, HTTPRedirectHandler, build_opener

VERSION = '1.0.1'
APP_ID = 'Tpare123.AppProxySwitch'
AUTHOR = 'Tpare123'
REPO = AUTHOR + '/AppProxySwitch'
WEB = 'https://github.com/' + REPO
API = 'https://api.github.com/repos/' + REPO + '/releases/latest'
SITE = 'https://tpare123.github.io/#daily'


@dataclass(frozen=True)
class Result:
    status: str
    version: str = ''
    digest: str = ''


def version_key(version):
    match = re.fullmatch(r'(\d{1,8})\.(\d{1,8})\.(\d{1,8})(?:-beta\.(\d{1,8}))?', version)
    if not match:
        raise ValueError('Unsupported version')
    return tuple(map(int, match.groups()[:3])) + (match[4] is None, int(match[4] or 0))


def parse_release(data, current=VERSION):
    if not isinstance(data, dict) or data.get('draft') is not False or data.get('prerelease') is not False:
        raise ValueError('Expected stable release')
    tag = data.get('tag_name')
    if not isinstance(tag, str) or not tag.startswith('v') or '-' in tag or data.get('html_url') != WEB+'/releases/tag/'+tag:
        raise ValueError('Wrong release')
    version = tag[1:]
    remote, local = version_key(version), version_key(current)
    name = f'AppProxySwitch-{version}-win64-Setup.exe'
    assets = data.get('assets')
    if not isinstance(assets, list):
        raise ValueError('Missing assets')
    matches = [a for a in assets if isinstance(a, dict) and a.get('name') == name]
    if len(matches) != 1:
        raise ValueError('Missing or ambiguous Windows installer')
    asset = matches[0]
    digest = asset.get('digest')
    if (asset.get('state') != 'uploaded' or type(asset.get('size')) is not int or asset['size'] <= 0
            or asset.get('browser_download_url') != WEB+'/releases/download/'+tag+'/'+name
            or not isinstance(digest, str) or not re.fullmatch('sha256:[0-9a-f]{64}',digest)):
        raise ValueError('Invalid installer metadata')
    status = 'new' if remote > local else 'current' if remote == local else 'ahead'
    return Result(status, version, digest[7:])


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def retry_delay(headers):
    retry = headers.get('Retry-After','')
    try:
        if retry.isdecimal():
            return max(1,int(retry))
        if retry:
            return max(1,parsedate_to_datetime(retry).timestamp()-time.time())
        if headers.get('X-RateLimit-Remaining')=='0':
            return max(1,int(headers['X-RateLimit-Reset'])-time.time())
    except (KeyError, ValueError, TypeError, OverflowError):
        pass
    return 60


class Checker:
    def __init__(self, request=None):
        self.request = request
        self.etag = None
        self.cached = None
        self.retry_at = 0

    def check(self):
        if time.monotonic() < self.retry_at:
            return Result('limited')
        headers = {'User-Agent':'AppProxySwitch', 'Accept':'application/vnd.github+json'}
        if self.etag:
            headers['If-None-Match'] = self.etag
        try:
            get = self.request or build_opener(NoRedirect()).open
            with get(Request(API,headers=headers),timeout=8) as response:
                raw = response.read(524289)
                if len(raw)>524288:
                    return Result('invalid')
                result = parse_release(json.loads(raw))
                self.etag = response.headers.get('ETag')
                self.cached = result
                return result
        except HTTPError as exc:
            exc.close()
            if exc.code == 304 and self.cached:
                return self.cached
            if exc.code in (403,429) or exc.headers.get('Retry-After'):
                self.retry_at = time.monotonic()+retry_delay(exc.headers)
                return Result('limited')
            return Result('missing' if exc.code==404 else 'offline')
        except (ValueError, TypeError, RecursionError):
            return Result('invalid')
        except (OSError, HTTPException):
            return Result('offline')
