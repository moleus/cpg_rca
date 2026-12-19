// Fast path for the public JSON trees. Indices are validated in Python.
#include <cstddef>
extern "C" void apply_forest(int n, int width, int trees, const double *nodes,
                             const float *x, double *out) {
  for (int i = 0; i < n; ++i) {
    auto p = x + size_t(i) * width;
    double sum = out[i];
    for (int j = 0; j < trees; ++j) {
      const auto root = nodes + size_t(j) * 64 * 4;
      auto r = root;
      while (r[0] >= 0)
        r = root + 4 * int(r[p[int(r[0])] <= r[1] ? 2 : 3]);
      sum += r[1];
    }
    out[i] = sum;
  }
}
