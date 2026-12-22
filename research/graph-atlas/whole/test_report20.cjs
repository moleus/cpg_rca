// Exercise the offline report with data from the generated HTML, without a network or browser session.
const fs=require("fs"),vm=require("vm"),assert=require("node:assert/strict");
const html=fs.readFileSync(process.argv[2]||"whole/results/twentieth/report.html","utf-8");
const data=html.match(/<script id="data" type="application\/json">(.+?)<\/script>/s)[1];
const rows=JSON.parse(data);
assert.equal(rows.length,39);
class Element{
 constructor(){this.children=[];this.style={};this.textContent="";this.classList={toggle(){}}}
 add(x){this.children.push(x)}
 append(...el){this.children.push(...el)}
 replaceChildren(...el){this.children=el}
 get firstElementChild(){return this.children[0]}
}
const nodes={};
for(const entry of html.matchAll(/\bid="([^"]+)"/g)){nodes[entry[1]]=new Element}
nodes.data.textContent=data;
nodes.signal.value="both";nodes.limit.value="24";nodes.repo.value="";nodes.group.value=nodes.evidence.value="all";
const script=html.match(/<script>(.+?)<\/script>/s)[1];
vm.runInNewContext(script,{document:{getElementById:id=>nodes[id],createElement:()=>new Element()},Option:Element});
assert.equal(nodes.cases.children.length,39);
assert.equal(nodes.repo.children.length,16);
assert.equal(nodes.detail.children.length>=6,true);
for(const el of nodes.cases.children){
 const b=el.children[0].children[0];b.onclick();assert(nodes.detail.children[0].textContent.startsWith(b.textContent));
 for(const item of nodes.detail.children)assert(!/undefined|NaN/.test(item.textContent))
}
assert.equal(nodes.sameBars.children.length,3);
assert(nodes.sameBars.children[2].children[0].children[0].textContent.startsWith("4 / 13"));
assert.equal(nodes.logs.children.length,5);
assert.equal(nodes.frames.children.length,6);
assert(nodes.breadth.textContent.includes("94"));
assert(nodes.depths.children[0].children[0].children[0].textContent.startsWith("8 / 39"));
for(const name of ["both","log","stack_only","bracket","error"]){
 nodes.signal.value=name;nodes.signal.onchange();
 for(let cap=1;cap<=24;cap++){
  nodes.limit.value=String(cap);nodes.limit.oninput();
  assert.equal(nodes.hops.textContent,String(cap));
  assert.equal(nodes.depths.children.length,2);
  const hits=rows.reduce((s,x)=>s+x.curve[name][cap-1][0],0);
  assert(nodes.depths.children[0].children[0].children[0].textContent.startsWith(hits+" / 39"));
  assert(!/NaN|undefined/.test(nodes.breadth.textContent));
 }
}
nodes.reset.onclick();
assert.equal(nodes.signal.value,"both");
assert.equal(nodes.limit.value,"24");
nodes.group.value="panel";nodes.group.onchange();assert.equal(nodes.cases.children.length,rows.filter(r=>r.panel).length);
nodes.reset.onclick();
for(const repo of new Set(rows.map(r=>r.repo))){nodes.repo.value=repo;nodes.repo.onchange();assert.equal(nodes.cases.children.length,rows.filter(r=>r.repo==repo).length)}
nodes.reset.onclick();nodes.evidence.value="none";nodes.evidence.onchange();assert.equal(nodes.cases.children.length,17);
nodes.reset.onclick();nodes.evidence.value="single";nodes.evidence.onchange();assert.equal(nodes.cases.children.length,21);
nodes.reset.onclick();nodes.evidence.value="error";nodes.evidence.onchange();assert.equal(nodes.cases.children.length,23);
nodes.repo.value="_none";nodes.repo.onchange();assert.equal(nodes.cases.children.length,0);assert.equal(nodes.breadth.textContent,"Нет наблюдений.");
nodes.reset.onclick();assert.equal(nodes.cases.children.length,39);
console.log("checked client logic, 39 report buttons, 16 projects, 120 depth settings, filters, empty and reset");
