// Test the offline comparison UI with its embedded production rows.
const {strict:assert}=require("node:assert"),fs=require("fs"),vm=require("vm");
const html=fs.readFileSync("whole/results/series39.html","utf8");
const store={};
class Item{
 constructor(){this.children=[];this.style={};this.textContent="";this.value=""}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(...nodes){this.children=nodes}
 setAttribute(k,v){this[k]=v}
}
for(const [,id] of html.matchAll(/\bid="([^"]+)"/g)){assert(!store[id]);store[id]=new Item()}
store.data.textContent=html.match(/<script id="data" type="application\/json">(.+?)<\/script>/s)[1];
const code=html.match(/<script>(.+?)<\/script>/s)[1];
vm.runInNewContext(code,{document:{getElementById:id=>store[id],createElement:()=>new Item()}});
const set=(id,v)=>{store[id].value=v;store[id].oninput()};
const n=count=>assert.equal(store.rows.children.length,count);
const result=pattern=>assert.match(store.totals.textContent,pattern);
n(30);result(/18 → 25 из 30.*0,756 → 0,900/);
set("filter","change");n(7);set("filter","different");n(9);
set("left","proto_logs");n(0);set("group","no_frame");n(0);result(/22 → 22 из 30/);
set("left","logs");result(/5 → 22 из 30/);
store.new.onclick();n(39);result(/13 → 9 из 39/);
set("filter","loss");n(4);set("filter","all");set("group","separate");n(28);
set("group","primary");n(3);result(/1 → 1 из 3/);
set("group","added");n(12);set("group","both");n(7);set("group","none");n(17);
set("group","all");set("right","type_registered");set("filter","gain");n(1);
assert.equal(store.rows.children[0].children[0].textContent,"SUBMARINE-444");
store.past.onclick();n(228);result(/75 → 58 из 228/);
set("group","hard");n(145);set("group","disjoint");n(101);
set("group","all");set("left","distant");set("right","difficult");set("filter","change");n(3);
set("query","lens-703");n(1);set("query","no-such-report");n(0);result(/Нет подходящих/);
console.log("checked 30 paired runs, 39 reports and 228 historical cases, filters and target ranks");
