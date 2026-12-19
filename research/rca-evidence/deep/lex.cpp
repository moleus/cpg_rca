// Simultaneous BM25 with competing views of the same ticket.
// Derived from apache/rank.cpp @4c10f7b. Drop package indexing and associated
// output.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <fstream>
#include <iostream>
#include <numeric>
#include <sstream>
#include <unordered_map>
#include <unordered_set>
#include <vector>
using namespace std;

using Id = unsigned;
using Scores = vector<double>;
unordered_map<string, Id> vocab;
Id intern(const string &s) {
  auto [it, _] = vocab.emplace(s, vocab.size() + 1);
  return it->second;
}
bool alpha(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }
bool upper(char c) { return c >= 'A' && c <= 'Z'; }
template <class F> void tokens(string_view s, F add) {
  for (size_t i = 0; i < s.size();) {
    if (!alpha(s[i])) {
      ++i;
      continue;
    }
    size_t j = i + 1;
    while (j < s.size() && alpha(s[j]))
      ++j;
    if (j - i >= 2 && j - i <= 80) {
      string w(s.substr(i, j - i));
      for (auto &c : w)
        if (upper(c))
          c += 'a' - 'A';
      add(w);
      size_t start = i;
      for (size_t k = i + 1; k < j; k++) {
        if (upper(s[k]) &&
            (!upper(s[k - 1]) || (k + 1 < j && !upper(s[k + 1])))) {
          if (k - start >= 2)
            add(w.substr(start - i, k - start));
          start = k;
        }
      }
      if (start != i && j - start >= 2)
        add(w.substr(start - i, j - start));
    }
    i = j;
  }
}
struct Doc {
  vector<pair<Id, int>> words;
  vector<Id> imports;
  int size = 0;
  Id fq = 0;
};
unordered_map<string, Doc> docs;
void index_docs(istream &stream) {
  string hash, type, buf;
  size_t len;
  while (stream >> hash >> type >> len) {
    assert(type == "blob");
    stream.get();
    buf.resize(len);
    stream.read(buf.data(), len);
    if (stream.get() != '\n')
      throw runtime_error("bad batch delimiter");
    Doc &doc = docs[hash];
    unordered_map<Id, int> freq;
    tokens(buf, [&](const string &w) {
      freq[intern(w)]++;
      doc.size++;
    });
    doc.words.assign(freq.begin(), freq.end());
    sort(doc.words.begin(), doc.words.end());
  }
  assert(!docs.empty());
  cerr << docs.size() << " distinct blobs\n";
}
vector<int> ranks(const Scores &s) {
  vector<int> idx;
  for (int i = 0; i < (int)s.size(); i++)
    if (s[i] > 0)
      idx.push_back(i);
  sort(idx.begin(), idx.end(), [&](int a, int b) { return s[a] > s[b]; });
  vector<int> r(s.size());
  for (int i = int(idx.size()) - 1; i >= 0; --i)
    r[idx[i]] = i + 1 < (int)idx.size() && s[idx[i]] == s[idx[i + 1]]
                    ? r[idx[i + 1]]
                    : i + 1;
  return r;
}
#include <map>

using Query = unordered_map<Id, unsigned>;
using Matrix = vector<Scores>;
void batch(const vector<const Doc *> &ds, Query &words, ostream &os,
           int modes) {
  static vector<int> df(vocab.size() + 1), mask(vocab.size() + 1);
  double avg = 0;
  for (auto [token, m] : words)
    mask[token] = m;
  for (const Doc *d : ds) {
    avg += d->size;
    for (auto [w, _] : d->words)
      if (mask[w])
        df[w]++;
  }
  const int n = ds.size();
  avg /= n;
  Matrix scores(modes, Scores(n));
  for (int i = 0; i < n; ++i) {
    auto &d = *ds[i];
    double normal = 1.2 * (.25 + .75 * d.size / avg);
    for (auto [w, tf] : d.words) {
      if (!mask[w])
        continue;
      double v = log((n + 1.) / (df[w] + .5)) * tf * 2.2 / (tf + normal);
      for (unsigned m = mask[w]; m; m &= m - 1)
        scores[__builtin_ctz(m)][i] += v;
    }
  }
  for (auto [token, m] : words)
    mask[token] = df[token] = 0;
  for (auto &col : scores) {
    auto r = ranks(col);
    os << '\t';
    for (int i = 0; i < n; ++i)
      if (r[i] && r[i] <= 30)
        os << i << ':' << r[i] << ',';
  }
  os << '\n';
}
#ifndef RCA_NO_CLI
int main(int argc, char **argv) {
  if (argc != 4)
    return 1;
  string root = string(argv[1]) + "/";
  ifstream source(root + "sources.raw", ios::binary),
      trees(root + "snapshots.tsv"), queries(argv[2]);
  ofstream out(argv[3]);
  assert(source && trees && queries && out);
  index_docs(source);
  string s, key;
  getline(queries, s);
  int modes = count(s.begin(), s.end(), '\t');
  assert(modes > 0 && modes < 31);
  out << s << '\n';
  map<string, Query> by_key;
  while (getline(queries, s)) {
    istringstream stream(s);
    getline(stream, key, '\t');
    auto &q = by_key[key];
    string part;
    for (int j = 0; j < modes; j++) {
      if (!getline(stream, part, '\t'))
        part.clear();
      tokens(part, [&](const string &t) {
        auto it = vocab.find(t);
        if (it != vocab.end())
          q[it->second] |= 1u << j;
      });
    }
  }
  vector<const Doc *> files;
  key.clear();
  int count = 0;
  while (true) {
    bool done = !getline(trees, s);
    if (done || s[0] == '@') {
      if (!files.empty()) {
        out << key;
        batch(files, by_key.at(key), out, modes);
        files.clear();
        if (++count % 100 == 0)
          cerr << count << '\n';
      }
      if (done)
        break;
      key = s.substr(1);
    } else if (by_key.count(key))
      files.push_back(&docs.at(s.substr(0, 40)));
  }
}
#endif
