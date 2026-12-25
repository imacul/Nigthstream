'use strict';
async function runTests(html) {
  const assert=(v,msg)=>{if(!v)throw Error(msg)};
  const ids=new Map(),calls=[],data=new Map(),videoFiles=new Set(),stored=new Map(),timers=new Map();let timerId=0,n=0,allowDelete=false,failPut=false,failDelete=false;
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
    setAttribute(){}removeAttribute(){}addEventListener(){}querySelector(){return new Element()}animate(){return{cancel(){}}}
    showModal(){this.open=true}close(){this.open=false}
    reset(){get('showName').value='';get('season').value='1';get('videos').files=[];get('poster').files=[]}
    async play(){this.paused=false}pause(){this.paused=true}load(){}
  }
  const get=id=>{if(!ids.has(id))ids.set(id,new Element());return ids.get(id)};
  const doc={getElementById:get,createElement:tag=>new Element(tag),addEventListener(){},fullscreenElement:null};
  const storage={getItem:k=>stored.get(k),setItem:(k,v)=>stored.set(k,v)};
  const fetchMock=async(url,options={})=>{const [,kind,id]=url.slice(1).split('/');const method=options.method||'GET';calls.push({kind,id,method});
    if(method==='POST'&&kind==='scan-folder')return{ok:true,json:async()=>({token:'scan-test',found:2,ready:1,duplicates:1,conflicts:0,skipped:0,truncated:false,groups:[{title:'Linked Sample',season:1,count:1,existing:false,sample:['Linked.Sample.S01E01.mp4']}]})};
    if(method==='POST'&&kind==='import-folder'){if(JSON.parse(options.body).token!=='scan-test')throw Error('Wrong scan token');data.set('linked-sample',{id:'linked-sample',title:'Linked Sample',season:1,created:10,episodes:[{...episode('linked-ep'),linked:true}]});return{ok:true,json:async()=>({imported:1,groups:1,duplicates:1,conflicts:0,missing:0,errors:[]})}}
    if(method==='GET'&&kind==='shows')return{ok:true,json:async()=>[...data.values()].map(copy)};
    if(method==='PUT'&&kind==='shows'){if(failPut)return{ok:false,status:500};const s=JSON.parse(options.body);data.set(id,s);return{ok:true}}
    if(method==='PUT'&&kind==='videos'){videoFiles.add(id);return{ok:true}}
    if(method==='DELETE'&&kind==='videos'){if(failDelete)return{ok:false,status:500};videoFiles.delete(id);return{ok:true}}
    return{ok:true,json:async()=>({})}
  };
  const js=html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const execute=new Function('document','fetch','crypto','localStorage','window','matchMedia','MutationObserver','URL','confirm','setTimeout','clearTimeout','requestAnimationFrame','cancelAnimationFrame',js+'\nreturn {refresh,openDetails,openUpload,seriesKey,seasonsFor,groupSeries,duplicateSeason,nextSeasonNumber,sortFiles,saveProgress,play,episodeTarget,step,getShows:()=>shows};');
  const app=execute(doc,fetchMock,{randomUUID:()=>('test-id-'+(++n))},storage,{addEventListener(){}},()=>({matches:false}),class{observe(){}},{revokeObjectURL(){}},()=>allowDelete,fn=>{const id=++timerId;timers.set(id,fn);return id},id=>timers.delete(id),()=>1,()=>{});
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
  // Deleting is only possible after an explicit confirmation, using simulated files.
  app.openDetails('season-1');
  const buttonAt=i=>get('episodes').children[i].children.at(-1);
  const snapshot=JSON.stringify(data.get('season-1')),deleteCount=calls.filter(c=>c.method==='DELETE').length;
  await buttonAt(0).onclick();
  assert(JSON.stringify(data.get('season-1'))===snapshot&&calls.filter(c=>c.method==='DELETE').length===deleteCount,'cancel preserves episode and file');
  allowDelete=true;failPut=true;
  await buttonAt(0).onclick();
  assert(JSON.stringify(data.get('season-1'))===snapshot&&videoFiles.has('s1e1'),'failed metadata write leaves video intact');
  failPut=false;
  // Point resume at the surviving episode; deleting the prior episode should keep that ID.
  const rec=data.get('season-1');rec.lastIndex=1;data.set(rec.id,rec);await app.refresh();app.openDetails('season-1');
  const season2Before=JSON.stringify(data.get('season-2'));
  await buttonAt(0).onclick();
  const after=data.get('season-1');
  assert(after.episodes.length===1&&after.episodes[0].id==='s1e2','only selected episode removed');
  assert(after.lastIndex===0&&after.episodes[0].position===37,'resume follows surviving episode with progress');
  assert(!videoFiles.has('s1e1')&&videoFiles.has('s1e2'),'only deleted episode video removed');
  assert(JSON.stringify(data.get('season-2'))===season2Before,'other season untouched');
  assert(get('episodes').children[0].children[0].textContent==='01','episode list renumbered');
  // Deleting final episode retains empty season, clears its resume state, and does not remove cover.
  await buttonAt(0).onclick();
  const empty=data.get('season-1');
  assert(empty.episodes.length===0&&empty.lastIndex===0&&!empty.lastWatched&&empty.poster==='poster-1','empty season retained and obsolete resume cleared');
  assert(get('detailsPlay').disabled,'empty season cannot play');
  // An episode shared by another record must not have its video file removed.
  const shared={id:'shared-record',title:'Another Series',season:11,created:4,episodes:[episode('s2e1')]};data.set(shared.id,shared);await app.refresh();app.openDetails('season-2');
  await buttonAt(0).onclick();
  assert(data.get('season-2').episodes.length===0&&videoFiles.has('s2e1'),'referenced video protected');
  // If cleanup fails, metadata stays consistent and the UI reports the leftover copy.
  app.openDetails('other-series');failDelete=true;await buttonAt(0).onclick();
  assert(data.get('other-series').episodes.length===0&&videoFiles.has('b1'),'failed cleanup leaves harmless unused video');
  assert(get('episodeDeleteStatus').textContent.includes('could not be cleaned up'),'cleanup failure reported');
  get('scanFolderBtn').onclick();assert(get('scanFolderDialog').open,'folder dialog opens');
  get('scanPath').value='/sample/media';await get('scanFolderForm').onsubmit({preventDefault(){}});
  assert(get('scanGroups').children.length===1,'scan preview lists detected season');
  assert(!get('scanImport').disabled,'successful scan enables import');
  assert(get('scanStatus').textContent.includes('1 duplicates skipped'),'duplicate count shown');
  get('scanPath').oninput();assert(get('scanImport').disabled,'editing path invalidates scan');
  await get('scanFolderForm').onsubmit({preventDefault(){}});await get('scanImport').onclick();
  assert(data.get('linked-sample').episodes[0].linked,'linked import updates library');
  assert(get('scanStatus').textContent.includes('No original videos were copied'),'import reports zero-copy');
  assert(get('scanImport').disabled,'cannot reuse consumed token');
  app.openDetails('linked-sample');assert(get('episodes').children[0].children.at(-1).textContent==='Remove','linked item has remove instead of delete');
  // Use a fresh series to exercise the complete cross-season playback path.
  get('details').close();get('scanFolderDialog').close();
  const mkSeason=(id,season,episodes)=>({id,title:'Autoplay Sample',season,created:100+season,episodes});
  const a=mkSeason('autoplay-1',1,[episode('a1',14),episode('a2',40)]);
  const b=mkSeason('autoplay-2',2,[episode('b-first',23),episode('b-second',0)]);
  const emptySeason=mkSeason('autoplay-3',3,[]);
  const later=mkSeason('autoplay-4',4,[episode('d1')]);
  [a,b,emptySeason,later].forEach(s=>data.set(s.id,copy(s)));
  await app.refresh();
  const records=app.getShows(),record=id=>records.find(s=>s.id===id);
  assert(app.episodeTarget(record('autoplay-1'),0,1).index===1,'next within season');
  assert(app.episodeTarget(record('autoplay-1'),1,1).show.id==='autoplay-2','next season target');
  assert(app.episodeTarget(record('autoplay-2'),0,-1).index===1,'previous season last episode');
  assert(app.episodeTarget(record('autoplay-2'),1,1).show.id==='autoplay-4','skip empty seasons');
  assert(app.episodeTarget(record('autoplay-4'),0,1)===null,'end of series stops, does not enter other show');
  const ambiguous=mkSeason('autoplay-2-copy',2,[episode('dup')]);
  assert(app.episodeTarget(record('autoplay-1'),1,1,[...records,ambiguous])===null,'ambiguous duplicate season is not chosen automatically');
  await app.play('autoplay-1',1);assert(get('next').textContent.includes('Next season'),'cross-season next labeled');
  v.duration=100;v.currentTime=100;v.ended=true;get('autoplay').checked=true;
  await v.onended();
  assert(get('nextName').textContent.includes('Season 2')&&get('nextName').textContent.includes('Episode 1'),'countdown previews next season episode 1');
  assert(timers.size===1,'autoplay countdown scheduled');
  await [...timers.values()][0]();
  v.ended=false;
  assert(v.src==='/api/videos/b-first','autoplay advances into next season');
  assert(data.get('autoplay-1').episodes[0].position===14&&data.get('autoplay-1').episodes[1].position===0,'other positions preserved and completed episode reset');
  assert(data.get('autoplay-2').episodes[0].position===23,'next season stored progress preserved');
  assert(data.get('autoplay-2').lastWatched>data.get('autoplay-1').lastWatched,'continue watching selects new season immediately');
  assert(get('prev').textContent==='Previous season','previous season labeled');
  // The same navigation works manually when autoplay is disabled.
  v.duration=100;v.currentTime=30;await get('prev').onclick();
  assert(v.src==='/api/videos/a2','previous crosses boundary');
  get('autoplay').checked=false;v.duration=100;v.currentTime=100;v.ended=true;await v.onended();
  assert(timers.size===0&&v.src==='/api/videos/a2','autoplay preference respected');
  await get('next').onclick();v.ended=false;
  assert(v.src==='/api/videos/b-first','manual Next season works with autoplay off');
  await app.play('autoplay-4',0);v.duration=100;v.currentTime=100;v.ended=true;get('autoplay').checked=true;await v.onended();
  assert(get('next').disabled&&timers.size===0&&get('playerStatus').textContent.includes('No next episode'),'last imported season stops');
  return 'PASS: multi-season, deletion, folder import, cross-season navigation, autoplay countdown, resume progress and autoplay preference';
}

runTests(require('node:fs').readFileSync(require('node:path').join(__dirname,'..','index.html'),'utf8')).then(console.log).catch(err=>{console.error(err);process.exitCode=1});
