// Headless smoke test for the portable HTML, with a simulated DOM and canvas.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const hosted=process.argv.includes('--hosted');
const page=fs.readFileSync(__dirname+(hosted?'/index.html':'/MoePocket.html'),'utf8');
const scripts=Array.from(page.matchAll(/<script>([\s\S]*?)<\/script>/g),m=>m[1]);
if(!hosted)assert.ok(page.indexOf('id="loading"')<page.indexOf('id="asset0"'));
assert.ok(!page.includes('body.busy canvas'));
const code=scripts.join('\n');
const assets=new Map();
for(const match of page.matchAll(/id="(asset\d+)">([^<]+)<\/script>/g)){
  assert.ok(match[2].startsWith('iVBORw0KGgo'));
  assets.set(match[1],{textContent:match[2]});
}
assert.equal(assets.size,hosted?0:407);
if(hosted){
  const urls=JSON.parse(page.match(/const urls=(\[.*?\]);/)[1]);
  assert.equal(urls.length,407);
  for(const url of urls)assert.ok(fs.existsSync(__dirname+'/'+decodeURIComponent(url)));
}
const drawing=[];
const frames=[];
const context={
  clearRect(){assert.fail('Visible portrait cleared')},
  drawImage(img){
    assert.equal(this.globalCompositeOperation,'copy');
    assert.equal(img,backCanvas);
    frames.push(drawing.slice());
  }
};
const backCanvas={getContext(){return backContext}};
const backContext={
  clearRect(){drawing.length=0},
  drawImage(img){drawing.push(img)}
};
const controls={};
for(const key of ['maker','panel','portrait','status','open']){
  controls[key]={style:{},listeners:{},setAttribute(){},getContext(){return context},
    addEventListener(name,handler){this.listeners[name]=handler},
    getBoundingClientRect(){return {left:155,top:0,width:165,height:170}}};
}
const history=[];
controls.loading={hidden:false,set textContent(value){history.push(parseInt(value.split(' ')[1]))}};
const sandbox={
  history,hosted,
  frames,assert,Blob,TextEncoder,TextDecoder,console,controls,drawing,
  fixture:Uint8Array.from(fs.readFileSync(__dirname+'/preview.png')),
  window:{addEventListener(){}},clearTimeout(){},setTimeout(fn,ms){if(ms===120)fn()},
  document:{createElement(tag){assert.equal(tag,'canvas');return backCanvas},body:{classList:{add(){},remove(){}}},getElementById(id){return controls[id]||assets.get(id)}},
  Image:class {async decode(){assert.ok(this.src.startsWith(hosted?'layers/':'data:image/png;base64,iVBOR'))}}
};
const tests=`
(async()=>{
  await refresh();
  assert.ok(!busy && drawing.length>=7);
  if(!hosted)assert.ok(history.length>30 && history.includes(95) && history.includes(99));
  assert.ok(history.every((p,i)=>!i || p>=history[i-1]));
  assert.equal(history.at(-1),100);
  assert.ok(controls.loading.hidden);
  const original=values.slice();
  const count=frames.length;
  let release;
  const delayed=new Promise(resolve=>{release=resolve});
  values[0]=(original[0]+1)%cats[0].options.length;
  cache.set(cats[0].images[values[0]],delayed);
  const pending=refresh();
  await Promise.resolve();
  assert.equal(frames.length,count);
  assert.ok(busy);
  values=original.slice();
  await refresh();
  assert.equal(frames.length,count+1);
  release({});await pending;
  assert.equal(frames.length,count+1,'Older request replaced newer frame');
  assert.ok(!busy);
  action('h');assert.ok(panel.innerHTML.includes('Load PNG'));
  action('h');assert.equal(help,false);
  action('c');assert.equal(category,1);action('z');assert.equal(category,0);
  action('x');action('f');assert.deepEqual(values,original);
  action('+');assert.ok(controls.maker.style.width.includes('640px'));
  action('-');assert.ok(controls.maker.style.width.includes('320px'));
  const click=(clientX,clientY)=>panel.listeners.click({clientX,clientY});
  click(164,146);assert.equal(category,cats.length-1);
  click(179,146);assert.equal(category,0);
  click(260,146);assert.equal(values[0],(original[0]+cats[0].options.length-1)%cats[0].options.length);
  click(274,146);assert.equal(values[0],original[0]);
  click(222,21);assert.equal(category,5);
  click(190,60);assert.equal(values[4],null);
  for(let i=0;i<cats.length;i++){
    category=i;
    for(let n=0;n<cats[i].options.length;n++){
      select(n);assert.equal(values[i],n);
      assert.ok(panel.innerHTML.includes('linearGradient'));
      assert.ok(panel.innerHTML.includes('>Help</text>'));
    }
  }
  randomize();await refresh();
  assert.equal(values.filter(x=>x===null).length,1);
  let output;
  download=(blob,name)=>{output={blob,name}};
  canvas.toBlob=cb=>cb(new Blob([fixture]));
  await save(false);
  assert.equal(output.name,'moe1.png');
  const png=await output.blob.arrayBuffer();
  const recipe=readRecipe(png);
  assert.deepEqual(restore(recipe),values);
  const saved=values.slice();
  randomize();await openFile(new Blob([png]));assert.deepEqual(values,saved);
  await save(true);assert.equal(output.name,'moe1.json');
  const json=await output.blob.arrayBuffer();
  assert.deepEqual(readRecipe(json),recipe);
  assert.throws(()=>restore({attributes:[]}));
  return new Uint8Array(png);
})()`;
vm.runInNewContext(code+'\n'+tests,sandbox).then(png=>{
  if(!hosted && process.argv[2])fs.writeFileSync(process.argv[2],png);
  console.log(hosted?'Hosted:':'Portable:', '407 images, 412 options, shortcuts, zoom, click and PNG/JSON round trips passed');
}).catch(e=>{console.error(e);process.exitCode=1});
