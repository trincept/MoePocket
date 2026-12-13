#!/usr/bin/env python3
from functools import lru_cache
import base64
import csv
from html import escape
import ctypes as c
import datetime
import json
import os
from pathlib import Path
import random
import re
import struct
import sys
import textwrap

TRAITS = {
    'Headwear': ['Ribbon','Kitty','Halo','Bare'],
    'Haircut': ['Twin buns','Bob','Long','Pigtails'],
    'Hair dye': ['Blueberry','Rose','Ink','Honey','Mint','Lilac'],
    'Eyes': ['Ocean','Candy','Moss','Amber','Sleepy'],
    'Mouth': ['Cat','Smile','Pout','Surprise'],
    'Face': ['Hearts','Specs','Freckles','Plain'],
    'Skin': ['Peach','Caramel','Cocoa','Porcelain','Alien'],
    'Outfit': ['Sailor','Goth','Rave','Blush'],
    'Backdrop': ['Bubblegum','Pool','Night','Lemon','Lilac'],
}
def catalog(file):
    traits, layers = {}, {}
    with file.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            key, value, path = (row[k].strip() for k in ('trait_type','value','file'))
            if not key or not value or (key,value) in layers:
                raise ValueError(f'Invalid or duplicate trait: {row}')
            traits.setdefault(key,[]).append(value)
            layers[key,value] = file.parent/path if path else None
    if not traits:
        raise ValueError('Empty catalog')
    return traits,layers

OPTIONAL = {'overlay','gear','headwear','earrings','decorations'}


def maker_catalog(file):
    traits,paths = catalog(file)
    for key in OPTIONAL.intersection(traits):
        if (key,'Off') not in paths:
            traits[key].insert(0,'Off')
            paths[key,'Off'] = None
    return traits,paths


manifest = Path(__file__).with_name('traits.csv')
layers = {}
if not manifest.exists():
    manifest = manifest.with_name('moe-live.csv')
if not manifest.exists():
    manifest = manifest.with_name('moe.csv')
if manifest.exists() and '--demo' not in sys.argv:
    TRAITS,layers = maker_catalog(manifest)
names = list(TRAITS)
counts = [len(v) for v in TRAITS.values()]
ink = '#271938'
pink = '#ff518b'

HAIR = ('hair_back','hair_front')


def selected_items(values):
    return ((key,i) for key,i in zip(names,values) if i is not None)


def choose(values,index,delta):
    current = values[index]
    if current is None:
        current = -1 if delta > 0 else 0
    values[index] = (current+delta)%counts[index]
    if names[index] in HAIR:
        for other in HAIR:
            if other != names[index] and other in names:
                values[names.index(other)] = None


def initial_values():
    values = [0]*len(names)
    if all(k in names for k in HAIR):
        values[names.index('hair_front')] = None
    return values


@lru_cache(maxsize=128)
def png_dimensions(path,mtime):
    with path.open('rb') as stream:
        header = stream.read(24)
    return struct.unpack('>II',header[16:24]) if len(header)==24 else (0,0)


def portrait_width(values):
    # Original Moe layers are 10:11. Keep the demo and square custom packs square.
    if not layers:
        return 170
    for key,i in selected_items(values):
        path = layers[key,TRAITS[key][i]]
        if path:
            try:
                w,h = png_dimensions(path,path.stat().st_mtime_ns)
                return 155 if w and w*11 == h*10 else 170
            except OSError:
                break
    return 155


def portrait(values):
    if layers:
        images = []
        w,h = (1000,1100) if portrait_width(values)==155 else (170,170)
        for key, i in selected_items(values):
            file = layers[key,TRAITS[key][i]]
            if file:
                data = base64.b64encode(file.read_bytes()).decode()
                images.append(f'<image xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" xlink:href="data:image/png;base64,{data}"/>')
        return ''.join(images)
    hat, cut, dye, eyes, mouth, face, tone, shirt, bg = values
    hair = ['#7865dc','#ff88a7','#413b59','#ffc657','#64d8bb','#c491fc'][dye]
    skin = ['#ffdcc5','#df9873','#a8614c','#fff0e6','#baf7dd'][tone]
    cloth = ['#4865c7','#342942','#97ee41','#fb689e'][shirt]
    backdrop = ['#ffa6cd','#61ddf1','#453875','#ffdc62','#c0aaff'][bg]
    parts = [f'<rect width="170" height="170" fill="{backdrop}"/>',
             f'<g stroke="{ink}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round">']
    add = parts.append
    def path(d, color='none', extra=''):
        add(f'<path d="{d}" fill="{color}" {extra}/>')
    def oval(x,y,w,h,color,stroke=ink):
        add(f'<ellipse cx="{x}" cy="{y}" rx="{w}" ry="{h}" fill="{color}" stroke="{stroke}"/>')
    for x in range(0,170,20):
        for y in range(0,170,20):
            path(f'M{x} {y}h10v10h-10z m10 10h10v10h-10z','white','opacity=".16" stroke="none"')
    for x,y in [(15,88),(148,15),(27,139),(158,115),(45,16)]:
        path(f'M{x} {y-9}l2 7 6 2-6 2-2 7-2-7-6-2 6-2z','white','stroke="none"')
    for x in [32,138]:
        if cut == 0:
            oval(x,48,26,25,hair)
            oval(x-7,37,8,4,'#ffffff','none')
        if cut == 3:
            oval(x,110,24,56,hair)
            oval(x,63,13,9,pink)
    bottom = [126,139,178,122][cut]
    path(f'M29 85 Q24 26 85 26 Q146 26 141 85 L147 {bottom} Q85 {bottom+14} 23 {bottom}Z',hair)
    path('M34 174Q39 143 76 140H94Q131 143 136 174',cloth)
    path('M74 128V145L85 157 96 145V128',skin)
    path('M74 140L85 157 96 140 114 143 97 164 85 158 73 164 56 143Z','white')
    oval(85,161,6,6,pink)
    for x in [34,136]:
        oval(x,104,10,12,skin)
        oval(x,117,4,5,'#ffdc62')
    path('M33 87Q34 39 85 40Q136 39 137 87V104Q137 131 85 142Q33 131 33 104Z',skin)
    for x in [59,111]:
        oval(x,115,12,5,'#ff918d','none')
        path(f'M{x-11} 81q9-5 19-1')
        if eyes == 4:
            path(f'M{x-12} 103q12-12 24 0','none','stroke-width="4"')
        else:
            oval(x,99,14,13,'white')
            oval(x,99,10,13,['#54b7ff',pink,'#79ce83','#ffb845'][eyes])
            oval(x,96,7,10,ink,'none')
            oval(x-4,92,4,4,'white','none')
            oval(x+4,104,2,2,'white','none')
            path(f'M{x-16} 87l5 4q11-10 23 0','none','stroke-width="4"')
        if face == 0:
            path(f'M{x} 122l-5-5q-1-5 5-2q6-3 5 2z','#ed356d','stroke="none"')
        elif face == 1:
            oval(x,100,20,17,'none')
        elif face == 2:
            for dx in [-6,0,6]:
                oval(x+dx,117 if dx else 114,1.4,1.4,'#954741','none')
    if face == 1:
        path('M79 99Q85 95 91 99')
    path(['M78 124q4 5 7 0q3 5 7 0','M78 123q7 9 14 0','M80 127q5-5 10 0','M81 126a4 5 0 1 0 8 0a4 5 0 1 0-8 0'][mouth],ink if mouth==3 else 'none')
    path('M32 110Q15 26 85 25Q153 25 138 112L126 73L119 78L101 59L107 77Q80 75 70 58L73 76L55 74L56 65L43 81Z',hair)
    path('M46 57Q53 43 70 41M80 40L85 40','none','stroke="white" stroke-width="5" opacity=".65"')
    if hat == 0:
        path('M86 28Q40 -12 53 41Q58 50 85 35Q116 51 118 40Q130 -11 86 28Z',pink)
        path('M67 26L85 32 103 26')
        oval(85,31,9,9,'#ffb9cb')
    elif hat == 1:
        path('M35 54L36 7 73 28M97 28L134 7 135 54',hair)
        path('M43 41L43 20 59 30M111 30L127 20 127 41',pink,'stroke="none"')
    elif hat == 2:
        oval(85,14,36,8,'none','#fff694')
    return ''.join(parts)+'</g>'

def ready(values):
    return not layers or all(not path or path.is_file() for path in
        (layers[k,TRAITS[k][v]] for k,v in selected_items(values)))

def trait_page(options,choice):
    first = choice - choice % 3
    return enumerate(options[first:first+3],first)


def read_battery(root=Path('/sys/class/power_supply')):
    for path in root.glob('bq27220*/capacity'):
        try:
            value = int(path.read_text().strip())
            if 0 <= value <= 100:
                return value
        except (OSError,ValueError):
            continue
    return None


def battery_icon(level):
    if level is None:
        color,number = '#a99ab9','--'
    else:
        color = '#54e794' if level >= 60 else '#ffdb54' if level >= 30 else '#ff515e'
        number = str(level)
    return (f'<rect x="290" y="3" width="27" height="13" rx="2" fill="none" stroke="{color}" stroke-width="2"/>'
            f'<text x="303.5" y="13" text-anchor="middle" font-family="DejaVu Sans" font-weight="bold" font-size="10" fill="white">{number}</text>')


# Interface colors are separate from the portrait and battery gauge.
GOLD = '#f3cf76'
CREAM = '#fff2da'


def gradient(name,*colors):
    stops = ''.join(f'<stop offset="{i/(len(colors)-1)}" stop-color="{color}"/>'
                    for i,color in enumerate(colors))
    return f'<linearGradient id="{name}" x2="0" y2="1">{stops}</linearGradient>'


FINISHES = ('<defs>'
            +gradient('lacquer','#a34b40','#812f2b','#702520')
            +gradient('well','#451718','#652322','#511a1b')
            +gradient('gold','#ffe6a5','#f5ce77','#eab55d')
            +gradient('base','#963f34','#762921')
            +gradient('cap','#bc6051','#923c33')+'</defs>')


def box(x,y,w,h,color,r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" rx="{r}"/>'


def label(x,y,value,size=11,color='#fff1d7',anchor='start',shadow='#3e1413'):
    return ''.join(f'<text x="{x}" y="{y+offset}" font-family="DejaVu Sans" font-weight="bold" font-size="{size}" text-anchor="{anchor}" fill="{fill}">{escape(value)}</text>'
                   for offset,fill in [(1,shadow),(0,color)])


def keycap(x,y,w,letters,action):
    return (box(x,y+1,w,13,'#431710',3)+box(x,y,w,12,'url(#cap)',2)
            +box(x+2,y,w-4,1,'#e08c6d')
            +label(x+w/2,y+10,letters,10,'#fff1d2','middle')
            +label(x+w+3,y+10,action,10,'#ffe19a'))


def direction_keys(x,y,action,vertical=False):
    # Vector triangles avoid missing glyphs in device and browser fonts.
    pair = ('M2 9L6 3L10 9Z','M2 3L6 9L10 3Z') if vertical else (
        'M9 2L3 6L9 10Z','M3 2L9 6L3 10Z')
    svg = ''
    for i,path in enumerate(pair):
        pos = x+i*14
        svg += box(pos,y+1,12,13,'#431710',3)+box(pos,y,12,12,'url(#cap)',2)
        svg += box(pos+2,y,8,1,'#e08c6d')
        svg += f'<path transform="translate({pos} {y+1})" d="{path}" fill="#521912"/>'
        svg += f'<path transform="translate({pos} {y})" d="{path}" fill="#fff1d2"/>'
    return svg+label(x+29,y+10,action,10,'#ffe19a')


def screen(values, index, notice='', battery=None, *, desktop_panel=False):
    name = names[index]
    choice = values[index]
    left = portrait_width(values)
    span = 314-left
    svg = FINISHES+box(0,0,320,170,'#692523')
    if not layers:
        svg += '<svg width="170" height="170" overflow="hidden">'+portrait(values)+'</svg>'
    svg += box(left,0,320-left,170,'url(#lacquer)')+box(left,0,320-left,1,'#cd7960')
    svg += box(left,1,1,169,'#491b17')+box(left+1,1,1,169,'#b85b47')
    svg += label(left+6,14,'MOE / POCKET',11 if left==155 else 10,'#ffda81')
    svg += label(283,14,f'{index+1}/{len(names)}',10,'#ffdfbf','end')
    if desktop_panel:
        svg += keycap(289,2,13,'−','')+keycap(304,2,13,'+','')
    else:
        svg += box(290,3,27,13,'#281917',2)+battery_icon(battery)
    step = (span-3)/len(names)
    for i in range(len(names)):
        x = left+6+round(step*i)
        width = max(3,round(step*(i+1))-round(step*i)-2)
        svg += box(x,19,width,5,'#be6750',1)+box(x,18,width,5,'#531d18',1)
        svg += box(x+1,19,width-2,3,'url(#gold)' if i==index else '#76322b',1)
    svg += label(left+6,37,name.replace('_',' ').title()[:14],12)
    position = 'Off' if choice is None else f'{choice+1}/{counts[index]}'
    svg += label(315,37,position,11,'#ffdfbf','end')
    svg += box(left+3,41,span,95,'#b95d47',5)+box(left+3,40,span,95,'#361213',5)
    svg += box(left+4,42,span-2,92,'url(#well)',4)
    for n,value in trait_page(TRAITS[name],choice or 0):
        y = 41+(n%3)*31
        selected = n == choice
        if selected:
            svg += box(left+5,y+1,span-4,31,'#341311',5)
            svg += box(left+5,y,span-4,30,'#ad682f',4)
            svg += box(left+5,y,span-4,28,'url(#gold)',4)
            svg += box(left+8,y+1,span-10,1,'#fff3c1')
            if len(value)<=15:
                for x in (300,304,308):
                    svg += box(x+1,y+10,1,9,'#ffdf91')+box(x,y+9,1,9,'#bc833f')
        lines = textwrap.wrap(value,19 if left==155 else 17)
        if len(lines)>2:
            lines = textwrap.wrap(value,24,max_lines=2,placeholder='…')
        size = 12 if len(value)<=(16 if left==155 else 14) else 10 if max(map(len,lines))<=19 else 9
        for j,line in enumerate(lines):
            baseline = (18 if selected else 19+int(n%3==2)) if len(lines)==1 else 12+12*j
            if selected:
                svg += label(left+10,y+baseline,line,size,'#54200f','start','#ffe4a0')
            else:
                svg += label(left+10,y+baseline,line,size)
    svg += box(left+1,138,319-left,32,'url(#base)')+box(left+1,138,319-left,1,'#bb614c')
    if isinstance(notice,Path):
        title = 'Saved image + traits' if notice.suffix == '.png' else 'Saved traits only'
        location = '~/' + notice.relative_to(Path.home()).as_posix()
        size = 10 if len(location)<=24 and left==155 else 9
        svg += label(left+4,150,title,10)
        svg += label(left+4,165,location,size,GOLD)
    else:
        svg += direction_keys(left+4,140,'Category')+direction_keys(254,140,'Trait',True)
        if notice:
            svg += label(left+4,165,notice,10,GOLD)
        else:
            svg += keycap(left+4,155,13,'R','Mix')+keycap(left+46,155,13,'E','Save')
            svg += keycap(269,155,15,'H','Help')
    if desktop_panel:
        return svg
    if layers:
        if not ready(values):
            svg += label(left//2,71,'Catalog only',15,GOLD,'middle')
            svg += label(left//2,94,'V  Download layers',12,'white','middle')
            return svg
        try:
            return svg,preview(values)
        except (OSError,ValueError):
            return svg+label(10,85,'V  Repair layers',14)
    return svg

# Render SVG into Cairo's native ARGB buffer, shared by PNG and LCD output.
rs = c.CDLL('librsvg-2.so.2')
ca = c.CDLL('libcairo.so.2')
go = c.CDLL('libgobject-2.0.so.0')
P, I = c.c_void_p, c.c_int
def bind(lib, name, result, *args):
    fn = getattr(lib,name)
    fn.restype, fn.argtypes = result, args
    return fn

load = bind(rs,'rsvg_handle_new_from_data',P,c.c_char_p,c.c_size_t,P)
draw = bind(rs,'rsvg_handle_render_cairo',I,P,P)
surface = bind(ca,'cairo_image_surface_create_for_data',P,P,I,I,I,I)
context = bind(ca,'cairo_create',P,P)
png = bind(ca,'cairo_surface_write_to_png',I,P,c.c_char_p)
# Keep only display-sized, premultiplied pixels in memory, never full-size layers.
D = c.c_double
read_png = bind(ca,'cairo_image_surface_create_from_png',P,c.c_char_p)
image_width = bind(ca,'cairo_image_surface_get_width',I,P)
image_height = bind(ca,'cairo_image_surface_get_height',I,P)
scale = bind(ca,'cairo_scale',None,P,D,D)
translate = bind(ca,'cairo_translate',None,P,D,D)
source_image = bind(ca,'cairo_set_source_surface',None,P,P,D,D)
paint = bind(ca,'cairo_paint',None,P)
destroy_image = bind(ca,'cairo_surface_destroy',None,P)
destroy_context = bind(ca,'cairo_destroy',None,P)


@lru_cache(maxsize=64)
def thumbnail(path,mtime,size,width):
    original = read_png(os.fsencode(path))
    try:
        w,h = image_width(original),image_height(original)
        if not w or not h:
            raise ValueError('Unreadable PNG')
        pixels = c.create_string_buffer(width*170*4)
        target = surface(pixels,0,width,170,width*4)
        ctx = context(target)
        try:
            if w*11 == h*10 and width==155:
                # Round 154.545 display pixels to the nearest physical pixel.
                scale(ctx,width/w,170/h)
                source_image(ctx,original,0,0)
            else:
                ratio = min(width/w,170/h)
                scale(ctx,ratio,ratio)
                source_image(ctx,original,(width/ratio-w)/2,(170/ratio-h)/2)
            paint(ctx)
            return pixels
        finally:
            destroy_context(ctx)
            destroy_image(target)
    finally:
        destroy_image(original)


def overlay(ctx,pixels):
    width = len(pixels)//(170*4)
    image = surface(pixels,0,width,170,width*4)
    try:
        source_image(ctx,image,0,0)
        paint(ctx)
    finally:
        destroy_image(image)


@lru_cache(maxsize=1)
def composite(files,width):
    pixels = c.create_string_buffer(width*170*4)
    target = surface(pixels,0,width,170,width*4)
    ctx = context(target)
    try:
        for file in files:
            overlay(ctx,thumbnail(*file,width))
        return pixels
    finally:
        destroy_context(ctx)
        destroy_image(target)


def preview(values):
    files = []
    for key,i in selected_items(values):
        path = layers[key,TRAITS[key][i]]
        if path:
            stat = path.stat()
            files.append((path,stat.st_mtime_ns,stat.st_size))
    return composite(tuple(files),portrait_width(values))


def render(body, file=None, art=False, *, icon_view=None):
    portrait_pixels = None
    if isinstance(body,tuple):
        body,portrait_pixels = body
    width,height = (1024,1024) if art else (320,170)
    view = '170 170' if art else '320 170'
    if art == 'native':
        width,height = 1000,1100
        view = '1000 1100'
    viewport = '0 0 '+view
    if icon_view is not None:
        width = height = 256
        viewport = icon_view
    source = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="{viewport}">{body}</svg>'.encode()
    handle = load(source,len(source),None)
    if not handle:
        raise ValueError('Invalid SVG')
    pixels = c.create_string_buffer(width*height*4)
    img = surface(pixels,0,width,height,width*4)
    ctx = context(img)
    try:
        if not draw(handle,ctx):
            raise ValueError('Render failed')
        if portrait_pixels is not None:
            overlay(ctx,portrait_pixels)
        if file and png(img,os.fsencode(file)):
            raise OSError('PNG write failed')
        return pixels.raw
    finally:
        ca.cairo_destroy(P(ctx))
        ca.cairo_surface_destroy(P(img))
        go.g_object_unref(P(handle))

def save(values, folder):
    folder.mkdir(parents=True,exist_ok=True)
    highest = 0
    for file in folder.iterdir():
        match = re.fullmatch(r'moe([0-9]+)\.(?:png|json)',file.name,re.I)
        if match:
            highest = max(highest,int(match[1]))
    number = highest+1
    while True:
        stem = f'moe{number}'
        metadata = folder/(stem+'.json')
        image = folder/(stem+'.png')
        try:
            stream = metadata.open('x',encoding='utf-8')
        except FileExistsError:
            number += 1
            continue
        if image.exists():
            stream.close()
            metadata.unlink()
            number += 1
            continue
        break
    try:
        with stream:
            attrs = [dict(trait_type=k,value=TRAITS[k][v]) for k,v in selected_items(values)]
            meta = dict(name=stem,attributes=attrs)
            if ready(values):
                render(portrait(values),image,'native' if portrait_width(values)==155 else True)
                meta['image'] = image.name
            json.dump(meta,stream,indent=2)
    except (OSError,ValueError):
        metadata.unlink(missing_ok=True)
        image.unlink(missing_ok=True)
        raise
    return image if 'image' in meta else metadata


# Fixed 4x4 ordered dithering. Change only the LCD copy, never the artwork
# or the PNGs. Phase-shift green against red and blue to limit visible grain.
_BAYER = ((0,8,2,10),(12,4,14,6),(3,11,1,9),(15,7,13,5))


@lru_cache(maxsize=2)
def _lcd_tables(bits):
    def table(rank,levels):
        def channel(value):
            if bits == 16:
                # Round to adjacent RGB565 levels in proportion to the
                # fractional part, then encode for Cairo's bit truncation.
                q = (value*levels*32 + (rank*2+1)*255)//(255*32)
                return round(q*255/levels)
            # Some 32-bit framebuffer drivers quantize later, on LCD transfer.
            # Add at most half a step without reducing framebuffer precision.
            return min(255,max(0,value+round((rank-7.5)*255/(16*levels))))
        return bytes(channel(v) for v in range(256))
    return tuple(tuple((4*x+ch,table(row[x] ^ (8 if ch==1 else 0),
                                     63 if ch==1 else 31))
                       for x in range(4) for ch in range(3)) for row in _BAYER)


def dither_panel(data,left,bits):
    tables = _lcd_tables(bits)
    result = bytearray(data)
    for y in range(170):
        start = 4*(y*320+left)
        end = 4*(y+1)*320
        for offset,table in tables[y%4]:
            pos = start+offset
            result[pos:end:16] = data[pos:end:16].translate(table)
    return bytes(result)


def rgb565(data):
    # Cairo converts the opaque framebuffer in native code (format 4 = RGB16_565).
    source = surface(c.c_char_p(data),0,320,170,1280)
    pixels = c.create_string_buffer(320*170*2)
    target = surface(pixels,4,320,170,640)
    ctx = context(target)
    try:
        source_image(ctx,source,0,0)
        paint(ctx)
        return pixels.raw
    finally:
        destroy_context(ctx)
        destroy_image(target)
        destroy_image(source)


def download_screen(done,total,status,active=False,current="",preview=None,checking=False,complete=False):
    def line(y,text,size,color=CREAM):
        return f'<text x="16" y="{y}" font-family="DejaVu Sans" font-weight="bold" font-size="{size}" fill="{color}">{escape(text)}</text>'
    svg = FINISHES+box(0,0,320,170,'url(#lacquer)')+box(0,137,320,33,'url(#base)')+box(0,137,320,1,'#bb614c')
    svg += line(23,'MOE / POCKET',13,GOLD)
    if current:
        for i,part in enumerate(textwrap.wrap(current,32,break_on_hyphens=False)[:2]):
            svg += line(40+i*14,part,11)
    else:
        svg += line(51,'Local artwork' if complete else 'Download artwork',20)
    if preview:
        svg += '<rect x="248" y="10" width="60" height="66" fill="#f3dfba"/>'
        svg += f'<image xmlns:xlink="http://www.w3.org/1999/xlink" x="248" y="10" width="60" height="66" xlink:href="data:image/png;base64,{preview}"/>'
        svg += line(76,f'{done}/{total} layers     Last saved →',12)
    else:
        svg += line(76,f'{done} / {total} layers',14)
    for width,color in [(288,'url(#well)'),(288*done/total,'url(#gold)')]:
        svg += f'<rect x="16" y="87" width="{width}" height="8" rx="4" fill="{color}"/>'
    svg += line(119,status,13)
    if checking:
        return svg+line(150,'Offline verification',13,GOLD)
    if complete:
        return svg+line(150,'Enter / B  Back',13,GOLD)
    return svg+line(150,'Q  Quit and keep progress' if active else 'Enter  Download    B  Browse offline',13,GOLD)


def download_worker(jobs,updates):
    from download_layers import cache,describe
    done = consecutive = 0
    status = 'Complete'
    failed = ""
    preview = None
    for url,path in jobs:
        current = path.parent.name+'/'+path.name
        updates.put((done,None,current,preview))
        try:
            downloaded = cache(url,path)
        except Exception as error:
            failed = current
            status = describe(error) + ' · Retry'
            try:
                with (Path.home()/'moe-download.log').open('a',encoding='utf-8') as log:
                    print(datetime.datetime.now().isoformat(),url,repr(error),file=log)
            except OSError:
                pass
            consecutive += 1
            if (consecutive >= 3 or getattr(error,'code',None) == 429
                    or getattr(error,'errno',None) in (13,28,30)
                    or status.startswith(('DNS','TLS'))):
                break
        else:
            done += 1
            consecutive = 0
            if downloaded:
                preview = downloaded
    updates.put((done,status,failed,preview))


def missing_jobs(jobs):
    return [(url,path) for url,path in jobs if not path.is_file()]


def verify_jobs(jobs,display):
    """Read only local files. Never initiate a transfer during verification."""
    from download_layers import valid
    repairs = []
    for i,(url,path) in enumerate(jobs):
        if i % 20 == 0:
            display(download_screen(i,len(jobs),'Checking local PNGs...',True,
                                    'Verify artwork',checking=True))
        if not path.is_file() or not valid(path.read_bytes()):
            repairs.append((url,path))
    return repairs


def setup(jobs,display,keys,event,install=False,verify=False):
    import queue
    import select
    import threading
    total = len(jobs)
    try:
        pending = verify_jobs(jobs,display) if verify or install else missing_jobs(jobs)
    except OSError:
        pending = None
    if install and pending == []:
        return True
    done = total - len(pending) if pending is not None else 0
    updates = queue.Queue()
    active = False
    current = ""
    preview = last = None
    if pending is None:
        status = 'Cannot read local artwork'
    elif pending:
        status = f'{done} local · {len(pending)} to download'
    else:
        status = 'All artwork verified locally'
    if install and pending:
        active = True
        status = 'Installing new traits...'
        threading.Thread(target=download_worker,args=(pending,updates),daemon=True).start()
    while True:
        display(download_screen(done,total,status,active,current,preview,complete=not pending))
        while True:
            if active and not updates.empty():
                while not updates.empty():
                    count,result,current,path = updates.get_nowait()
                    done = total-len(pending)+count
                    if result == 'Complete':
                        return True
                    if result:
                        active = False
                        status = result
                if path and path != last:
                    last = path
                    try:
                        preview = base64.b64encode(path.read_bytes()).decode()
                    except OSError:
                        preview = None
                break
            if not select.select([keys],[],[],0.15 if active else None)[0]:
                continue
            _,_,kind,key,state = event.unpack(keys.read(event.size))
            if kind != 1 or state != 1:
                continue
            if key in (1,16):
                return False
            if not active and (key == 48 or (key == 28 and not pending)):
                return 'skip' if install else True
            if not active and key == 28:
                active = True
                status = 'Downloading needed layers'
                threading.Thread(target=download_worker,args=(pending,updates),daemon=True).start()
                break


def update_screen(installed,added,status,options):
    def line(y,text,size,color=CREAM):
        return f'<text x="14" y="{y}" font-family="DejaVu Sans" font-weight="bold" font-size="{size}" fill="{color}">{escape(text)}</text>'
    return (FINISHES+box(0,0,320,170,'url(#lacquer)')+box(0,137,320,33,'url(#base)')+box(0,137,320,1,'#bb614c')
            +line(24,'MOE / TRAIT UPDATES',15,GOLD)
            +line(54,f'Installed   {installed}      New   {added}',15)
            +line(86,status,14)
            +line(123,options,13,GOLD)
            +line(150,'V  Verify artwork       B  Back',13))


def update_menu(display,keys,event):
    import queue
    import select
    import threading
    from download_layers import describe,request_image
    from trait_updates import SOURCE,stage

    def check(results):
        try:
            results.put(request_image(SOURCE))
        except Exception as error:
            results.put(describe(error))

    while True:
        results = queue.Queue()
        display(update_screen(sum(map(bool,layers.values())),'...', 'Checking for new traits...', ''))
        threading.Thread(target=check,args=(results,),daemon=True).start()
        while results.empty():
            if select.select([keys],[],[],0.1)[0]:
                _,_,kind,key,state = event.unpack(keys.read(event.size))
                if kind == 1 and state == 1 and key in (1,16,47,48):
                    return {16:'quit',47:'verify'}.get(key,'back')
        result = results.get()
        if isinstance(result,bytes):
            try:
                result = stage(manifest,result)
            except (ValueError,TypeError,KeyError,AttributeError):
                result = 'Invalid catalog'
        error = isinstance(result,str)
        pending,jobs = (None,[]) if error else result
        try:
            status = result if error else ('New artwork available' if jobs else 'Catalog up to date')
            options = 'Enter  Retry' if error else ('Enter  Install new traits' if jobs else '')
            display(update_screen(sum(map(bool,layers.values())),'?' if error else len(jobs),status,options))
            while True:
                _,_,kind,key,state = event.unpack(keys.read(event.size))
                if kind != 1 or state != 1:
                    continue
                if key in (1,48):
                    return 'back'
                if key == 16:
                    return 'quit'
                if key == 47:
                    return 'verify'
                if key == 28 and error:
                    break
                if key == 28 and jobs:
                    outcome = setup(jobs,display,keys,event,install=True)
                    if outcome == 'skip':
                        return 'back'
                    if not outcome:
                        return 'quit'
                    catalog(pending)
                    pending.replace(manifest.with_name('moe-live.csv'))
                    return 'updated'
        finally:
            if pending:
                pending.unlink(missing_ok=True)


def reload_catalog(values,index):
    global manifest,TRAITS,layers,names,counts
    current = names[index]
    selected = {key:TRAITS[key][i] for key,i in selected_items(values)}
    manifest = manifest.with_name('moe-live.csv')
    TRAITS,layers = maker_catalog(manifest)
    names = list(TRAITS)
    counts = [len(v) for v in TRAITS.values()]
    restored = initial_values()
    for key,label in selected.items():
        i = names.index(key)
        restored[i] = TRAITS[key].index(label)
        if key in HAIR:
            choose(restored,i,0)
    return restored,names.index(current)


def random_portrait(local=True):
    if local and not layers:
        return None
    values = [None]*len(names)
    hairstyles = []
    for index,(key,options) in enumerate(TRAITS.items()):
        available = [i for i,label in enumerate(options)
                     if not local or not layers[key,label] or layers[key,label].is_file()]
        if key in HAIR:
            hairstyles.extend((index,i) for i in available)
        elif key in OPTIONAL and 'Off' in options and options.index('Off') in available:
            empty = options.index('Off')
            available.remove(empty)
            values[index] = empty if not available or random.random() < 0.5 else random.choice(available)
        elif available:
            values[index] = random.choice(available)
        else:
            return None
    if hairstyles:
        index,i = random.choice(hairstyles)
        values[index] = i
    elif any(k in names for k in HAIR):
        return None
    return values


def launcher_icon(values, path):
    # Frame the face directly from the original PNGs. A solid backing prevents
    # transparent layers from picking up the launcher's black background.
    viewport = '90 80 820 820' if portrait_width(values)==155 else '0 0 170 170'
    body = box(0,0,1000,1100,'#702727') + portrait(values)
    return render(body,path,icon_view=viewport)


def launcher_art(folder):
    """Render the same local portrait at launcher and screen sizes."""
    from tempfile import TemporaryDirectory
    values = random_portrait()
    if values is None:
        return False
    # Leave the face unobstructed at launcher size.
    for key in ('overlay','gear','decorations','headwear'):
        if key in names and 'Off' in TRAITS[key]:
            values[names.index(key)] = TRAITS[key].index('Off')
    index = next((i for i in range(len(names)) if names[i] in HAIR and values[i] is not None),0)
    frame = screen(values,index,battery=read_battery())
    if not isinstance(frame,tuple):
        return False
    with TemporaryDirectory(dir=folder) as tmp:
        icon = Path(tmp)/'moepocket.png'
        screenshot = Path(tmp)/'preview.png'
        render(frame,screenshot)
        launcher_icon(values,icon)
        icon.replace(folder/icon.name)
        screenshot.replace(folder/screenshot.name)
    return True


def capture_frame(body):
    # Only a fully rendered layered portrait may replace the last real preview.
    if isinstance(body,tuple):
        path = manifest.with_name('preview.png')
        temporary = path.with_suffix('.png.part')
        try:
            data = render(body,temporary)
            temporary.replace(path)
            return data
        except OSError as error:
            print(f'Preview unavailable: {error}',file=sys.stderr)
    return render(body)


HELP_KEYS = (138,35)  # KEY_HELP (Fn+H) and plain H
LOAD_KEY = 38  # KEY_L


def popup(frame,left,title,content,footer):
    svg,pixels = frame if isinstance(frame,tuple) else (frame,None)
    x,w = left+5,310-left
    svg += f'<rect x="{left}" width="{320-left}" height="170" fill="#210705" opacity=".55"/>'
    svg += box(x+1,30,w,135,'#310f0c',7)+box(x,26,w,136,'#42150e',7)
    svg += box(x+1,27,w-2,133,'#f1bd6d',6)+box(x+2,28,w-4,131,'url(#lacquer)',5)
    svg += label(x+10,45,title,12,GOLD)
    svg += box(x+6,51,w-12,80,'url(#well)',4)+content
    svg += label(x+w/2,149,footer,10,CREAM,'middle')
    return (svg,pixels) if pixels is not None else svg


def help_frame(values,index,battery,can_update=True):
    left = portrait_width(values)
    rows = [('L','Load portrait')]
    if can_update:
        rows.extend([('U','Trait updates'),('V','Verify artwork')])
    rows.append(('Q','Quit'))
    body = ''.join(keycap(left+18,56+i*18,17,key,action)
                   for i,(key,action) in enumerate(rows))
    return popup(screen(values,index,battery=battery),left,'HELP',body,'H / Esc  Close')


def read_press(keys,event):
    while True:
        _,_,kind,key,state = event.unpack(keys.read(event.size))
        if kind == 1 and state == 1:
            return key


def load_traits(path):
    attributes = json.loads(path.read_text(encoding='utf-8'))['attributes']
    restored = initial_values()
    seen = set()
    for item in attributes:
        key,value = item['trait_type'],item['value']
        if key in seen or key not in TRAITS:
            raise ValueError('Incompatible catalog')
        seen.add(key)
        if key in OPTIONAL and value == 'None':
            value = 'Off'
        i = names.index(key)
        restored[i] = TRAITS[key].index(value)
        if key in HAIR:
            choose(restored,i,0)
    if any(k not in seen for k in names if k not in OPTIONAL and k not in HAIR):
        raise ValueError('Missing trait')
    if any(k in names for k in HAIR) and not seen.intersection(HAIR):
        raise ValueError('Missing hair')
    return restored


def load_menu(values,index,battery,display,keys,event):
    folder = Path.home()/'Pictures'/'Moe'
    try:
        files = sorted(folder.glob('moe*.json'),key=lambda p:p.stat().st_mtime_ns,reverse=True)
    except OSError:
        return values,'Cannot read saves'
    if not files:
        return values,'No saved portraits'
    pos = 0
    while True:
        path = files[pos]
        try:
            candidate = load_traits(path)
        except (OSError,ValueError,KeyError,TypeError):
            candidate = None
        shown = candidate or values
        left = portrait_width(shown)
        frame = screen(shown,index,battery=battery)
        valid = candidate is not None and (not layers or isinstance(frame,tuple))
        center = (left+320)/2
        body = label(center,68,f'{pos+1} / {len(files)}',10,CREAM,'middle')
        for i,line in enumerate(textwrap.wrap(path.stem,18,max_lines=2,placeholder='…')):
            body += label(center,85+13*i,line,11,GOLD,'middle')
        body += direction_keys(center-(35 if valid else 48),109,
                               'Browse' if valid else 'Unavailable',True)
        display(popup(frame,left,'LOAD PORTRAIT',body,'Enter  Load   B  Back' if valid else 'B  Back'))
        key = read_press(keys,event)
        if key in (1,48) or key in HELP_KEYS:
            return values,''
        if key in moves and moves[key][0] == 1:
            pos = (pos+moves[key][1])%len(files)
        elif key == 28 and valid:
            return candidate,'Portrait loaded'


def run():
    import fcntl
    import select
    import time
    fb = Path(os.getenv('MOE_FB','/dev/fb0'))
    key = os.getenv('MOE_KEYS','/dev/input/by-path/platform-3f804000.i2c-event')
    layout = Path('/sys/class/graphics')/fb.name
    stride = int((layout/'stride').read_text())
    bits = int((layout/'bits_per_pixel').read_text())
    if (layout/'virtual_size').read_text().strip() != '320,170' or bits not in (16,32):
        sys.exit('Expected 320x170 RGB565 or XRGB8888')
    event = struct.Struct('@llHHi')
    values = initial_values()
    index = 0
    notice = ''
    with fb.open('r+b',buffering=0) as lcd, open(key,'rb',buffering=0) as keys:
        fcntl.ioctl(keys,0x40044590,1)  # EVIOCGRAB, released on close
        def display(body,capture=False,panel_left=None):
            data = capture_frame(body) if capture else render(body)
            if panel_left is not None:
                data = dither_panel(data,panel_left,bits)
            if bits == 16:
                data = rgb565(data)
            row = 320*bits//8
            lcd.seek(0)
            lcd.write(b''.join(data[i:i+row].ljust(stride,b'\0') for i in range(0,len(data),row)))
        jobs = []
        if layers:
            from download_layers import entries
            try:
                jobs = list(entries(manifest))
            except ValueError:
                pass  # Custom local packs need no remote installer.
        if missing_jobs(jobs):
            if not setup(jobs,display,keys,event):
                return
        first = random_portrait()
        capture = first is not None
        if capture:
            values = first
        next_check = 0
        while True:
            if time.monotonic() >= next_check:
                battery = read_battery()
                next_check = time.monotonic()+30
            display(screen(values,index,notice,battery),capture,portrait_width(values))
            capture = False
            while True:
                if not select.select([keys],[],[],max(0,next_check-time.monotonic()))[0]:
                    level = read_battery()
                    next_check = time.monotonic()+30
                    if level != battery:
                        battery = level
                        display(screen(values,index,notice,battery),panel_left=portrait_width(values))
                    continue
                _,_,kind,k,state = event.unpack(keys.read(event.size))
                if kind == 1 and (state == 1 or (state == 2 and k in moves)):
                    break
            notice = ''
            if k in HELP_KEYS:
                can_update = bool(jobs) and manifest.name != 'traits.csv'
                display(help_frame(values,index,battery,can_update))
                allowed = {1,16,48,LOAD_KEY,*HELP_KEYS}
                if can_update:
                    allowed.update((22,47))
                k = read_press(keys,event)
                while k not in allowed:
                    k = read_press(keys,event)
                if k in (1,48) or k in HELP_KEYS:
                    continue
            if k == LOAD_KEY:
                values,notice = load_menu(values,index,battery,display,keys,event)
                continue
            if k in (1,16):
                return
            if k == 22 and jobs and manifest.name != 'traits.csv':
                try:
                    action = update_menu(display,keys,event)
                except (OSError,ValueError):
                    notice = 'Update failed'
                    continue
                if action == 'quit':
                    return
                if action == 'updated':
                    values,index = reload_catalog(values,index)
                    jobs = list(entries(manifest))
                    notice = 'Updated'
                if action != 'verify':
                    continue
            if k in (22,47) and jobs:
                if not setup(jobs,display,keys,event,verify=True):
                    return
            elif k in moves:
                axis,delta = moves[k]
                if axis == 0:
                    index = (index+delta)%len(names)
                else:
                    choose(values,index,delta)
            elif k == 19:
                values = random_portrait() or random_portrait(local=False)
                capture = True
            elif k in (18,28):
                try:
                    notice = save(values,Path.home()/'Pictures'/'Moe')
                except (OSError,ValueError):
                    notice = 'Save failed'

moves = {code:(axis,step) for axis,pairs in enumerate([[(44,105,30),(46,106,32)],[(33,103,17),(45,108,31)]])
         for step,pair in zip((-1,1),pairs) for code in pair}
if __name__ == '__main__':
    if '--check' in sys.argv:
        render('<rect width="320" height="170"/>')
    elif '--launcher-art' in sys.argv:
        if launcher_art(manifest.parent):
            print('Generated moepocket.png and preview.png from local layers.')
        else:
            print('Local layers incomplete. Keeping the existing launcher icon.')
    elif '--preview' in sys.argv:
        values = random_portrait()
        if values is None:
            sys.exit('Download the PNG layers first.')
        frame = screen(values,0,battery=read_battery())
        if not isinstance(frame,tuple):
            sys.exit('Unable to render the selected layers.')
        render(frame,manifest.with_name('preview.png'))
    else:
        run()
