// Standalone synthetic graph experiment. No project input or external library.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <malloc.h>
#include <memory>
#include <numeric>
#include <random>
#include <span>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;
using Id = uint32_t;
using Bits = uint64_t;
using Clock = chrono::steady_clock;
constexpr Id Q=160, K=10, DEPTH=8, WIDTH=8, LIMIT=1024, SCANS=4096, REPS=5;
constexpr Id NONE=numeric_limits<Id>::max();
struct Query { Bits signature; Id source; Id pad=0; };
struct Edge { Id src, dst; };
struct Item {
    int distance;
    Id id;
    auto operator<=>(const Item&) const = default;
};
static_assert(sizeof(Edge)==8 && sizeof(Query)==16 && sizeof(Item)==8);

void require(bool ok) {
    if (!ok) throw runtime_error("invariant or I/O failure");
}
long long elapsed(Clock::time_point start) {
    return chrono::duration_cast<chrono::nanoseconds>(Clock::now()-start).count();
}
template<class T>
vector<T> load(const string& path) {
    ifstream in(path, ios::binary | ios::ate);
    auto bytes=in.tellg();
    require(bytes>0 && bytes%sizeof(T)==0);
    vector<T> data(bytes/sizeof(T));
    in.seekg(0);
    require(bool(in.read(reinterpret_cast<char*>(data.data()),bytes)));
    return data;
}
template<class T>
void save(ofstream& out, const vector<T>& data) {
    out.write(reinterpret_cast<const char*>(data.data()),data.size()*sizeof(T));
    require(bool(out));
}
long rss(const string& key) {
    ifstream in("/proc/self/status");
    string s;
    while(in >> s) {
        if(s==key+":") { long kib; in>>kib; return kib; }
        getline(in,s);
    }
    throw runtime_error("Linux /proc required");
}

struct RNG {
    mt19937_64 gen;
    Id pick(Id n) { require(n!=0); return gen()%n; }
    template<class T> void shuffleRows(vector<T>& a) {
        for(Id j=a.size(); j>1; --j) swap(a[j-1],a[pick(j)]);
    }
    Bits noisy(Bits base, Id flips) {
        Bits mask=0;
        while(Id(popcount(mask))<flips) mask|=Bits(1)<<pick(64);
        return base^mask;
    }
};

// A topic describes an entire call path, property node and unrelated peers.
// All eight steps get identical treatment. Target selection happens separately.
void prepare(Id n, const string& shape, Id seed) {
    const Id groups=shape=="islands"?32:1;
    require(shape=="islands" || shape=="sparse" || shape=="dense");
    require(n>=100000 && n<=1000000 && n%groups==0);
    const Id block=n/groups;
    RNG rng{mt19937_64(seed)}, graph{mt19937_64(seed+10000)};
    vector<Bits> features(n);
    for(auto& f:features) f=rng.gen();
    vector<Id> pool(n), used(groups);
    iota(pool.begin(),pool.end(),0);
    for(Id g=0;g<groups;g++)
        for(Id j=block;j>1;--j) swap(pool[g*block+j-1],pool[g*block+rng.pick(j)]);
    auto take=[&](Id g) {require(used[g]<block); return pool[g*block+used[g]++];};
    vector<Query> queries;
    vector<Id> call(n,NONE), prop(n,NONE), propGroup(n,NONE);
    vector<array<Id,8>> paths(Q);
    for(Id i=0;i<Q;++i) {
        const Id g=i%groups;
        const bool unreachable=groups>1 && i%5==4;
        const Id h=unreachable?(g+1)%groups:g;
        const Bits topic=rng.gen();
        auto member=[&](Id part) {
            Id u=take(part);
            features[u]=rng.noisy(topic,6+rng.pick(7));
            return u;
        };
        Id root=member(g), property=member(h);
        queries.push_back({rng.noisy(topic,4),root});
        for(Id& v:paths[i]) v=member(h);
        for(Id j=0;j<10;j++) member(h);
        if(!unreachable) {
            call[root]=paths[i][0];
            prop[root]=property;
        }
        Id prev=paths[i][0];
        for(Id j=1;j<8;j++) {
            call[prev]=paths[i][j];
            prev=paths[i][j];
        }
        propGroup[property]=i;
    }
    ofstream featureFile("features",ios::binary), queryFile("queries",ios::binary);
    save(featureFile,features);
    save(queryFile,queries);
    ofstream calls("calls",ios::binary), full("full",ios::binary);
    vector<Id> row;
    vector<Edge> callEdges,allEdges;
    vector<Id> indegree(n), outdegree(n), fullIn(n), fullOut(n);
    constexpr Id TYPE=1u<<31;
    for(Id u=0;u<n;++u) {
        Id base=u/block*block;
        auto local=[&](Id count){return base+graph.pick(count);};
        // A directed ring guarantees connectedness inside each partition.
        row.clear();
        row.push_back(base+(u-base+1)%block);
        // Long right tail of fan-out, plus concentration of fan-in on hubs.
        Id p=graph.pick(1000);
        Id extra=p==0?512:(p<11?64:0);
        Id fanout=(shape=="dense"?20+graph.pick(21):1+graph.pick(3))+extra;
        for(Id j=0;j<fanout;++j)
            row.push_back(local(graph.pick(5)?block:block/100));
        if(call[u]!=NONE) row.push_back(call[u]);
        // Property hubs shared by many call sites, with return links to readers.
        row.push_back(TYPE|local(block/64));
        if(u-base<block/64)
            for(Id j=0;j<64;j++) row.push_back(TYPE|local(block));
        if(prop[u]!=NONE) row.push_back(TYPE|prop[u]);
        if(propGroup[u]!=NONE)
            for(Id v:paths[propGroup[u]]) row.push_back(TYPE|v);
        graph.shuffleRows(row);
        callEdges.clear(); allEdges.clear();
        for(Id value:row) {
            Id v=value&~TYPE;
            require(u/block==v/block);
            allEdges.push_back({u,v});
            fullOut[u]++; fullIn[v]++;
            if(!(value&TYPE)) {
                callEdges.push_back({u,v});
                outdegree[u]++; indegree[v]++;
            }
        }
        save(calls,callEdges); save(full,allEdges);
    }
    auto stats=[](vector<Id>& v) {
        sort(v.begin(),v.end());
        cout<<','<<v[v.size()/2]<<','<<v[v.size()*99/100-1]<<','<<v.back();
    };
    stats(outdegree); stats(indegree); stats(fullOut); stats(fullIn);
    cout<<'\n';
    ofstream labels("labels");
    for(Id i=0;i<Q;++i) {
        Id depth=2*(1+i%4);
        labels<<i<<','<<depth<<','<<(groups>1 && i%5==4)<<','<<paths[i][depth-1]<<'\n';
    }
    require(bool(labels));
}

void printIds(span<const Item> ids) {
    for(size_t j=0;j<ids.size();++j) cout<<(j?" ":"")<<ids[j].id;
}

// Exhaustive Hamming kNN. No graph or targets are loaded in this process.
void oracle() {
    const auto features=load<Bits>("features");
    const auto queries=load<Query>("queries");
    for(Id i=0;i<queries.size();i++) {
        Query q=queries[i];
        array<Item,K> best;
        best.fill({65,NONE});
        auto t=Clock::now();
        for(Id u=0;u<features.size();u++) {
            Item x{popcount(features[u]^q.signature),u};
            if(u==q.source || x>=best.back()) continue;
            auto pos=lower_bound(best.begin(),best.end(),x);
            move_backward(pos,best.end()-1,best.end());
            *pos=x;
        }
        auto duration=elapsed(t);
        cout<<i<<','<<duration<<',';
        printIds(best);
        cout<<'\n';
    }
}

using Row=span<const Id>;
struct Adjacency {
    vector<vector<Id>> rows;
    Adjacency(Id n,const vector<Edge>& edges):rows(n) {
        size_t pos=0;
        for(Id u=0;u<n;u++) {
            size_t start=pos;
            while(pos<edges.size() && edges[pos].src==u) ++pos;
            rows[u].reserve(pos-start);
            for(size_t j=start;j<pos;++j) rows[u].push_back(edges[j].dst);
        }
        require(pos==edges.size());
    }
    Row operator[](Id u) const {return rows[u];}
    size_t bytes() const {
        size_t x=sizeof(*this)+rows.capacity()*sizeof(vector<Id>);
        for(auto& row:rows) x+=row.capacity()*sizeof(Id);
        return x;
    }
};
struct CSR {
    vector<Id> offsets,adj;
    CSR(Id n,const vector<Edge>& edges):offsets(n+1) {
        require(edges.size()<NONE);
        adj.reserve(edges.size());
        for(Id u=0;u<n;u++) {
            offsets[u]=adj.size();
            while(adj.size()<edges.size() && edges[adj.size()].src==u)
                adj.push_back(edges[adj.size()].dst);
        }
        require(adj.size()==edges.size());
        offsets[n]=adj.size();
    }
    Row operator[](Id u) const {
        return Row(adj).subspan(offsets[u],offsets[u+1]-offsets[u]);
    }
    size_t bytes() const {
        return sizeof(*this)+sizeof(Id)*(adj.capacity()+offsets.capacity());
    }
};

struct Work {
    array<Id,4096> seen;
    array<Item,LIMIT> items;
    array<Item,K> top;
    Id count,scans,returned;
    bool insert(Id u) {
        Id j=(u*2654435761u)>>20;
        while(seen[j]!=NONE && seen[j]!=u) j=(j+1)&4095u;
        if(seen[j]==u) return false;
        seen[j]=u;
        return true;
    }
};
struct BeamWork:Work {array<Item,WIDTH> frontier;};

template<class Graph, class Scratch>
void searchGraph(const Graph& graph, const vector<Bits>& f, Query q, Scratch& w) {
    constexpr bool beam=is_same_v<Scratch,BeamWork>;
    w.seen.fill(NONE);
    w.insert(q.source);
    w.count=w.scans=0;
    Id start=0, size=1;
    for(Id depth=0;depth<DEPTH && size;depth++) {
        Id before=w.count;
        for(Id i=0;i<size;++i) {
            Id u=q.source;
            if(depth>0) {
                if constexpr(beam) u=w.frontier[i].id;
                else u=w.items[start+i].id;
            }
            for(Id v:graph[u]) {
                ++w.scans;
                if(w.insert(v)) w.items[w.count++]={popcount(f[v]^q.signature),v};
                if(w.count==LIMIT || w.scans==SCANS) break;
            }
            if(w.count==LIMIT || w.scans==SCANS) break;
        }
        if(w.count==LIMIT || w.scans==SCANS || depth+1==DEPTH) break;
        start=before;
        size=w.count-start;
        if constexpr(beam) {
            size=partial_sort_copy(w.items.begin()+start,w.items.begin()+w.count,
                                   w.frontier.begin(),w.frontier.end())-w.frontier.begin();
        }
    }
    w.returned=partial_sort_copy(w.items.begin(),w.items.begin()+w.count,
                                 w.top.begin(),w.top.end())-w.top.begin();
}

// Keep the complete ordered prediction for repeatability checks, outside timers.
struct Answer {
    Id scans=0;
    vector<Item> top,visited;
    long long cold=0;
    array<long long,REPS> timings{};
    void check(const Work& w) {
        require(scans==w.scans && top.size()==w.returned && visited.size()==w.count);
        require(equal(top.begin(),top.end(),w.top.begin()) &&
                equal(visited.begin(),visited.end(),w.items.begin()));
    }
    void capture(const Work& w) {
        scans=w.scans;
        top.assign(w.top.begin(),w.top.begin()+w.returned);
        visited.assign(w.items.begin(),w.items.begin()+w.count);
    }
};

template<class Graph, class Scratch>
void bench(const string& view) {
    auto features=load<Bits>("features");
    auto queries=load<Query>("queries");
    auto input=load<Edge>(view);
    require(queries.size()==Q);
    long before=rss("VmRSS");
    auto t=Clock::now();
    Graph graph(features.size(),input);
    auto build=elapsed(t);
    long peak=rss("VmHWM");
    vector<Edge>().swap(input);
    malloc_trim(0);
    long resident=rss("VmRSS");
    auto work=unique_ptr<Scratch>(new Scratch);
    vector<Answer> predictions(Q);
    for(Id pass=0;pass<=REPS;pass++) {
        for(Id j=0;j<Q;++j) {
            Id i=(j+pass*37)%Q;
            auto& a=predictions[i];
            auto begin=Clock::now();
            searchGraph(graph,features,queries[i],*work);
            auto duration=elapsed(begin);
            if(!pass) {
                if(!j) a.cold=duration;
                a.capture(*work);
            } else {
                a.check(*work);
                a.timings[pass-1]=duration;
            }
        }
    }
    auto queryRss=rss("VmRSS");
    // Confirm each neighbor was retained in original order after timing.
    auto check=load<Edge>(view);
    size_t pos=0;
    for(Id u=0;u<features.size();u++)
        for(Id v:graph[u]) {
            require(pos<check.size() && check[pos].src==u && check[pos].dst==v);
            pos++;
        }
    require(pos==check.size());
    cout<<build<<','<<before<<','<<peak<<','<<resident<<','<<queryRss
        <<','<<graph.bytes()<<','<<sizeof(Scratch)<<'\n';
    for(Id i=0;i<Q;i++) {
        auto& a=predictions[i];
        cout<<i<<','<<a.scans<<','<<a.visited.size()<<','<<a.cold;
        for(auto dt:a.timings) cout<<','<<dt;
        cout<<',';
        printIds(a.top);
        cout<<',';
        printIds(a.visited);
        cout<<'\n';
    }
}
#ifndef UNIT_TEST
int main(int argc,char** argv) {
    ios::sync_with_stdio(false);
    require(argc>=2);
    string mode=argv[1];
    if(mode=="prepare" && argc==5) prepare(stoul(argv[2]),argv[3],stoul(argv[4]));
    else if(mode=="oracle" && argc==2) oracle();
    else if(mode=="bench" && argc==5) {
        string view=argv[2],layout=argv[3],policy=argv[4];
        require(view=="calls" || view=="full");
        require(layout=="csr" || layout=="adj");
        require(policy=="bfs" || policy=="beam");
        if(layout=="csr") {
            if(policy=="bfs") bench<CSR,Work>(view);
            else bench<CSR,BeamWork>(view);
        } else {
            if(policy=="bfs") bench<Adjacency,Work>(view);
            else bench<Adjacency,BeamWork>(view);
        }
    } else throw runtime_error("bad arguments");
}
#endif
