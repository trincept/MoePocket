"""One-time download and conversion. Uses only Python's standard library."""
import argparse
import csv
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import shutil
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen
import uuid

ROOT = 'https://moe-traits.bluudamage.workers.dev/'
BASE = Path(__file__).resolve().parent


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get('href', '')
        if tag == 'a' and ('.csv' in href.lower() or 'download' in dict(attrs)):
            self.links.append(href)


def fetch(url, limit=64000000):
    if urlsplit(url).scheme != 'https':
        raise ValueError('Only HTTPS downloads are supported')
    with urlopen(url, timeout=30) as response:
        data = response.read(limit+1)
        if len(data) > limit:
            raise ValueError('Download too large')
        return data, response.url


def source(location):
    if not location.startswith('https://'):
        file = Path(location).resolve()
        return file.read_bytes(), file.as_uri()
    data, url = fetch(location)
    if data.decode('utf-8-sig', 'replace').lstrip().startswith('<'):
        page = Links()
        page.feed(data.decode('utf-8', 'replace'))
        if not page.links:
            raise ValueError('No direct CSV link found. Supply a downloaded CSV path.')
        return fetch(urljoin(url, page.links[0]))
    return data, url


def parse(data):
    text = data.decode('utf-8-sig')
    if text.lstrip().startswith('{'):
        result = {}
        for category, options in json.loads(text).items():
            if category.startswith('_'):
                continue
            for item in options:
                filename = item['file']
                if any(Path(x).name != x or x in ('', '..') for x in (category,filename)):
                    raise ValueError('Invalid path component')
                result[category,item['label']] = category+'/'+filename
        if not result:
            raise ValueError('Empty catalog')
        return result
    if text.lstrip().startswith(('<','[')):
        raise ValueError('Expected CSV, received HTML or JSON')
    rows = csv.DictReader(io.StringIO(text), delimiter=max(',;\t',key=text.splitlines()[0].count))
    headers = {re.sub('[^a-z0-9]', '', h.lower()):h for h in rows.fieldnames}
    def column(*aliases):
        return next((headers[a] for a in aliases if a in headers), None)
    category = column('traittype','category','layer','type','traitcategory','group')
    value = column('value','traitvalue','traitname','name','trait','option')
    image = column('file','filename','image','imageurl','url','path','png','src','asseturl','imagepath')
    if not category or not value or not image:
        raise ValueError('Need category, value and PNG location columns. Found '+str(rows.fieldnames))
    result = {}
    for row in rows:
        key = (row[category].strip(),row[value].strip())
        path = row[image].strip()
        if not all(key) or (key in result and result[key] != path):
            raise ValueError(f'Invalid or conflicting choice {key}')
        result[key] = path
    if not result or not any(result.values()):
        raise ValueError('No layer images listed')
    return result


def install(data, url, base):
    raw = base/'moe-source.csv'
    with raw.open('xb') as stream:
        stream.write(data)
    choices = parse(data)
    if data.decode('utf-8-sig').lstrip().startswith('{'):
        with (base/'traits.csv').open('x',encoding='utf-8',newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['trait_type','value','file'])
            for (category,value),path in choices.items():
                writer.writerow([category,value,'layers/'+path])
        print(f'Indexed {len(choices)} choices. Place PNG files in layers/<category>/')
        return
    folder = base/('layers-'+uuid.uuid4().hex[:8])
    folder.mkdir()
    try:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(['trait_type','value','file'])
        for i, ((category,value),path) in enumerate(choices.items()):
            filename = ''
            if path:
                if url.startswith('file:') and not urlsplit(path).scheme:
                    from urllib.request import url2pathname
                    parent = Path(url2pathname(urlsplit(url).path)).parent
                    local = (parent/path).resolve()
                    local.relative_to(parent)
                    png = local.read_bytes()
                else:
                    png,_ = fetch(urljoin(url,path),16000000)
                if not png.startswith(b'\x89PNG\r\n\x1a\n'):
                    raise ValueError(f'Expected PNG for {category} / {value}')
                filename = f'{folder.name}/{i}.png'
                (base/filename).write_bytes(png)
            writer.writerow([category,value,filename])
        with (base/'traits.csv').open('x',encoding='utf-8',newline='') as stream:
            stream.write(out.getvalue())
    except Exception:
        shutil.rmtree(folder)
        raise
    print(f'Installed {len(choices)} choices in {folder.name}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('location',nargs='?',default=ROOT)
    args = parser.parse_args()
    try:
        if (BASE/'traits.csv').exists() or (BASE/'moe-source.csv').exists():
            raise ValueError('Use a fresh extracted folder to preserve existing files.')
        install(*source(args.location), BASE)
    except (ValueError,OSError,IndexError,AttributeError,csv.Error) as error:
        raise SystemExit(f'Import stopped: {error}')
