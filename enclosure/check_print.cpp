// Cuts a print file into 0.2 mm layers and looks for places a printer cannot reach without supports:
// parts of a layer that start in the air, and how far the widest bridge or overhang reaches.
// c++ -O2 -std=c++17 -o build/check_print check_print.cpp && build/check_print stl/pico-2/*.stl
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <vector>
using namespace std;
const float LAYER = 0.2f, CELL = 0.2f; const int LIMIT = 10;         // LIMIT cells = 2 mm: a layer edge may hang over this far while bridging starts
struct T { float v[9]; };
int main(int n, char **files) {
    int bad = 0;
    for (int f = 1; f < n; f++) {
        ifstream in(files[f], ios::binary); vector<char> raw((istreambuf_iterator<char>(in)), {}); unsigned cnt; memcpy(&cnt, &raw[80], 4);
        vector<T> t(cnt); float hi[3] = {0, 0, 0};
        for (unsigned i = 0; i < cnt; i++) { memcpy(t[i].v, &raw[84 + 50 * i + 12], 36); for (int k = 0; k < 9; k++) hi[k % 3] = max(hi[k % 3], t[i].v[k]); }
        int W = hi[0] / CELL + 3, H = hi[1] / CELL + 3; vector<char> below(W * H, 1), now(W * H); int islands = 0, layers = 0; float reach = 0, reachZ = 0, islandZ = -1; int islandCells = 0;
        for (float z = LAYER / 2 + 0.0007f; z < hi[2]; z += LAYER, layers++) {
            vector<vector<double>> hit(H);
            for (auto &q : t) {
                double p[2][2]; int m = 0;
                for (int e = 0; e < 3 && m < 2; e++) { float *a = q.v + 3 * e, *b = q.v + 3 * ((e + 1) % 3); if ((a[2] < z) != (b[2] < z)) { if (a[2] > b[2]) swap(a, b); double u = (z - a[2]) / ((double)b[2] - a[2]); p[m][0] = a[0] + u * (b[0] - a[0]); p[m++][1] = a[1] + u * (b[1] - a[1]); } }
                if (m < 2) continue;
                if (p[0][1] > p[1][1]) swap(p[0], p[1]);
                for (int y = max(0, (int)floor(p[0][1] / CELL) - 1); y < H; y++) { double yy = (y + .4871) * CELL; if (yy >= p[1][1]) break; if (yy < p[0][1]) continue; hit[y].push_back(p[0][0] + (yy - p[0][1]) / (p[1][1] - p[0][1]) * (p[1][0] - p[0][0])); }
            }
            fill(now.begin(), now.end(), 0);
            for (int y = 0; y < H; y++) { auto &h = hit[y]; sort(h.begin(), h.end()); for (size_t i = 0; i + 1 < h.size(); i += 2) for (int x = max(0, (int)ceil(h[i] / CELL - .5f)); x < W && (x + .5f) * CELL < h[i + 1]; x++) now[y * W + x] = 1; }
            if (layers) {
                // walk outward from the supported cells of this layer; the steps needed are the reach over air
                vector<int> d(W * H, -1), q; for (int i = 0; i < W * H; i++) if (now[i] && below[i]) { d[i] = 0; q.push_back(i); }
                for (size_t k = 0; k < q.size(); k++) for (int s : {1, -1, W, -W}) { int j = q[k] + s; if (j >= 0 && j < W * H && now[j] && d[j] < 0) { d[j] = d[q[k]] + 1; q.push_back(j); if (d[j] * CELL > reach) { reach = d[j] * CELL; reachZ = z; } } }
                int loose = 0; for (int i = 0; i < W * H; i++) loose += now[i] && d[i] < 0;
                if (loose > 12) { islands++; if (loose > islandCells) { islandCells = loose; islandZ = z; } }        // over 0.5 mm2
            }
            below = now;
        }
        bad += islands > 0;
        printf("%s %-14s %5.1f x %5.1f x %4.1f mm, %3d layers, widest bridge about %4.1f mm at z %.1f", islands ? "FAIL" : "ok  ", strrchr(files[f], '/') ? strrchr(files[f], '/') + 1 : files[f], hi[0], hi[1], hi[2], layers, 2 * reach, reachZ);
        if (islands) printf(", %d layers start in the air, most %.1f mm2 at z %.1f", islands, islandCells * CELL * CELL, islandZ);
        puts("");
    }
    return bad;
}
