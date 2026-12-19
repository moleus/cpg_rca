// Second-stage experiment. Compute ranks before joining any labels.
// Each repeated static callsite contributes one edge. Dangling mass remains at
// its source.
#include <random>
using Edges = vector<pair<int, int>>;
Scores walk(const Scores &init, const Edges &arcs, bool forward,
            bool backward) {
  int n = init.size();
  Scores deg(n), base(n), cur(init), divide(n), next(n);
  for (auto [a, b] : arcs) {
    if (forward)
      deg[a]++;
    if (backward)
      deg[b]++;
  }
  const double alpha = .55;
  for (int i = 0; i < n; ++i) {
    base[i] = (1 - alpha) * init[i];
    if (deg[i])
      divide[i] = alpha / deg[i];
  }
  for (int step = 0; step < 5; ++step) {
    for (int i = 0; i < n; ++i) {
      next[i] = base[i] + (!deg[i] ? alpha * cur[i] : 0.);
      cur[i] *= divide[i];
    }
    for (auto [a, b] : arcs) {
      if (forward)
        next[b] += cur[a];
      if (backward)
        next[a] += cur[b];
    }
    cur.swap(next);
  }
  for (auto &v : cur)
    v = round(v * 1e12) * 1e-12;
  return cur;
}
void broad(string key, int num, const array<Scores, K> &scores) {
  int m;
  cin >> m;
  vector<int> files(num);
  for (int j = 0; j < m; ++j) {
    int idx, r;
    cin >> idx >> r;
    files.at(idx) = r;
  }
  int n = rows.size();
  auto d = ranks(scores[1]);
  Scores init(n);
  Edges arcs;
  for (int i = 0; i < n; ++i) {
    auto &r = rows[i];
    int file = files[r.file];
    if (d[i])
      init[i] = (1.0 + double(file > 0) * 3 / (1 + file)) / (20. + d[i]);
    for (auto [sig, line] : r.d->calls) {
      int j = dest[sig];
      if (j >= 0 && j != i)
        arcs.emplace_back(i, j);
    }
  }
  vector<Scores> values{scores[1], init, walk(init, arcs, true, false),
                        walk(init, arcs, false, true),
                        walk(init, arcs, true, true)};
  // Permuting edge destinations preserves both degree sequences, including
  // multiplicity.
  mt19937 rng(20261219);
  for (int i = int(arcs.size()) - 1; i > 0; --i)
    swap(arcs[i].second, arcs[rng() % (i + 1)].second);
  values.push_back(walk(init, arcs, true, true));
  vector<vector<int>> columns;
  for (auto &v : values) {
    columns.push_back(ranks(v));
    for (int i = 0; i < n; ++i)
      if (rows[i].frame || rows[i].site)
        v[i] = 0.;
    columns.push_back(ranks(v));
  }
  cout << "@ " << key << ' ' << n;
  for (auto &v : columns)
    cout << ' ' << count_if(v.begin(), v.end(), [](int r) {
      return r > 0 && r <= 3000;
    });
  cout << '\n';
  for (int i = 0; i < n; ++i) {
    dest[rows[i].d->sig] = -1;
    bool any = false;
    for (auto &c : columns)
      if (c[i] && c[i] <= 3000)
        any = true;
    if (!any)
      continue;
    cout << rows[i].file << " " << rows[i].d->off;
    for (auto &v : columns)
      cout << ' ' << (v[i] <= 3000 ? v[i] : 0);
    cout << '\n';
  }
}
