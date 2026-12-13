"""Populate the local layer cache once, from a networked computer."""
import csv
import shutil
import subprocess
import tempfile
from email.parser import BytesParser
from http import HTTPStatus
import socket
import ssl
from http.client import HTTPException
from pathlib import Path
import struct
import time
from urllib.parse import quote
from urllib.request import urlopen
from urllib.error import HTTPError
import zlib

ROOT = 'https://pub-b6e3cd2ff6564f108faaf7405038ea67.r2.dev/moemoe%20assets/'
FOLDERS = {'hair_back': 'hair (back)', 'hair_front': 'hair (front)'}
BASE = Path(__file__).resolve().parent


def entries(manifest):
    with manifest.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            category = row['trait_type']
            path = Path(row['file'])
            if (len(path.parts) != 3 or path.parts[:2] != ('layers', category)
                    or category in ('.', '..') or path.suffix.lower() != '.png'):
                raise ValueError(f'Unexpected layer path: {path}')
            folder = FOLDERS.get(category, category)
            url = ROOT + quote(folder, safe='') + '/' + quote(path.name, safe='')
            yield url, manifest.parent/path


def valid(data):
    if not data.startswith(b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR'):
        return False
    pos = 8
    pixels = False
    while pos + 12 <= len(data):
        size,kind = struct.unpack_from('>I4s',data,pos)
        end = pos + 8 + size
        if end+4 > len(data) or zlib.crc32(data[pos+4:end]) != int.from_bytes(data[end:end+4],'big'):
            return False
        pixels |= kind == b'IDAT'
        if kind == b'IEND':
            return pixels and size == 0
        pos = end+4
    return False


def describe(error):
    if isinstance(error,HTTPError):
        label = {403:'Access denied',404:'File missing',429:'Rate limit'}.get(error.code,'Server error')
        return f'HTTP {error.code} {label}'
    cause = getattr(error,'reason',error)
    if isinstance(cause,ssl.SSLCertVerificationError):
        return 'TLS certificate / clock'
    if isinstance(cause,ssl.SSLError):
        return 'TLS connection failed'
    if isinstance(cause,socket.gaierror):
        return 'DNS lookup failed'
    if isinstance(cause,TimeoutError):
        return 'Connection timed out'
    if isinstance(cause,ValueError):
        return 'Invalid PNG response'
    if isinstance(cause,HTTPException):
        return 'Incomplete response'
    code = getattr(cause,'errno',None)
    return {13:'Permission denied',28:'Storage full',30:'Read-only storage',
            101:'Network unreachable',111:'Connection refused'}.get(
            code, f'OS error {code}' if code else type(cause).__name__[:22])


CURL = shutil.which('curl')
LIMIT = 32*1024*1024


def request_image(url):
    if not CURL:
        with urlopen(url,timeout=30) as response:
            return response.read(LIMIT+1)
    with tempfile.TemporaryDirectory() as tmp:
        headers = Path(tmp)/'headers'
        body = Path(tmp)/'image'
        result = subprocess.run([
            CURL,'--disable','-sS','-L','--proto','=https','--max-time','30',
            '--max-filesize',str(LIMIT),'-D',str(headers),'-o',str(body),
            '-w','%{http_code}',url
        ],capture_output=True)
        if result.returncode:
            detail = result.stderr.decode(errors='replace').strip()
            exception = {6:socket.gaierror,28:TimeoutError,60:ssl.SSLCertVerificationError,
                         63:ValueError}.get(result.returncode,OSError)
            raise exception(detail)
        code = int(result.stdout)
        if not 200 <= code < 300:
            last = headers.read_bytes().strip().split(b'\r\n\r\n')[-1]
            fields = BytesParser().parsebytes(last.partition(b'\n')[2])
            reason = HTTPStatus(code).phrase if code in HTTPStatus._value2member_map_ else 'HTTP error'
            raise HTTPError(url,code,reason,fields,None)
        with body.open('rb') as stream:
            return stream.read(LIMIT+1)


def fetch(url):
    for attempt in range(3):
        try:
            data = request_image(url)
            if len(data)>LIMIT or not valid(data):
                raise ValueError('Invalid or oversized PNG')
            return data
        except (OSError,ValueError,HTTPException) as error:
            if isinstance(error,HTTPError) and error.code == 429 and attempt < 2:
                delay = (error.headers or {}).get('Retry-After','')
                seconds = int(delay) if delay.isdecimal() else 15*(attempt+1)
                if seconds > 60:
                    raise
                time.sleep(max(1,seconds))
                continue
            if attempt == 2 or (isinstance(error,HTTPError) and error.code in (403,404)) or isinstance(getattr(error,'reason',error),ssl.SSLCertVerificationError):
                raise
            time.sleep(2**attempt)


def cache(url,path):
    if path.is_file() and valid(path.read_bytes()):
        return
    data = fetch(url)
    path.parent.mkdir(parents=True,exist_ok=True)
    temp = path.with_suffix('.png.part')
    temp.write_bytes(data)
    temp.replace(path)
    return path


def main():
    print('Downloader:', CURL or 'Python urllib (curl unavailable)',flush=True)
    manifest = BASE/'traits.csv'
    if not manifest.exists():
        manifest = BASE/'moe-live.csv'
    jobs = list(entries(manifest if manifest.exists() else BASE/'moe.csv'))
    failed = 0
    for i,(url,path) in enumerate(jobs,1):
        try:
            cache(url,path)
        except (OSError,ValueError,HTTPException) as error:
            print(f'{url}: {error}',flush=True)
            failed += 1
            if failed == i == 3:
                raise SystemExit('First three downloads failed. Check connectivity and retry.')
        if i%10 == 0 or i == len(jobs):
            print(f'{i-failed}/{len(jobs)} cached',flush=True)
    if failed:
        raise SystemExit(f'{failed} failed. Run again to retry missing layers.')


if __name__ == '__main__':
    main()
