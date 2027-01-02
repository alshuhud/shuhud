// Public page only (index.html / reader.html), run by build.py (2 Jan 2027): the reader page carries the whole
// newsroom and studio code although their markup is cut out. This keeps every function that the public page can
// reach and replaces the rest by an empty stub of the same name, so the page file is smaller and starts sooner.
// Conservative: a function counts as reachable if its name appears anywhere (code or strings) in reachable code,
// in the markup, or in any top-level statement, except the statements that only wire an element build.py removed.
// Those statements stay, wrapped in try{} so they can never stop the page. Usage: node strip_public.js < in > out
const fs=require('fs'),acorn=require('./vendor/acorn.js');
const FORCE=['openStudio','renderStudio','renderTrack','fireRun']; // entry points whose elements the public page does not have
const html=fs.readFileSync(0,'utf8');
const cm=/const __CUT=new Set\((\[.*?\])\)/.exec(html);if(!cm)throw new Error('no __CUT list');
const cut=new Set(JSON.parse(cm[1]));
let best=null;for(const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g))if(!best||m[1].length>best[1].length)best=m;
const js=best[1],jsAt=best.index+'<script>'.length,outside=html.slice(0,jsAt)+html.slice(jsAt+js.length);
const ast=acorn.parse(js,{ecmaVersion:'latest',sourceType:'script'});
const decl={},roots=[],skipped=[];
for(const n of ast.body){
  const d=n.type==='VariableDeclaration'&&n.declarations.length===1&&n.declarations[0].id.type==='Identifier'?n.declarations[0]:null;
  if(n.type==='FunctionDeclaration'){decl[n.id.name]={n,k:n.async?'afn':'fn'};continue}
  if(d&&d.init&&/^(ArrowFunctionExpression|FunctionExpression)$/.test(d.init.type)){decl[d.id.name]={n,k:'vfn',kind:n.kind};continue}
  if(d&&d.init&&/^(ObjectExpression|ArrayExpression|Literal|TemplateLiteral)$/.test(d.init.type)&&!(d.init.type==='TemplateLiteral'&&d.init.expressions.length)){decl[d.id.name]={n,k:'data',kind:n.kind};continue}
  const t=js.slice(n.start,n.end);
  const w=n.type==='ExpressionStatement'&&/^(?:\$\("#([\w-]+)"\)|document\.querySelectorAll\("#([\w-]+)[ "])/.exec(t);
  if(w&&cut.has(w[1]||w[2])){skipped.push(n);continue}
  roots.push(t);
}
const names=Object.keys(decl);
const rx=new RegExp('(?<![\\w$])('+names.map(x=>x.replace(/\$/g,'\\$')).join('|')+')(?![\\w$])','g');
const live=new Set(),q=[];
const scan=t=>{for(const m of t.matchAll(rx))if(!live.has(m[1])){live.add(m[1]);q.push(m[1])}};
roots.forEach(scan);scan(outside);
// data read by a kept wiring statement stays, so evaluating it cannot fail
for(const n of skipped)for(const m of js.slice(n.start,n.end).matchAll(rx))if(decl[m[1]]&&decl[m[1]].k==='data'&&!live.has(m[1])){live.add(m[1]);q.push(m[1])}
while(q.length){const f=q.pop();if(FORCE.includes(f))continue;const n=decl[f].n;scan(js.slice(n.start,n.end))}
const edits=[];let saved=0;
for(const nm of names){
  if(live.has(nm)&&!FORCE.includes(nm))continue;
  const {n,k,kind}=decl[nm];
  const stub=k==='fn'?`function ${nm}(){}`:k==='afn'?`async function ${nm}(){}`:k==='vfn'?`${kind} ${nm}=()=>{};`:`${kind} ${nm}=null;`;
  edits.push([n.start,n.end,stub]);saved+=n.end-n.start-stub.length;
}
for(const n of skipped)edits.push([n.start,n.end,'try{'+js.slice(n.start,n.end)+'}catch(e){}']);
edits.sort((a,b)=>b[0]-a[0]);
let out=js;for(const [s,e,r] of edits)out=out.slice(0,s)+r+out.slice(e);
acorn.parse(out,{ecmaVersion:'latest',sourceType:'script'}); // must still be valid
process.stdout.write(html.slice(0,jsAt)+out+html.slice(jsAt+js.length));
process.stderr.write(`strip_public: ${edits.length-skipped.length} stubs, ${skipped.length} wrapped, -${Math.round(saved/1024)} KB\n`);
