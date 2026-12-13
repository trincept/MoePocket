import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
with patch("sys.argv",["moe.py","--demo"]):
    import moe

class Maker(unittest.TestCase):
    def test_traits(self):
        images = set()
        for i,n in enumerate(moe.counts):
            for v in range(n):
                vals = [0]*len(moe.names)
                vals[i] = v
                pixels = moe.render(moe.screen(vals,i))
                self.assertEqual(len(pixels),320*170*4)
                images.add(b''.join(pixels[j:j+680] for j in range(0,len(pixels),1280)))
        self.assertEqual(len(images),1+sum(n-1 for n in moe.counts))

    def test_session(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fb = root/'fb0'
            fb.touch()
            for name,value in [('stride','640'),('virtual_size','320,170'),('bits_per_pixel','16')]:
                (root/name).write_text(value)
            keys = root/'keys'
            keys.write_bytes(b''.join(moe.struct.pack('@llHHi',0,0,1,k,1) for k in [138,138,35,1,44,33,46,45,18,138,38,28,16]))
            reader = Path.read_text
            with patch.dict(moe.os.environ,MOE_FB=str(fb),MOE_KEYS=str(keys),HOME=temp), patch('fcntl.ioctl'), patch.object(moe.Path,'read_text',lambda p,**kw:reader(root/p.name if str(p).startswith('/sys/class/graphics/') else p,**kw)):
                moe.run()
            self.assertEqual(fb.stat().st_size,320*170*2)
            meta = next(root.rglob('*.json'))
            data = json.loads(meta.read_text())
            self.assertEqual(data['attributes'][0]['value'],'Kitty')
            self.assertEqual(data['attributes'][-1]['value'],'Lilac')
            self.assertEqual(moe.struct.unpack('>II',(meta.parent/data['image']).read_bytes()[16:24]),(1024,1024))

    def test_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root/'traits.csv'
            file.write_text('trait_type,value,file\nSky,A & B,red.png\nSky,None,\n')
            moe.render('<rect width="170" height="170" fill="red"/>',root/'red.png',True)
            traits,layers = moe.catalog(file)
            with patch.multiple(moe,TRAITS=traits,layers=layers,names=list(traits),counts=[2]):
                self.assertEqual(moe.render(moe.screen([0],0))[:4],bytes.fromhex('0000ffff'))
                self.assertEqual(moe.portrait([1]),'')

    def test_import(self):
        import import_traits as imp
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            png = root/'image.png'
            moe.render('<rect width="170" height="170" fill="blue"/>',png,True)
            responses = [(b'<a href="list.csv">CSV</a>',imp.ROOT),
                         (b'Category,Name,Image URL\nHat,Bow,bow.png\nHat,None,\n',imp.ROOT+'list.csv'),
                         (png.read_bytes(),imp.ROOT+'bow.png')]
            with patch.object(imp,'fetch',side_effect=responses):
                imp.install(*imp.source(imp.ROOT),root)
            traits,layers = moe.catalog(root/'traits.csv')
            self.assertEqual(traits,{'Hat':['Bow','None']})
            self.assertEqual(layers['Hat','Bow'].read_bytes(),png.read_bytes())
            with self.assertRaises(ValueError):
                imp.parse(b'Token,Hat,Body\n1,Bow,Green')

    def test_supplied_catalog(self):
        import import_traits as imp
        base = Path(__file__).parent
        source = imp.parse((base/'moe-source.json').read_bytes())
        traits,layers = moe.catalog(base/'moe.csv')
        self.assertEqual((len(traits),len(layers)),(13,407))
        self.assertEqual({k:base/'layers'/v for k,v in source.items()},layers)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            paths = {k:folder/v for k,v in source.items()}
            with patch.multiple(moe,TRAITS=traits,layers=paths,names=list(traits),
                                counts=list(map(len,traits.values()))):
                values = [0]*13
                for i,options in enumerate(traits.values()):
                    for j in range(len(options)):
                        values[i] = j
                        moe.render(moe.screen(values,i))
                self.assertEqual(moe.save(values,folder),folder/'moe1.json')
                self.assertEqual(len(json.loads(next(folder.glob('*.json')).read_text())['attributes']),13)
                for k,opts in traits.items():
                    path = paths[k,opts[-1]]
                    path.parent.mkdir()
                    moe.render('<rect width="170" height="170" fill="red"/>',path)
                self.assertEqual(moe.save(values,folder),folder/'moe2.png')

    def test_asset_cache(self):
        import download_layers as dl
        from urllib.parse import unquote
        from io import BytesIO
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            manifest = folder/'moe.csv'
            manifest.write_bytes(Path(__file__).with_name('moe.csv').read_bytes())
            jobs = list(dl.entries(manifest))
            self.assertEqual(len(set(url for url,_ in jobs)),407)
            png = folder/'sample.png'
            moe.render('<rect width="170" height="170" fill="blue"/>',png)
            data = png.read_bytes()
            self.assertFalse(dl.valid(data[:-1]))
            self.assertFalse(dl.valid(b'<html>error'))
            with patch.object(dl,'CURL',None), patch.object(dl,'urlopen',side_effect=lambda *a,**kw:BytesIO(data)) as get:
                for url,path in jobs:
                    category = path.parent.name
                    remote = {'hair_front':'hair (front)','hair_back':'hair (back)'}.get(category,category)
                    self.assertEqual(unquote(url[len(dl.ROOT):]),remote+'/'+path.name)
                    self.assertFalse(set(" ()'?#") & set(url))
                    dl.cache(url,path)
                    dl.cache(url,path)
                self.assertEqual(get.call_count,407)
                jobs[0][1].write_bytes(data[:-1])
                dl.cache(*jobs[0])
                self.assertEqual(get.call_count,408)

    def test_device_setup(self):
        import os
        import download_layers as dl
        from io import BytesIO
        event = moe.struct.Struct('@llHHi')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            jobs = [('https://example.org/'+str(i),root/str(i)) for i in range(2)]
            moe.render('<rect width="10" height="10" fill="blue"/>',jobs[0][1])
            png = jobs[0][1].read_bytes()
            r,w = os.pipe()
            with os.fdopen(r,'rb',buffering=0) as keys, os.fdopen(w,'wb',buffering=0) as writer:
                def press(code):
                    writer.write(event.pack(0,0,1,code,1))
                def display(body):
                    moe.render(body)
                    if 'Retry' in body:
                        press(28)
                with patch.object(dl,'CURL',None), patch.object(dl,'urlopen',return_value=BytesIO(png)) as get:
                    press(48)
                    self.assertTrue(moe.setup(jobs,display,keys,event))
                    get.assert_not_called()
                    press(28)
                    with patch.object(dl,'fetch',side_effect=[OSError('offline'),png]) as fetch:
                        self.assertTrue(moe.setup(jobs,display,keys,event))
                        self.assertEqual(fetch.call_count,2)
                    self.assertEqual(jobs[1][1].read_bytes(),png)
                    press(16)
                    self.assertFalse(moe.setup(jobs,display,keys,event))

    def test_download_diagnostics(self):
        import download_layers as dl
        import queue
        from urllib.error import URLError, HTTPError
        from io import BytesIO
        with tempfile.TemporaryDirectory() as temp, patch.dict(moe.os.environ,HOME=temp):
            jobs = [('https://example.org/image.png',Path(temp)/'image.png')]
            for cause,label in [(URLError(dl.socket.gaierror(-2,'unknown host')),'DNS'),
                                (HTTPError(jobs[0][0],404,'missing',{},None),'HTTP 404'),
                                (URLError(dl.ssl.SSLCertVerificationError('invalid')),'TLS'),
                                (OSError(28,'full'),'Storage full')]:
                updates = queue.Queue()
                with patch.object(dl,'cache',side_effect=cause):
                    moe.download_worker(jobs,updates)
                self.assertIn(label,updates.queue[-1][1])
            self.assertEqual(len((Path(temp)/'moe-download.log').read_text().splitlines()),4)
            png = jobs[0][1]
            moe.render('<rect width="170" height="170" fill="blue"/>',png)
            limit = HTTPError(jobs[0][0],429,'slow',{'Retry-After':'12'},None)
            with patch.object(dl,'CURL',None), patch.object(dl,'urlopen',side_effect=[limit,BytesIO(png.read_bytes())]), patch.object(dl.time,'sleep') as sleep:
                self.assertTrue(dl.valid(dl.fetch(jobs[0][0])))
                sleep.assert_called_once_with(12)

    def test_curl_backend(self):
        import download_layers as dl
        def response(cmd,**kwargs):
            Path(cmd[cmd.index('-o')+1]).write_bytes(body)
            Path(cmd[cmd.index('-D')+1]).write_bytes(b'HTTP/2 429\r\nRetry-After: 8\r\n\r\n')
            return dl.subprocess.CompletedProcess(cmd,0,status,b'')
        with tempfile.TemporaryDirectory() as tmp, patch.object(dl,'CURL','curl'), patch.object(dl.subprocess,'run',response), patch.object(dl.time,'sleep'):
            path = Path(tmp)/'test.png'
            url = 'https://example.org/test.png'
            status,body = b'200',b'<html>Forbidden</html>'
            with self.assertRaises(ValueError):
                dl.cache(url,path)
            self.assertFalse(path.exists())
            for status in [b'403',b'429']:
                with self.assertRaises(dl.HTTPError) as caught:
                    dl.cache(url,path)
                self.assertEqual(caught.exception.code,int(status))
                self.assertEqual(caught.exception.headers['Retry-After'],'8')
            status,body = b'200',Path(__file__).with_name('moepocket.png').read_bytes()
            dl.cache(url,path)
            self.assertEqual(path.read_bytes(),body)

    def test_live_updates(self):
        import trait_updates as up
        import download_layers as dl
        import os
        base = Path(__file__).parent
        data = (base/'moe-source.json').read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root/'moe.csv'
            manifest.write_bytes((base/'moe.csv').read_bytes())
            self.assertEqual(up.stage(manifest,data),(None,[]))
            remote = json.loads(data)
            remote['hair_back'].insert(0,dict(file="blue sky.png",label="Blue Sky New"))
            remote['scarf'] = [dict(file="red.png",label="Red")]
            payload = json.dumps(remote).encode()
            pending,jobs = up.stage(manifest,payload)
            self.assertEqual(len(jobs),2)
            self.assertIn('hair%20%28back%29/blue%20sky.png',jobs[0][0])
            pending.unlink()
            with self.assertRaises(ValueError):
                up.stage(manifest,b'{"bad":[{"file":"../bad.png","label":"Bad"}]}')
            traits,layers = moe.maker_catalog(manifest)
            event = moe.struct.Struct('@llHHi')
            r,w = os.pipe()
            png = (base/'moepocket.png').read_bytes()
            with os.fdopen(r,'rb',buffering=0) as keys, os.fdopen(w,'wb',buffering=0) as writer, patch.multiple(moe,manifest=manifest,TRAITS=traits,layers=layers,names=list(traits),counts=list(map(len,traits.values()))), patch.dict(os.environ,HOME=tmp), patch.object(dl,'request_image',return_value=payload):
                def display(body):
                    moe.render(body)
                    if 'Install new traits' in body:
                        writer.write(event.pack(0,0,1,28,1))
                    if 'Retry' in body:
                        writer.write(event.pack(0,0,1,48,1))
                with patch.object(dl,'fetch',side_effect=[png,OSError('offline')]):
                    self.assertEqual(moe.update_menu(display,keys,event),'back')
                self.assertFalse((root/'moe-live.csv').exists())
                with patch.object(dl,'fetch',return_value=png) as get:
                    self.assertEqual(moe.update_menu(display,keys,event),'updated')
                    self.assertEqual(get.call_count,1)
                prior = [1]*13
                prior[5] = None
                prior[-1] = 0
                values,index = moe.reload_catalog(prior,4)
                self.assertEqual(values,prior+[0])
                self.assertEqual(moe.names[index],'hair_back')
                self.assertEqual(sum(map(bool,moe.layers.values())),409)
                self.assertEqual(up.stage(moe.manifest,payload),(None,[]))

    def test_cardputer_navigation(self):
        for key,arrow,axis,delta in [(44,105,0,-1),(46,106,0,1),(33,103,1,-1),(45,108,1,1)]:
            self.assertEqual(moe.moves[key],(axis,delta))
            self.assertEqual(moe.moves[arrow],(axis,delta))

    def test_preview_reuses_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            traits = {'Ground':['Red'],'Cover':['Blue','Green']}
            layers = {}
            for key,options in traits.items():
                for color in options:
                    path = Path(tmp)/(color+'.png')
                    opacity = 1 if key == 'Ground' else 0.5
                    moe.render(f'<rect width="170" height="170" fill="{color.lower()}" opacity="{opacity}"/>',path,True)
                    layers[key,color] = path
            with patch.multiple(moe,TRAITS=traits,layers=layers,names=list(traits),counts=[1,2]), patch.object(moe,'read_png',wraps=moe.read_png) as reads:
                def frame(choice,index):
                    pixels = moe.render(moe.screen([0,choice],index))
                    offset = 4*(80*320+80)
                    return pixels[offset:offset+4]
                original = frame(0,0)
                self.assertEqual(original,bytes([128,0,127,255]))
                self.assertEqual(frame(0,1),original)
                self.assertEqual(reads.call_count,2)
                self.assertNotEqual(frame(1,1),original)
                self.assertEqual(frame(0,1),original)
                self.assertEqual(reads.call_count,3)
                self.assertEqual(moe.rgb565(bytes([0,0,255,255])*320*170),b'\x00\xf8'*320*170)

    def test_three_row_pages(self):
        options = ['Style '+c for c in 'ABCDEFGH']
        for i in [0,1,2,3,4,5,6,7,0,7,6,5,4,3,2]:
            rows = list(moe.trait_page(options,i))
            self.assertEqual([v for _,v in rows],options[i//3*3:i//3*3+3])
            self.assertEqual(rows[i%3],(i,options[i]))
        with patch.multiple(moe,TRAITS={'Mood':options},names=['Mood'],counts=[8],
                            layers={('Mood',v):None for v in options}):
            for i in (2,3,2,7):
                svg,_ = moe.screen([i],0)
                self.assertIn(f'y="{41+31*(i%3)}" width="155"',svg)
                for j,v in enumerate(options):
                    self.assertEqual('>'+v+'</text>' in svg,j//3==i//3)

    def test_real_preview_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            red = root/'red.png'
            moe.render('<rect width="170" height="170" fill="red"/>',red,True)
            with patch.multiple(moe,manifest=root/'moe.csv',TRAITS={'Sky':['Blue','Red']},
                                names=['Sky'],counts=[2],layers={('Sky','Blue'):root/'missing.png',('Sky','Red'):red}):
                values = moe.random_portrait()
                self.assertEqual(values,[1])
                frame = moe.screen(values,0)
                self.assertEqual(moe.capture_frame(frame),moe.render(frame))
                png = root/'preview.png'
                original = png.read_bytes()
                self.assertEqual(moe.struct.unpack('>II',original[16:24]),(320,170))
                red.unlink()
                self.assertIsNone(moe.random_portrait())
                moe.capture_frame(moe.screen([0],0))
                self.assertEqual(png.read_bytes(),original)

    def test_exclusive_hair(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            traits = {'hair_back':['Red','Pink'],'hair_front':['Blue','Green']}
            paths = {(k,v):root/(v+'.png') for k,options in traits.items() for v in options}
            with patch.multiple(moe,TRAITS=traits,layers=paths,names=list(traits),counts=[2,2]):
                values = moe.initial_values()
                self.assertEqual(values,[0,None])
                moe.render('<rect width="170" height="170" fill="blue"/>',paths['hair_front','Blue'],True)
                self.assertEqual(moe.random_portrait(),[None,0])
                moe.choose(values,1,1)
                self.assertEqual(values,[None,0])
                svg,pixels = moe.screen(values,0)
                self.assertIn('>Off<',svg)
                self.assertEqual(pixels.raw[:4],bytes.fromhex('ff0000ff'))
                self.assertTrue(moe.save(values,root))
                attrs = json.loads(next(root.glob('*.json')).read_text())['attributes']
                self.assertEqual(attrs,[{'trait_type':'hair_front','value':'Blue'}])
                moe.choose(values,0,-1)
                self.assertEqual(values,[1,None])
                for _ in range(50):
                    self.assertEqual(moe.random_portrait(local=False).count(None),1)

    def test_optional_traits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root/'moe.csv'
            manifest.write_text('trait_type,value,file\nbase,Blue,blue.png\n'+
                ''.join(f'{key},Red,red.png\n' for key in sorted(moe.OPTIONAL)))
            traits,paths = moe.maker_catalog(manifest)
            moe.render('<rect width="170" height="170" fill="blue"/>',root/'blue.png',True)
            with patch.multiple(moe,TRAITS=traits,layers=paths,names=list(traits),counts=list(map(len,traits.values()))):
                values = moe.initial_values()
                self.assertEqual(moe.random_portrait(),values)
                self.assertTrue(moe.ready(values))
                self.assertEqual(moe.portrait(values).count('<image'),1)
                self.assertTrue(moe.save(values,root))
                attrs = json.loads(next(root.glob('*.json')).read_text())['attributes']
                self.assertEqual({a['trait_type'] for a in attrs if a['value']=='Off'},moe.OPTIONAL)
                moe.render('<rect width="170" height="170" fill="red"/>',root/'red.png',True)
                for index in range(1,len(traits)):
                    self.assertEqual(traits[moe.names[index]],['Off','Red'])
                    moe.choose(values,index,1)
                    self.assertEqual(moe.preview(values).raw[:4],bytes.fromhex('0000ffff'))
                    moe.choose(values,index,-1)
                    self.assertEqual(moe.preview(values).raw[:4],bytes.fromhex('ff0000ff'))

    def test_independent_optional_weights(self):
        traits = {key:['Off','A','B','C'] for key in sorted(moe.OPTIONAL)}
        with patch.multiple(moe,TRAITS=traits,names=list(traits)), \
             patch.object(moe.random,'random',side_effect=[0.499,0.5]*2+[0.5]), \
             patch.object(moe.random,'choice',side_effect=[1,2,3]) as choose:
            self.assertEqual(moe.random_portrait(local=False),[0,1,0,2,3])
            self.assertEqual(choose.call_count,3)
            for args in choose.call_args_list:
                self.assertEqual(args[0][0],[1,2,3])

    def test_launcher_art(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder/'blue.png'
            with patch.multiple(moe,TRAITS={'base':['Blue']},names=['base'],counts=[1],
                                layers={('base','Blue'):source}):
                self.assertFalse(moe.launcher_art(folder))
                moe.render('<rect width="170" height="170" fill="blue"/>',source,True)
                self.assertTrue(moe.launcher_art(folder))
                for file,dimensions in [('moepocket.png',(256,256)),('preview.png',(320,170))]:
                    path = folder/file
                    self.assertEqual(moe.struct.unpack('>II',path.read_bytes()[16:24]),dimensions)
                    img = moe.read_png(moe.os.fsencode(path))
                    try:
                        self.assertEqual(moe.image_width(img),dimensions[0])
                    finally:
                        moe.destroy_image(img)

    def test_native_portrait_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder/'sky.png'
            moe.render('<rect width="1000" height="1100" fill="red"/>',path,'native')
            with patch.multiple(moe,TRAITS={'background':['Sky']},names=['background'],
                                layers={('background','Sky'):path},counts=[1]):
                def pixel(frame,x,y):
                    start = (320*y+x)*4
                    return frame[start:start+4]
                red = bytes.fromhex('0000ffff')
                screen = moe.render(moe.screen([0],0))
                for x in (0,154):
                    self.assertEqual(pixel(screen,x,80),red)
                self.assertNotEqual(pixel(screen,155,80),red)
                data = moe.base64.b64encode(path.read_bytes()).decode()
                download = moe.render(moe.download_screen(1,2,'Test',preview=data))
                for x in (248,307):
                    self.assertEqual(pixel(download,x,40),red)
                moe.save([0],folder)
                out = next(folder.glob('moe*.png'))
                self.assertEqual(moe.png_dimensions(out,out.stat().st_mtime_ns),(1000,1100))
                self.assertEqual(moe.thumbnail(out,0,0,155).raw,red*(155*170))

    def test_offline_check_and_resume(self):
        import download_layers as dl
        from io import BytesIO
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            jobs = [(str(i),root/str(i)) for i in range(3)]
            jobs[0][1].write_bytes(Path(__file__).with_name('moepocket.png').read_bytes())
            jobs[1][1].write_bytes(b'broken')
            with patch.object(dl,'fetch') as fetch:
                self.assertEqual(moe.missing_jobs(jobs),jobs[2:])
                self.assertEqual(moe.verify_jobs(jobs,moe.render),jobs[1:])
                fetch.assert_not_called()

    def test_required_makeup(self):
        traits,paths = moe.maker_catalog(Path(__file__).with_name('moe.csv'))
        self.assertEqual(len(traits['makeup']),11)
        self.assertTrue(all(paths['makeup',v] for v in traits['makeup']))
        self.assertEqual({k for k,v in traits.items() if v[0]=='Off'},
                         {'overlay','gear','headwear','earrings','decorations'})
        self.assertFalse(any('None' in v for v in traits.values()))

    def test_battery_indicator(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root/'bq27220-0'/'capacity'
            path.parent.mkdir()
            for value,color in [(0,'#ff515e'),(29,'#ff515e'),(30,'#ffdb54'),
                                (59,'#ffdb54'),(60,'#54e794'),(100,'#54e794')]:
                path.write_text(f'{value}\n')
                level = moe.read_battery(root)
                self.assertEqual(level,value)
                svg = moe.battery_icon(level)
                self.assertIn(color,svg)
                self.assertIn(f'>{value}</text>',svg)
                self.assertNotIn('%',svg)
            for bad in ['101','-1','unknown']:
                path.write_text(bad)
                self.assertIsNone(moe.read_battery(root))
            path.unlink()
            self.assertIn('>--<',moe.battery_icon(moe.read_battery(root)))

    def test_numbered_save_notice(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(moe.os.environ,HOME=tmp):
            folder = Path(tmp)/'Pictures'/'Moe'
            folder.mkdir(parents=True)
            old = folder/'moe-20261212-000000.png'
            old.write_bytes(b'original')
            values = moe.initial_values()
            for number in (1,2):
                path = moe.save(values,folder)
                self.assertEqual(path.name,f'moe{number}.png')
                self.assertEqual(json.loads(path.with_suffix('.json').read_text())['image'],path.name)
                self.assertIn('~/Pictures/Moe/'+path.name,moe.screen(values,0,path))
            (folder/'moe9.json').touch()
            self.assertEqual(moe.save(values,folder).name,'moe10.png')
            (folder/'moe11.png').touch()
            self.assertEqual(moe.save(values,folder).name,'moe12.png')
            self.assertEqual(old.read_bytes(),b'original')

    def test_help_load_and_cancel(self):
        from io import BytesIO
        event = moe.struct.Struct('@llHHi')
        def presses(*codes):
            return BytesIO(b''.join(event.pack(0,0,1,k,1) for k in codes))
        original = moe.initial_values()
        help_svg = moe.help_frame(original,0,82)
        for title in ('H / Esc','Load portrait','Trait updates','Verify artwork'):
            self.assertIn(title,help_svg)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(moe.os.environ,HOME=tmp):
            folder = Path(tmp)/'Pictures'/'Moe'
            changed = original.copy()
            changed[0] = 1
            moe.save(original,folder)
            moe.save(changed,folder)
            moe.os.utime(folder/'moe1.json',(1,1))
            loaded,_ = moe.load_menu(original,0,82,moe.render,presses(28),event)
            self.assertEqual(loaded,changed)
            loaded,_ = moe.load_menu(changed,0,82,moe.render,presses(45,28),event)
            self.assertEqual(loaded,original)
            loaded,_ = moe.load_menu(changed,0,82,moe.render,presses(45,48),event)
            self.assertEqual(loaded,changed)
            (folder/'moe2.json').write_text('invalid')
            loaded,_ = moe.load_menu(original,0,82,moe.render,presses(28,1),event)
            self.assertEqual(loaded,original)

    def test_lcd_dithering(self):
        frame = moe.render(moe.screen(moe.initial_values(),0))
        for bits in (16,32):
            filtered = moe.dither_panel(frame,170,bits)
            self.assertEqual(filtered,moe.dither_panel(frame,170,bits))
            self.assertEqual(frame[3::4],filtered[3::4])
            for y in range(170):
                start = y*1280
                self.assertEqual(frame[start:start+680],filtered[start:start+680])
        # Measure displayed row averages in an unobstructed strip of gold.
        def error(source):
            packed = moe.rgb565(source)
            total = 0
            for y in range(43,68):
                start = y*320+272
                row = moe.struct.unpack_from('<16H',packed,start*2)
                for ch,(shift,mask) in enumerate(((0,31),(5,63),(11,31))):
                    avg = sum((p>>shift)&mask for p in row)*255/(16*mask)
                    total += abs(avg-frame[start*4+ch])
            return total
        self.assertLess(error(moe.dither_panel(frame,170,16)),error(frame))
