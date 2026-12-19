// Pre-fix method retrieval. A snapshot only activates its own blobs.
// Never read the diff or Jira summary. Use the existing BM25 tokenizer and
// worst ties.
#define RCA_NO_CLI
#include "../deep/lex.cpp"
#include <array>
#include <map>
#include <set>
#include <tuple>
using namespace std;
#ifdef INTAKE
constexpr int K = 12;
#else
constexpr int K = 5;
#endif
using Key = unsigned long long;
struct Call {
  int sig, line;
};
struct Def {
  int sig, name, off, start, end, len;
  vector<pair<int, int>> tf;
  vector<Call> calls;
};
struct Blob {
  vector<Def> methods;
};
unordered_map<string, Blob> blobs;
unordered_map<string, int> symbols;
int sid(const string &s) {
  return symbols.emplace(s, symbols.size() + 1).first->second;
}
int sym(const string &name) { return sid("." + name); }
int signature(const string &o, const string &m, int a) {
  return o == "-" || m == "-" ? 0 : sid(o + "#" + m + "#" + to_string(a));
}
unordered_map<string, map<int, unsigned>> query;
void requests(string path) {
  ifstream f(path);
  string line;
  getline(f, line);
  while (getline(f, line)) {
    istringstream row(line);
    string k, s;
    getline(row, k, '\t');
    auto &q = query[k];
    for (int j = 0; j < K; ++j) {
      if (!getline(row, s, '\t'))
        s.clear();
      tokens(s, [&](const string &w) { q[intern(w)] |= 1u << j; });
    }
  }
}
void parse() {
  string sha, buf, o, m;
  while (cin >> sha && sha != "#") {
    int size, ds, nc;
    cin >> size >> ds >> nc;
    assert(cin.get() == '\n');
    buf.resize(size);
    cin.read(buf.data(), size);
    assert(cin.get() == '\n');
    auto &members = blobs[sha].methods;
    vector<int> offsets(ds, -1);
    for (int j = 0; j < ds; j++) {
      int a, start, end, lo, hi;
      cin >> o >> m >> a >> start >> end >> lo >> hi;
      assert(lo < hi && hi <= size);
      if (buf[hi - 1] != '}')
        continue;
      offsets[j] = members.size();
      Def d{signature(o, m, a), sym(m), lo, start, end, 0, {}, {}};
      unordered_map<int, int> tf;
      auto add = [&](const string &w) {
        d.len++;
        auto it = vocab.find(w);
        if (it != vocab.end())
          tf[it->second]++;
      };
      tokens(string_view(buf).substr(lo, hi - lo), add);
      tokens(o, add);
      tokens(m, add);
      d.tf.assign(tf.begin(), tf.end());
      sort(d.tf.begin(), d.tf.end());
      members.push_back(move(d));
    }
    for (int j = 0; j < nc; ++j) {
      int mid, line, arity;
      cin >> mid >> line >> o >> m >> arity;
      assert(mid >= 0 && mid < ds);
      if (offsets[mid] < 0 || o == "-")
        continue;
      members[offsets[mid]].calls.push_back({signature(o, m, arity), line});
    }
  }
  cerr << blobs.size() << " blobs " << symbols.size() << " symbols\n";
}
struct Row {
  const Def *d;
  int file, frame = 0, frameLine = 0, site = 0, floc = 0, sloc = 0,
            frameFile = 0, siteFile = 0;
  int fromStack = 0, toStack = 0, edgeLine = 0, fromSite = 0, toSite = 0,
      atSite = 0, second = 0, degree = 0;
  array<int, K> r{};
};
vector<int> dest, df, mask;
vector<Row> rows;
vector<int> top(const Scores &v, int limit) {
  vector<int> a;
  for (int i = 0; i < int(v.size()); ++i)
    if (v[i] > 0)
      a.push_back(i);
  auto cmp = [&](int i, int j) { return v[i] > v[j]; };
  if (int(a.size()) > limit) {
    nth_element(a.begin(), a.begin() + limit, a.end(), cmp);
    double trash = v[a[limit]];
    a.resize(limit);
    a.erase(remove_if(a.begin(), a.end(), [&](int i) { return v[i] == trash; }),
            a.end());
  }
  sort(a.begin(), a.end(), cmp);
  return a;
}
#ifdef BROAD
#include "wide.hpp"
#endif
void score(string k, int num, int frames, int sites) {
  rows.clear();
  vector<int> begin;
  unordered_map<string, vector<int>> files;
  double avg = 0;
  auto &q = query.at(k);
  for (auto [id, bits] : q) {
    mask[id] = bits;
    df[id] = 0;
  }
  for (int fi = 0; fi < num; ++fi) {
    string sha, file;
    cin >> sha >> file;
    files[file].push_back(fi);
    begin.push_back(rows.size());
    for (const auto &m : blobs.at(sha).methods) {
      if (m.sig) {
        auto &x = dest[m.sig];
        x = x == -1 ? int(rows.size()) : -2;
      }
      rows.push_back({&m, fi});
      avg += m.len;
      for (auto [w, t] : m.tf)
        if (mask[w])
          df[w]++;
    }
  }
  int n = rows.size();
  begin.push_back(n);
  assert(n > 0);
  avg /= n;
  int parsed = 0, loc = 0, foundSite = 0;
  vector<vector<int>> locations(n);
  vector<int> fbase(num, 0), sbase(num, 0);
  for (int j = 1; j <= frames; ++j) {
    string file, method;
    int line;
    cin >> file >> method >> line;
    auto it = files.find(file);
    if (it == files.end())
      continue;
    int name = sym(method);
    bool found = false, onLine = false;
    for (int f : it->second) {
      if (!fbase[f])
        fbase[f] = j;
      for (int i = begin[f]; i < begin[f + 1]; i++) {
        auto &r = rows[i];
        if (name != r.d->name)
          continue;
        found = true;
        if (!r.frame)
          r.frame = j;
        if (r.d->start <= line && r.d->end >= line) {
          r.frameLine = 1;
          locations[i].push_back(line);
          onLine = true;
        }
      }
    }
    parsed += found;
    loc += onLine;
  }
  for (int j = 0; j < sites; ++j) {
    int file, off, line;
    cin >> file >> off >> line;
    assert(file >= 0 && file < num);
    sbase[file] = 1;
    for (int i = begin[file]; i < begin[file + 1]; i++)
      if (rows[i].d->off == off) {
        rows[i].site = 1;
        locations[i].push_back(line);
        foundSite++;
        break;
      }
  }
  vector<int> layer(n);
  for (int i = 0; i < n; ++i) {
    auto &r = rows[i];
    r.frameFile = fbase[r.file];
    r.siteFile = sbase[r.file];
    if (r.frame || r.site)
      layer[i] = 1;
  }
  int edges = 0;
  for (int i = 0; i < n; ++i) {
    auto &r = rows[i];
    for (auto [sig, line] : r.d->calls) {
      int j = dest[sig];
      if (j < 0 || j == i)
        continue;
      auto &t = rows[j];
      edges++;
      r.degree++;
      if (r.frame) {
        t.fromStack++;
        for (int ll : locations[i])
          if (abs(ll - line) <= 1)
            t.edgeLine++;
      }
      if (t.frame)
        r.toStack++;
      if (r.site) {
        t.fromSite++;
        for (int ll : locations[i])
          if (line <= ll && ll - line <= 5)
            t.atSite++;
      }
      if (t.site)
        r.toSite++;
      if (layer[i] == 1 && !layer[j])
        layer[j] = 2;
      if (layer[j] == 1 && !layer[i])
        layer[i] = 2;
    }
  }
  for (int i = 0; i < n; ++i) {
    auto &r = rows[i];
    for (auto [sig, line] : r.d->calls) {
      int j = dest[sig];
      if (j < 0 || j == i)
        continue;
      if (layer[i] == 2 && !layer[j])
        rows[j].second++;
      if (layer[j] == 2 && !layer[i])
        r.second++;
    }
  }
  array<Scores, K> scores;
  for (auto &v : scores)
    v.resize(n);
  for (int i = 0; i < n; i++) {
    auto &r = rows[i];
    double norm = 1.2 * (.25 + .75 * r.d->len / avg);
    for (auto [w, t] : r.d->tf)
      if (mask[w]) {
        double v = log((n + 1.) / (df[w] + .5)) * t * 2.2 / (t + norm);
        for (unsigned b = mask[w]; b; b &= b - 1)
          scores[__builtin_ctz(b)][i] += v;
      }
  }
#ifdef BROAD
  broad(k, num, scores);
  for (auto [id, bits] : q)
    mask[id] = 0;
  return;
#endif
  vector<int> kept(n);
  for (int c = 0; c < K; c++) {
    auto a = top(scores[c], c == 1 ? 350 : 150);
    int rk = a.size();
    for (int h = int(a.size()) - 1; h >= 0; --h) {
      if (h + 1 < int(a.size()) && scores[c][a[h]] != scores[c][a[h + 1]])
        rk = h + 1;
      rows[a[h]].r[c] = rk;
      kept[a[h]] = 1;
    }
  }
  Scores local(n), hops(n);
  int near = 0;
  for (int i = 0; i < n; i++) {
    auto &r = rows[i];
    if (r.site || r.frame || layer[i] == 2) {
      kept[i] = 1;
      near += layer[i] == 2;
    }
    if (r.siteFile || r.frameFile)
      local[i] = scores[1][i];
    if (r.second)
      hops[i] = scores[1][i] * (1 + .1 * log(1 + r.second));
  }
  for (int i : top(local, 120))
    kept[i] = 1;
  for (int i : top(hops, 120))
    kept[i] = 1;
  cout << "@ " << k << ' ' << n << ' ' << frames << ' ' << parsed << ' ' << loc
       << ' ' << sites << ' ' << foundSite << ' ' << edges << ' ' << near << ' '
       << count(kept.begin(), kept.end(), 1) << '\n';
  for (int i = 0; i < n; ++i) {
    auto &r = rows[i];
    dest[r.d->sig] = -1;
    if (!kept[i])
      continue;
    cout << r.file << ' ' << r.d->off;
    for (int x : r.r)
      cout << ' ' << x;
    for (auto &v : scores)
      cout << ' ' << int(round(v[i] * 100));
    cout << ' ' << r.d->len << ' ' << r.d->end - r.d->start + 1 << ' '
         << r.frame << ' ' << r.frameLine << ' ' << r.site << ' ' << r.frameFile
         << ' ' << r.siteFile << ' ' << r.fromStack << ' ' << r.toStack << ' '
         << r.edgeLine << ' ' << r.fromSite << ' ' << r.toSite << ' '
         << r.atSite << ' ' << r.second << ' ' << r.degree << '\n';
  }
  for (auto [id, bits] : q)
    mask[id] = 0;
}
int main(int argc, char **argv) {
  assert(argc == 2);
  ios::sync_with_stdio(false);
  cin.tie(nullptr);
  requests(argv[1]);
  parse();
  dest.assign(symbols.size() + 2, -1);
  mask.resize(vocab.size() + 2);
  df.resize(mask.size());
  string key;
  int n, f, s, t = 0;
  while (cin >> key >> n >> f >> s) {
    score(key, n, f, s);
    if (++t % 100 == 0)
      cerr << key << " " << t << '\n';
  }
  assert(t == int(query.size()));
}
