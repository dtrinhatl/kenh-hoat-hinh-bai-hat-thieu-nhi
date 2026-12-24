// node render.js <thư mục tập> <out.mp4>   |   node render.js <tập> --stills 1,20.5,40 <thư mục ảnh>
const{chromium}=require('playwright'),fs=require('fs'),{spawn,execFileSync}=require('child_process'),path=require('path');
const[d,out,arg,dir]=process.argv.slice(2),TL=JSON.parse(fs.readFileSync(d+'/timeline.json'));
const b64=f=>fs.readFileSync(path.join(__dirname,f)).toString('base64');
const face=(s,r)=>`@font-face{font-family:Baloo;font-weight:800;src:url(data:font/woff2;base64,${b64(`baloo-2-${s}-800-normal.woff2`)});unicode-range:${r}}`;
const html=`<style>${face('latin','U+0000-00FF,U+2000-206F')}${face('vietnamese','U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB')}body{margin:0}</style><canvas id=c width=1920 height=1080></canvas><script>${fs.readFileSync(__dirname+'/scenes.js','utf8')}</script>`;
async function page(b){const p=await b.newPage();p.on('pageerror',e=>{console.error(e.message);process.exit(1)});await p.setContent(html);await p.evaluate(async tl=>{TL=tl;await document.fonts.load('800 60px Baloo','aă');await document.fonts.load('800 60px Baloo','ạặơ')},TL);return p}
const shot=(p,f)=>p.evaluate(f=>{render(f);return cv.toDataURL('image/jpeg',.93).slice(23)},f).then(s=>Buffer.from(s,'base64'));
(async()=>{
 if(out=='--thumb'){const b=await chromium.launch(),p=await page(b);const x=await p.evaluate(()=>{(SC['thumb'+(TL.ep>1?TL.ep:'')])();const o=document.createElement('canvas');o.width=1280;o.height=720;const q=o.getContext('2d');q.imageSmoothingQuality='high';q.drawImage(cv,0,0,1280,720);return o.toDataURL('image/jpeg',.9).slice(23)});fs.writeFileSync(arg,Buffer.from(x,'base64'));await b.close();return}
 if(out=='--stills'){const b=await chromium.launch(),p=await page(b);for(const t of arg.split(','))fs.writeFileSync(`${dir}/s${t.padStart(6,'0')}.jpg`,await shot(p,Math.round(t*TL.fps)));await b.close();return}
 const N=Math.round(TL.duration*TL.fps),K=4,tmp=fs.mkdtempSync(require('os').tmpdir()+'/r');
 await Promise.all([...Array(K).keys()].map(async k=>{const b=await chromium.launch(),p=await page(b),ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate',TL.fps,'-c:v','mjpeg','-i','-','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',`${tmp}/${k}.mp4`],{stdio:['pipe','inherit','inherit']});
  for(let f=Math.floor(N*k/K);f<Math.floor(N*(k+1)/K);f++)if(!ff.stdin.write(await shot(p,f)))await new Promise(r=>ff.stdin.once('drain',r));
  ff.stdin.end();await new Promise(r=>ff.on('close',r));await b.close()}));
 fs.writeFileSync(tmp+'/l.txt',[...Array(K).keys()].map(k=>`file '${tmp}/${k}.mp4'`).join('\n'));
 execFileSync('ffmpeg',['-y','-loglevel','error','-f','concat','-safe','0','-i',tmp+'/l.txt','-i',d+'/audio.wav','-c:v','copy','-af','loudnorm=I=-14:TP=-1.5','-ar','48000','-c:a','aac','-b:a','192k','-movflags','+faststart','-shortest',out]);fs.rmSync(tmp,{recursive:true})})();
