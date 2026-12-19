// C++17. No patch, target path or fix metadata is available to the scoring
// functions.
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
ofstream expansion("expansion.txt");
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
    // Only explicit, single-type imports, resolved to a package + file stem at
    // scoring time.
    for (size_t start = 0, end; start < buf.size(); start = end + 1) {
      end = buf.find('\n', start);
      if (end == string::npos)
        end = buf.size();
      string_view line(buf.data() + start, end - start);
      auto pos = line.find_first_not_of(" \t");
      if (pos == line.npos)
        continue;
      line.remove_prefix(pos);
      bool pkg = line.substr(0, 8) == "package ";
      if (!pkg && line.substr(0, 7) != "import ")
        continue;
      auto semi = line.find(';');
      if (semi == line.npos)
        continue;
      string name(line.substr(pkg ? 8 : 7, semi - (pkg ? 8 : 7)));
      if (name.empty() || name.find_first_of("* \t") != name.npos)
        continue;
      if (pkg)
        doc.fq = intern("P:" + name);
      else
        doc.imports.push_back(intern("T:" + name));
    }
  }
  assert(!docs.empty());
  cerr << docs.size() << " distinct blobs\n";
}
struct File {
  string path, name;
  const Doc *doc;
  Id directory, cls, nameWord;
  vector<Id> parts;
};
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
void score(string issue, const vector<File> &files, string input, bool encode,
           ostream &saved, ostream &out) {
  int n = files.size();
  unordered_map<string, int> names;
  unordered_set<Id> q;
  vector<int> explicit_name(n);
  if (encode) {
    istringstream words(input);
    string w;
    while (words >> w) {
      names[w]++;
      tokens(w, [&](const string &t) {
        auto it = vocab.find(t);
        if (it != vocab.end())
          q.insert(it->second);
      });
    }
    for (int i = 0; i < n; ++i)
      explicit_name[i] = names.count(files[i].name);
  } else {
    istringstream in(input);
    int id;
    while (in >> id)
      if (id < 0)
        explicit_name.at(-id - 1) = 1;
      else if (id > 0)
        q.insert(id);
  }
  // Sparse query indices refer only to source vocabulary present in this
  // snapshot.
  static vector<int> df;
  df.resize(vocab.size() + 1);
  for (Id w : q)
    df.at(w) = 1;
  double avg = 0;
  unordered_map<Id, int> types;
  for (int i = 0; i < n; i++) {
    const auto &f = files[i];
    avg += f.doc->size;
    if (f.cls) {
      auto [it, fresh] = types.emplace(f.cls, i);
      if (!fresh)
        it->second = -1;
    }
    for (auto [w, _] : f.doc->words)
      if (df[w])
        ++df[w];
  }
  avg /= n;
  if (encode) {
    saved << issue << '\t' << '0';
    vector<Id> ids(q.begin(), q.end());
    sort(ids.begin(), ids.end());
    for (Id w : ids)
      if (df[w] > 1)
        saved << ' ' << w;
    for (int i = 0; i < n; i++)
      if (explicit_name[i])
        saved << ' ' << (-1 - i);
    saved << '\n';
  }
  Scores bm(n), path(n);
  for (int i = 0; i < n; ++i) {
    auto &f = files[i];
    auto &d = *f.doc;
    double normal = 1.2 * (.25 + .75 * d.size / avg);
    for (auto [w, tf] : d.words)
      if (df[w] > 1)
        bm[i] += log((n + 1.) / (df[w] - .5)) * tf * 2.2 / (tf + normal);
    path[i] = explicit_name[i] * 1000;
    for (auto w : f.parts)
      if (df[w] > 1)
        path[i] += log((n + 1.) / (df[w] - .5)) / sqrt(f.parts.size());
  }
  for (Id w : q)
    df[w] = 0;
  auto base = ranks(bm);
  vector<int> seeds;
  for (int i = 0; i < n; i++)
    if (base[i] > 0 && base[i] <= 5)
      seeds.push_back(i);
  Scores dir(n), mentions(n), forward(n), reverse(n);
  unordered_map<Id, double> by_word, by_dir;
  for (int i : seeds) {
    double weight = 1. / base[i];
    by_dir[files[i].directory] += weight;
    for (auto [w, tf] : files[i].doc->words)
      if (w != files[i].nameWord)
        by_word[w] += weight;
    for (auto id : files[i].doc->imports) {
      auto it = types.find(id);
      if (it != types.end() && it->second >= 0)
        forward[it->second] += weight;
    }
  }
  for (int i = 0; i < n; ++i) {
    auto &f = files[i];
    dir[i] = by_dir[f.directory];
    auto it = by_word.find(f.nameWord);
    if (it != by_word.end())
      mentions[i] = it->second;
    for (auto id : f.doc->imports) {
      auto j = types.find(id);
      if (j != types.end() && j->second >= 0 && base[j->second] > 0 &&
          base[j->second] <= 5)
        reverse[i] += 1. / base[j->second];
    }
  }
  Scores edges(n), control(n);
  for (int i = 0; i < n; i++)
    edges[i] = forward[i] + reverse[i];
  for (int i = 0; i < n; i++)
    control[i] = edges[(i + n / 2) % n];
  vector<vector<int>> methods{ranks(path), base};
  // Keep top five seeds. Reorder only the remaining files with positive BM25.
  for (auto *extra : {&dir, &mentions, &forward, &reverse, &edges, &control}) {
    Scores rescored(n);
    for (int i = 0; i < n; i++)
      if (base[i])
        rescored[i] = bm[i] * (1 + .5 * (*extra)[i]);
    for (int i : seeds)
      rescored[i] = bm[i] * 10;
    methods.push_back(ranks(rescored));
  }
  // Same additional budget: at most ten other files after the first thirty.
  expansion << "@" << issue << ' ' << n << '\n';
  vector<vector<int>> additional;
  Scores zero(n);
  for (auto *support :
       {&zero, &dir, &mentions, &forward, &reverse, &edges, &control}) {
    Scores v(n);
    const double scale = *max_element(bm.begin(), bm.end()) + 1.;
    for (int i = 0; i < n; ++i)
      if (!base[i] || base[i] > 30) {
        // Evidence is a sum of reciprocal ranks 1..5, so gaps are multiples of
        // 1/60.
        v[i] = round(60 * (*support)[i]) * scale + bm[i];
      }
    additional.push_back(ranks(v));
  }
  for (int i = 0; i < n; ++i) {
    if (base[i] && base[i] <= 30)
      continue;
    bool keep = edges[i] > 0;
    for (const auto &r : additional)
      keep |= r[i] > 0 && r[i] <= 10;
    if (!keep)
      continue;
    expansion << i << ' ' << (edges[i] > 0);
    for (const auto &r : additional)
      expansion << ' ' << (r[i] <= 10 ? r[i] : 0);
    expansion << '\n';
  }
  out << "@" << issue << ' ' << n << '\n';
  for (int i = 0; i < n; i++) {
    bool keep = explicit_name[i];
    for (auto &method : methods)
      keep |= method[i] > 0 && method[i] <= 30;
    if (!keep)
      continue;
    out << i << ' ' << explicit_name[i];
    for (auto &method : methods)
      out << ' ' << (method[i] <= 30 ? method[i] : 0);
    out << '\n';
  }
}
int main(int argc, char **argv) {
  if (argc != 3) {
    cerr << "rank ROOT encode|replay\n";
    return 1;
  }
  if (string(argv[2]) != "encode" && string(argv[2]) != "replay")
    return 1;
  string root = string(argv[1]) + "/";
  bool encode = string(argv[2]) == "encode";
  ifstream source(root + "sources.raw", ios::binary),
      trees(root + "snapshots.tsv"),
      queries(encode ? root + "raw_queries.tsv" : "features.tsv");
  ofstream saved;
  if (encode)
    saved.open("features.tsv");
  ofstream out("ranks.txt");
  assert(source && trees && queries && out && (!encode || saved));
  index_docs(source);
  vector<string> reverse_vocab(vocab.size() + 1);
  for (auto &[key, i] : vocab)
    if (key.substr(0, 2) == "P:")
      reverse_vocab[i] = key.substr(2);
  unordered_map<string, string> query;
  string line, issue;
  while (getline(queries, line)) {
    auto p = line.find('\t');
    query[line.substr(0, p)] = line.substr(p + 1);
  }
  vector<File> files;
  int count = 0;
  do {
    bool done = !getline(trees, line);
    if (done || line[0] == '@') {
      if (!files.empty()) {
        score(issue, files, query.at(issue), encode, saved, out);
        files.clear();
        if ((++count) % 100 == 0)
          cerr << count << '\n';
      }
      if (done)
        break;
      issue = line.substr(1);
      continue;
    }
    auto p = line.find('\t');
    string path = line.substr(p + 1);
    auto slash = path.rfind('/') + 1;
    string name = path.substr(slash, path.size() - slash - 5);
    auto &doc = docs.at(line.substr(0, p));
    string lower = name;
    for (char &c : lower)
      if (upper(c))
        c += 'a' - 'A';
    File f{path,
           name,
           &doc,
           intern("D:" + path.substr(0, slash)),
           doc.fq ? intern("T:" + reverse_vocab.at(doc.fq) + "." + name) : 0,
           intern(lower),
           {}};
    tokens(name, [&](const string &s) { f.parts.push_back(intern(s)); });
    files.push_back(move(f));
  } while (true);
  assert(count == (int)query.size());
}
