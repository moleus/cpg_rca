// Parallel reversible Monte Carlo on labelled, simple, directed graphs.
// The sources are immutable. Rejections are self-transitions.
#include <algorithm>
#include <cstdint>
#include <random>
#include <vector>
#include <cassert>
using std::vector;
using u8 = uint8_t;
using u64 = uint64_t;

struct Matrix {
    int w;
    vector<u64> bits;
    explicit Matrix(int n): w((n+63)/64), bits(size_t(n)*w) {}
    bool has(int a,int b) const {return (bits[size_t(a)*w+b/64]>>(b%64)) & 1;}
    void flip(int a,int b){bits[size_t(a)*w+b/64] ^= u64(1)<<(b%64);}
};

extern "C" int run(int n, int m, int nq, int draws, u64 seed, const int *arcs,
                  const u8 *anchors, u8 *distance, double *audit, int *dump) {
    if(n<=0 || m<0 || nq<1 || draws<1) return 1;
    vector<int> src(m), original(m), indeg(n), outdeg(n);
    Matrix A(n);
    for(int i=0;i<m;i++){
        int a=src[i]=arcs[2*i], b=original[i]=arcs[2*i+1];
        if(a<0 || b<0 || a>=n || b>=n || a==b || A.has(a,b)) return 2;
        A.flip(a,b);
        ++indeg[b]; ++outdeg[a];
    }
    auto score=[&](int r, const vector<int> &dst){
        // First pass finds neighbors. Only those marked 1 propagate on pass two.
        for(int q=0;q<nq;q++){
            auto row=distance+(size_t(r)*nq+q)*n;
            auto obs=anchors+size_t(q)*n;
            std::fill(row,row+n,0);
            for(int i=0;i<m;i++){
                int a=src[i], b=dst[i];
                if(obs[a]) row[b]=1;
                if(obs[b]) row[a]=1;
            }
            for(int i=0;i<m;i++){
                int a=src[i], b=dst[i];
                if(row[a]==1 && !row[b]) row[b]=2;
                if(row[b]==1 && !row[a]) row[a]=2;
            }
            for(int i=0;i<n;i++) if(obs[i]) row[i]=0;
        }
    };
    score(0, original);
    std::mt19937_64 master(seed);
    vector<int> hub=original, dst(m), in(n), out(n);
    for(int r=0;r<=draws;r++){
        std::mt19937_64 gen(master());
        std::uniform_int_distribution<int> pick(0,std::max(m-1,0));
        dst=hub;
        if(r) for(int i=0;i<m;i++) A.flip(src[i],dst[i]);
        int accepted=0;
        for(int s=0;s<2*m;s++){
            int i=pick(gen), j=pick(gen);
            int a=src[i], b=dst[i], c=src[j], d=dst[j];
            if(a==c || b==d || a==d || b==c || A.has(a,d) || A.has(c,b)) continue;
            A.flip(a,b); A.flip(c,d); A.flip(a,d); A.flip(c,b);
            std::swap(dst[i],dst[j]); ++accepted;
        }
        // Check degrees, simplicity (clearing each edge once), true set overlap.
        int same=0;
        std::fill(in.begin(),in.end(),0);
        std::fill(out.begin(),out.end(),0);
        for(int i=0;i<m;i++) same+=A.has(src[i],original[i]);
        for(int i=0;i<m;i++){
            int a=src[i], b=dst[i];
            if(a==b || !A.has(a,b)) return 3;
            A.flip(a,b);
            ++in[b]; ++out[a];
        }
        if(in!=indeg || out!=outdeg) return 4;
        audit[r*2]=accepted/double(std::max(2*m,1));
        audit[r*2+1]=same/double(std::max(m,1));
        if(!r) hub=dst;
        else {
            score(r,dst);
            if(dump) std::copy(dst.begin(),dst.end(),dump+size_t(r-1)*m);
        }
    }
    return 0;
}
