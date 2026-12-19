// Full-snapshot method retrieval. Reuse exactly the file benchmark tokenizer
// and tie policy.
#define RCA_NO_CLI
#include "lex.cpp"
#include <tuple>
struct Method {
  Id offset, base = 0, named = 0;
  vector<tuple<Id, Id, Id>> tf;
};
struct Point {
  const Method *method;
  Id file;
};
using Record = unordered_map<Id, unsigned>;
unordered_map<string, vector<Method>> methods;
map<string, Record> queries;
vector<string> titles;
void read_queries(istream &stream) {
  string line, key, s;
  getline(stream, line);
  istringstream head(line);
  getline(head, s, '\t');
  while (getline(head, s, '\t'))
    titles.push_back(s);
  assert(!titles.empty() && titles.size() < 30);
  while (getline(stream, line)) {
    istringstream fields(line);
    getline(fields, key, '\t');
    auto &q = queries[key];
    for (unsigned i = 0; i < titles.size(); i++) {
      if (!getline(fields, s, '\t'))
        s.clear();
      tokens(s, [&](const string &w) { q[intern(w)] |= 1u << i; });
    }
  }
}
void read_program(istream &in) {
  string sha, buf;
  size_t len, n;
  while (in >> sha && sha != "#") {
    in >> n >> len;
    assert(in.get() == '\n');
    buf.resize(len);
    in.read(buf.data(), len);
    assert(in.get() == '\n');
    auto &out = methods[sha];
    out.reserve(n);
    for (size_t j = 0; j < n; ++j) {
      unsigned lo, hi;
      string names;
      in >> lo >> hi;
      getline(in, names);
      assert(lo < hi && hi <= buf.size());
      if (buf[hi - 1] != '}')
        continue; // exclude abstract/interface declarations without a body
      Method m{};
      m.offset = lo;
      unordered_map<Id, pair<Id, Id>> freq;
      tokens(string_view(buf).substr(lo, hi - lo), [&](const string &w) {
        m.base++;
        auto it = vocab.find(w);
        if (it != vocab.end())
          freq[it->second].first++;
      });
      m.named = m.base;
      tokens(names, [&](const string &w) {
        m.named++;
        auto it = vocab.find(w);
        if (it != vocab.end())
          freq[it->second].second++;
      });
      for (auto &[id, p] : freq)
        m.tf.emplace_back(id, p.first, p.first + p.second);
      sort(m.tf.begin(), m.tf.end());
      out.push_back(move(m));
    }
  }
  assert(sha == "#");
  cerr << "blobs " << methods.size() << " query vocabulary " << vocab.size()
       << "\n";
}
void score(string key, const vector<Point> &ds,
           const unordered_set<Id> &anchors) {
  static vector<int> plain(vocab.size() + 1), named(plain), mask(plain);
  auto &terms = queries.at(key);
  for (auto [token, m] : terms)
    mask[token] = m;
  size_t n = ds.size(), cols = titles.size();
  assert(n);
  double a = 0, b = 0;
  for (auto &p : ds) {
    auto d = p.method;
    a += d->base;
    b += d->named;
    for (auto [w, x, y] : d->tf)
      if (mask[w]) {
        plain[w] += (x > 0);
        named[w]++;
      }
  }
  a /= n;
  b /= n;
  assert(a > 0 && b > 0);
  Matrix scores(cols + 2, Scores(n));
  for (size_t i = 0; i < n; ++i) {
    auto d = ds[i].method;
    double k1 = 1.2 * (.25 + .75 * d->base / a),
           k2 = 1.2 * (.25 + .75 * d->named / b);
    for (auto [w, x, y] : d->tf) {
      unsigned modes = mask[w];
      if (!modes)
        continue;
      if (x && (modes & 1u))
        scores[0][i] += log((n + 1.) / (plain[w] + .5)) * x * 2.2 / (x + k1);
      double v = log((n + 1.) / (named[w] + .5)) * y * 2.2 / (y + k2);
      for (; modes; modes &= modes - 1)
        scores[__builtin_ctz(modes) + 1][i] += v;
    }
    if (anchors.count(ds[i].file))
      scores.back()[i] = scores[1][i];
  }
  cout << key << '\t' << n;
  for (auto &col : scores) {
    auto r = ranks(col);
    cout << '\t';
    for (size_t i = 0; i < n; i++)
      if (r[i] && r[i] <= 30)
        cout << ds[i].file << ':' << ds[i].method->offset << ':' << r[i] << ',';
  }
  cout << '\n';
  for (auto [token, m] : terms)
    mask[token] = plain[token] = named[token] = 0;
}
int main(int argc, char **argv) {
  if (argc != 2)
    return 1;
  ios::sync_with_stdio(false);
  cin.tie(nullptr);
  ifstream q(argv[1]);
  assert(q);
  read_queries(q);
  read_program(cin);
  cout << "issue\tn\tplain";
  for (auto &title : titles)
    cout << '\t' << title;
  cout << "\twithin\n";
  size_t total = 0, n;
  string key, sha;
  while (cin >> key >> n) {
    vector<Point> ds;
    unordered_set<Id> anchors;
    for (Id i = 0; i < n; i++) {
      cin >> sha;
      if (sha[0] == '+') {
        anchors.insert(i);
        sha.erase(sha.begin());
      }
      for (const auto &item : methods.at(sha))
        ds.push_back({&item, i});
    }
    score(key, ds, anchors);
    if (++total % 100 == 0)
      cerr << "cases " << total << "\n";
  }
  assert(total == queries.size());
}
