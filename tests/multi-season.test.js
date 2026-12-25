'use strict';
async function runTests(html) {
  const assert=(v,msg)=>{if(!v)throw Error(msg)};
  const ids=new Map(),calls=[],data=new Map(),videoFiles=new Set(),stored=new Map();let n=0;
  const copy=x=>JSON.parse(JSON.stringify(x));
  const episode=(id,position=0)=>({id,name:id+'.mp4',position,duration:100});
  const seed=[
    {id:'season-1',title:'Sample Series',season:1,created:1,lastWatched:777,lastIndex:1,poster:'poster-1',episodes:[episode('s1e1',12),episode('s1e2',37)]},
    {id:'season-2',title:'  SAMPLE SERIES  ',season:2,created:2,episodes:[episode('s2e1',0)]},
    {id:'other-series',title:'Another Series',season:10,created:3,episodes:[episode('b1')]}
  ];seed.forEach(s=>{data.set(s.id,copy(s));s.episodes.forEach(e=>videoFiles.add(e.id))});
  class Element {
    constructor(tag='div'){this.tagName=tag.toUpperCase();this.children=[];this.style={};this.value='';this.files=[];this.hidden=false;this.disabled=false;this.open=false;this.paused=true;this.duration=NaN;this.currentTime=0;this.ended=false;this.classList={add(){},remove(){},contains(){return false}}}
    append(...xs){this.children.push(...xs)}replaceChildren(...xs){this.children=xs}
    setAttribute(){}removeAttribute(){}addEventListener(){}querySelector(){return new Element()}
    showModal(){this.open=true}close(){this.open=false}
    reset(){get('showName').value='';get('season').value='1';get('videos').files=[];get('poster').files=[]}
    async play(){this.paused=false}pause(){this.paused=true}load(){}
  }
  const get=id=>{if(!ids.has(id))ids.set(id,new Element());return ids.get(id)};
  const doc={getElementById:get,createElement:tag=>new Element(tag),addEventListener(){},fullscreenElement:null};
  const storage={getItem:k=>stored.get(k),setItem:(k,v)=>stored.set(k,v)};
  const fetchMock=async(url,options={})=>{const [,kind,id]=url.slice(1).split('/');const method=options.method||'GET';calls.push({kind,id,method});
    if(method==='GET'&&kind==='shows')return{ok:true,json:async()=>[...data.values()].map(copy)};
    if(method==='PUT'&&kind==='shows'){const s=JSON.parse(options.body);data.set(id,s);return{ok:true}}
    if(method==='PUT'&&kind==='videos'){videoFiles.add(id);return{ok:true}}
    if(method==='DELETE'&&kind==='videos'){videoFiles.delete(id);return{ok:true}}
    return{ok:true,json:async()=>({})}
  };
  const js=html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const execute=new Function('document','fetch','crypto','localStorage','window','matchMedia','MutationObserver','URL','confirm','setTimeout','clearTimeout','requestAnimationFrame','cancelAnimationFrame',js+'\nreturn {refresh,openDetails,openUpload,seriesKey,seasonsFor,groupSeries,duplicateSeason,nextSeasonNumber,sortFiles,saveProgress,play,getShows:()=>shows};');
  const app=execute(doc,fetchMock,{randomUUID:()=>('test-id-'+(++n))},storage,{addEventListener(){}},()=>({matches:false}),class{observe(){}},{revokeObjectURL(){}},()=>false,()=>1,()=>{},()=>1,()=>{});
  await app.refresh();
  assert(get('libraryGrid').children.length===2,'one card per normalized series');
  assert(get('continueGrid').children.length===1,'continue watching grouped');
  assert(app.seriesKey(' Sample  SERIES ')==='sample series','normalization');
  app.openDetails('season-1');assert(get('seasonSelector').children.length===2,'selector lists both seasons');
  assert(get('seasonSelector').value==='season-1','correct selected season');
  assert(get('episodes').children.length===2,'season 1 episode list');
  get('seasonSelector').value='season-2';get('seasonSelector').onchange();
  assert(get('episodes').children.length===1,'switch season shows its own episodes');
  get('addSeason').onclick();assert(get('showName').readOnly,'new season series title locked');assert(get('season').value===3,'next season suggested');
  const fake=name=>({name,type:'video/mp4'});
  get('videos').files=[fake('Sample Series S03E10.mp4'),fake('Sample Series S03E02.mp4'),fake('Sample Series S03E01.mp4')];
  await get('uploadForm').onsubmit({preventDefault(){}});
  const s3=[...data.values()].find(x=>x.season===3);assert(s3&&s3.episodes.length===3,'new season saved separately');
  assert(s3.episodes.map(e=>e.name.match(/E(\d+)/)[1]).join(',')==='01,02,10','filename episode ordering');
  assert(get('libraryGrid').children.length===2,'no separate new library card');
  assert(get('seasonSelector').value===s3.id,'new season selected after upload');
  assert(get('episodes').children.map(e=>e.children[0].textContent).join(',')==='01,02,03','automatic sequential episode numbering');
  assert(JSON.stringify(data.get('season-1'))===JSON.stringify(seed[0]),'season 1 and old progress unchanged');
  assert(JSON.stringify(data.get('season-2'))===JSON.stringify(seed[1]),'season 2 unchanged');
  assert(videoFiles.has('s1e1')&&videoFiles.has('s1e2')&&videoFiles.has('s2e1'),'existing videos preserved');
  get('addSeason').onclick();get('season').value=1;get('videos').files=[fake('duplicate.mp4')];const writes=calls.filter(c=>c.method==='PUT').length;
  await get('uploadForm').onsubmit({preventDefault(){}});assert(calls.filter(c=>c.method==='PUT').length===writes,'duplicate rejected before writing videos');
  assert(get('uploadStatus').textContent.includes('already exists'),'duplicate error shown');
  get('upload').close();app.openDetails(s3.id);get('addMore').onclick();get('videos').files=[fake('episode 11.mp4')];
  await get('uploadForm').onsubmit({preventDefault(){}});assert(data.get(s3.id).episodes.length===4,'append to existing season');
  assert(data.get(s3.id).episodes[0].id===s3.episodes[0].id,'append preserves episode IDs');
  get('details').close();await app.play('season-1',0);const v=get('video');v.duration=100;v.currentTime=24;await app.saveProgress();
  await app.play('season-2',0);v.duration=100;v.currentTime=52;await app.saveProgress();
  assert(data.get('season-1').episodes[0].position===24,'season 1 playback position saved independently');
  assert(data.get('season-1').episodes[1].position===37,'other original episode untouched');
  assert(data.get('season-2').episodes[0].position===52,'season 2 playback position saved independently');
  assert(!calls.some(c=>c.method==='DELETE'),'no deletion during successful imports/progress changes');
  return 'PASS: grouping, season selector, add season, natural numbering, duplicate prevention, append, existing videos/records/history, independent playback progress';
}

runTests(require('node:fs').readFileSync(require('node:path').join(__dirname,'..','index.html'),'utf8')).then(console.log).catch(err=>{console.error(err);process.exitCode=1});
