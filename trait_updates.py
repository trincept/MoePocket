"""Additive catalog updates for the bundled Moe Pocket collection."""
import csv
import json
from pathlib import Path
import tempfile

from download_layers import entries

SOURCE = 'https://moe-traits.bluudamage.workers.dev/'


def clean(value):
    if not isinstance(value,str) or not value.strip() or not value.isprintable():
        raise ValueError('Invalid catalog text')
    return value.strip()


def stage(manifest,data):
    remote = json.loads(data.decode('utf-8-sig'))
    if not isinstance(remote,dict):
        raise ValueError('Expected a catalog')
    groups = {}
    installed = {path for _,path in entries(manifest)}
    files = installed.copy()
    with manifest.open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            groups.setdefault(row['trait_type'],{})[row['value']] = row['file']
    order = []
    additions = 0
    for category,items in remote.items():
        if category.startswith('_') or not items:
            continue
        if clean(category) != category or not isinstance(items,list):
            raise ValueError('Invalid category')
        order.append(category)
        choices = groups.setdefault(category,{})
        for item in items:
            filename = clean(item['file'])
            label = clean(item['label'])
            if any(x in ('.','..') or '/' in x or '\\' in x for x in (category,filename)):
                raise ValueError('Unsafe catalog path')
            if not filename.endswith('.png'):
                raise ValueError('Expected a PNG')
            relative = Path('layers')/category/filename
            path = manifest.parent/relative
            if path in files:
                continue
            if label in choices:
                raise ValueError('Conflicting trait label')
            choices[label] = relative.as_posix()
            files.add(path)
            additions += 1
    if not order:
        raise ValueError('Empty catalog')
    if not additions:
        return None,[]
    # Insert new categories in source order without removing locally retained ones.
    order.extend(k for k in groups if k not in order)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='',
                dir=manifest.parent,prefix='.moe-',suffix='.csv',delete=False) as stream:
            pending = Path(stream.name)
            writer = csv.writer(stream)
            writer.writerow(['trait_type','value','file'])
            for category in order:
                for label,path in groups[category].items():
                    writer.writerow([category,label,path])
        return pending,[(url,path) for url,path in entries(pending) if path not in installed]
    except Exception:
        if pending:
            pending.unlink(missing_ok=True)
        raise
