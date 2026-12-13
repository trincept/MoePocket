"""Build GitHub Pages and the portable desktop edition from the installed artist catalog."""
import base64
import json
from urllib.parse import quote
from pathlib import Path

import moe

ROOT = Path(__file__).resolve().parent


def data(out, key, png):
    out.write(f'<script type="application/octet-stream" id="{key}">'.encode())
    out.write(base64.b64encode(png))
    out.write(b'</script>\n')


def build():
    template = (ROOT/'desktop.template.html').read_text(encoding='utf-8')
    catalog = []
    files = []
    for key,options in moe.TRAITS.items():
        item = dict(key=key,options=options,images=[])
        for option in options:
            path = moe.layers[key,option]
            if path:
                if moe.png_dimensions(path,path.stat().st_mtime_ns)!=(1000,1100):
                    raise ValueError(f'Unexpected dimensions for {path}')
                item['images'].append(len(files))
                files.append(path)
            else:
                item['images'].append(None)
        index = len(catalog)
        item['panels'] = []
        choices = list(range(len(options)))
        if key in moe.HAIR:
            choices.append(None)
        for choice in choices:
            values = moe.initial_values()
            values[index] = choice
            frame = moe.screen(values,index,desktop_panel=True)
            item['panels'].append(frame[len(moe.FINISHES):])
        catalog.append(item)
    payload = dict(defs=moe.FINISHES,categories=catalog,optional=sorted(moe.OPTIONAL),hair=moe.HAIR)
    template = template.replace('/*CATALOG*/',json.dumps(payload).replace('<',r'\u003c'))
    template = template.replace('<!--LICENSE-->',(ROOT/'LICENSE').read_text())
    # The hosted edition uses paths relative to the repository's Pages URL.
    urls = [quote(path.relative_to(ROOT).as_posix()) for path in files]
    hosted = template.replace('<!--ASSETS-->','').replace('img-src data:',"img-src 'self' data:")
    hosted = hosted.replace('/*URLS*/null',json.dumps(urls))
    site = ROOT/'index.html'
    site.write_text(hosted,encoding='utf-8')
    print(f'{site.name}: {len(files)} external PNGs, {site.stat().st_size:,} bytes')
    head,tail = template.split('<!--ASSETS-->')
    output = ROOT/'MoePocket.html'
    tmp = output.with_suffix('.html.tmp')
    with tmp.open('wb') as out:
        out.write(head.encode())
        # Update the popup as the HTML parser passes each batch of artwork.
        # Reserve the final few percent for the catalog and first canvas draw.
        total = sum(path.stat().st_size for path in files)
        consumed = previous = 0
        for i,path in enumerate(files):
            png = path.read_bytes()
            data(out,'asset'+str(i),png)
            consumed += len(png)
            percent = 95*consumed//total
            if percent > previous:
                out.write(f'<script>progress({percent})</script>\n'.encode())
                previous = percent
        out.write(tail.encode())
    tmp.replace(output)
    print(f'{output.name}: {len(files)} PNGs, {output.stat().st_size:,} bytes')


if __name__=='__main__':
    build()
