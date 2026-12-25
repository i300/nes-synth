// Two-layer negotiated-congestion (PathFinder) grid router for nes-midi.
// Input/output are the plain text files written and read by gen_board.py.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <queue>
#include <set>
#include <string>
#include <vector>
using namespace std;
static const double G = 0.254, CLR = 0.205, HW = 0.125, VR = 0.35;
struct Pad { int net, layers; double x, y, hx, hy, ang, r; bool hole; };  // rounded box: half sizes, corner radius
struct Seg { int net, l; double x1, y1, x2, y2, w; };
struct Via { int net; double x, y; };
int W, H; vector<Pad> pads; vector<string> names; vector<double> hw; vector<int> plane;
inline int id(int l, int x, int y) { return (l * H + y) * W + x; }
double pdist(const Pad &p, double x, double y) {
  double dx = x - p.x, dy = y - p.y, c = cos(p.ang), s = sin(p.ang);
  double u = fabs(dx * c - dy * s) - (p.hx - p.r), v = fabs(dx * s + dy * c) - (p.hy - p.r);
  return hypot(max(u, 0.), max(v, 0.)) + min(max(u, v), 0.) - p.r;
}
vector<Seg> segs; vector<Via> vias;
// owner: 0 free, n>0 only net n may pass, -1 blocked
void fixedMap(vector<int> &own, double rad, bool viaMode) {
  own.assign(2 * W * H, 0);
  auto put = [&](int i, int n) { if (own[i] == 0) own[i] = n; else if (own[i] != n) own[i] = -1; };
  for (auto &p : pads) {
    double R = hypot(p.hx, p.hy) + rad + G; int x0 = max(0, int((p.x - R) / G)), x1 = min(W - 1, int((p.x + R) / G) + 1), y0 = max(0, int((p.y - R) / G)), y1 = min(H - 1, int((p.y + R) / G) + 1);
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) if (pdist(p, x * G, y * G) < rad)
      for (int l = 0; l < 2; l++) if (viaMode || (p.layers >> l & 1)) put(id(l, x, y), viaMode ? -1 : (p.net ? p.net : -1));
  }
  for (auto &s : segs) { double R = rad + s.w / 2; int n = max(1, int(hypot(s.x2 - s.x1, s.y2 - s.y1) / 0.1));
    for (int k = 0; k <= n; k++) { double cx = s.x1 + (s.x2 - s.x1) * k / n, cy = s.y1 + (s.y2 - s.y1) * k / n;
      for (int y = max(0, int((cy - R) / G)); y <= min(H - 1, int((cy + R) / G) + 1); y++) for (int x = max(0, int((cx - R) / G)); x <= min(W - 1, int((cx + R) / G) + 1); x++)
        if (hypot(x * G - cx, y * G - cy) < R) { if (viaMode) { put(id(0, x, y), s.net); put(id(1, x, y), s.net); } else put(id(s.l, x, y), s.net); } } }
  for (auto &v : vias) { double R = rad + VR;
    for (int y = max(0, int((v.y - R) / G)); y <= min(H - 1, int((v.y + R) / G) + 1); y++) for (int x = max(0, int((v.x - R) / G)); x <= min(W - 1, int((v.x + R) / G) + 1); x++)
      if (hypot(x * G - v.x, y * G - v.y) < R) for (int l = 0; l < 2; l++) put(id(l, x, y), viaMode ? -1 : v.net); }
  double e = 0.55 + rad - CLR; int m = int(ceil(e / G));
  for (int l = 0; l < 2; l++) for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) if (x < m || y < m || x >= W - m || y >= H - m) own[id(l, x, y)] = -1;
}
vector<int> occT, occV; vector<float> hist, histV;
struct Route { vector<vector<int>> paths; };
vector<Route> routes;
void stamp(vector<int> &m, int l, double cx, double cy, double R, int d) {
  for (int y = max(0, int(ceil(cy - R / G))); y <= min(H - 1, int(cy + R / G)); y++) for (int x = max(0, int(ceil(cx - R / G))); x <= min(W - 1, int(cx + R / G)); x++)
    if (hypot(x - cx, y - cy) * G < R) m[l < 0 ? y * W + x : id(l, x, y)] += d;
}
// each net stamps its own coverage once per cell, so occupancy counts nets rather than samples
void cover(int n, int d) {
  static vector<int> tT, tV; tT.assign(2 * W * H, 0); tV.assign(W * H, 0);
  for (auto &p : routes[n].paths) for (size_t i = 0; i < p.size(); i++) {
    int a = p[i], la = a / (W * H), ya = a / W % H, xa = a % W;
    stamp(tT, la, xa, ya, 2 * HW + CLR, 1); stamp(tV, -1, xa, ya, HW + CLR + VR, 1);
    if (i + 1 < p.size()) { int b = p[i + 1], lb = b / (W * H), yb = b / W % H, xb = b % W;
      if (la != lb) { for (int l = 0; l < 2; l++) stamp(tT, l, xa, ya, VR + CLR + HW, 1); stamp(tV, -1, xa, ya, 2 * VR + max(CLR, 0.25), 1); }
      else if (xa != xb && ya != yb) { stamp(tT, la, (xa + xb) / 2., (ya + yb) / 2., 2 * HW + CLR, 1); stamp(tV, -1, (xa + xb) / 2., (ya + yb) / 2., HW + CLR + VR, 1); } } }
  for (int i = 0; i < 2 * W * H; i++) if (tT[i]) occT[i] += d;
  for (int i = 0; i < W * H; i++) if (tV[i]) occV[i] += d;
}
vector<float> dist_; vector<int> prev_, stampv; int cur = 0;
vector<int> padCells(int n, const Pad &p, const vector<int> &own) {
  vector<int> r; double R = hypot(p.hx, p.hy);
  for (int y = max(0, int((p.y - R) / G)); y <= min(H - 1, int((p.y + R) / G) + 1); y++) for (int x = max(0, int((p.x - R) / G)); x <= min(W - 1, int((p.x + R) / G) + 1); x++)
    if (pdist(p, x * G, y * G) < -0.05) for (int l = 0; l < 2; l++) if ((p.layers >> l & 1) && (own[id(l, x, y)] == 0 || own[id(l, x, y)] == n)) r.push_back(id(l, x, y));
  return r;
}
bool routeNet(int n, const vector<int> &own, const vector<int> &ownV, double pf, bool hard, bool toPlane) {
  vector<int> mine; for (int i = 0; i < (int)pads.size(); i++) if (pads[i].net == n && !pads[i].hole) mine.push_back(i);
  if (toPlane) { vector<int> m; for (int i : mine) if (pads[i].layers == 1) m.push_back(i); mine = m; }
  if (mine.size() < (toPlane ? 1u : 2u)) return true;
  vector<vector<int>> cells; for (int i : mine) { cells.push_back(padCells(n, pads[i], own)); if (cells.back().empty()) { printf("pad of %s has no reachable cell at %.2f %.2f\n", names[n].c_str(), pads[i].x, pads[i].y); return false; } }
  vector<char> done(mine.size(), 0); vector<int> tree; bool ok = true;
  static vector<int> target; if (target.empty()) target.assign(2 * W * H, -1);
  int rounds = toPlane ? mine.size() : mine.size() - 1; if (!toPlane) { done[0] = 1; tree = cells[0]; }
  for (int k = 0; k < rounds; k++) {
    if (toPlane) tree = cells[k]; else for (size_t i = 0; i < cells.size(); i++) if (!done[i]) for (int c : cells[i]) target[c] = i;
    cur++; typedef pair<float, int> P; priority_queue<P, vector<P>, greater<P>> q;
    for (int c : tree) { stampv[c] = cur; dist_[c] = 0; prev_[c] = -1; q.push({0, c}); }
    int end = -1;
    auto viaOK = [&](int x, int y) { int o = ownV[id(0, x, y)]; int o2 = ownV[id(1, x, y)]; return (o == 0 || o == n) && (o2 == 0 || o2 == n) && (own[id(0, x, y)] == 0 || own[id(0, x, y)] == n) && (own[id(1, x, y)] == 0 || own[id(1, x, y)] == n); };
    while (!q.empty()) {
      auto [d, c] = q.top(); q.pop(); if (d > dist_[c] + 1e-6) continue;
      int l = c / (W * H), y = c / W % H, x = c % W;
      if (toPlane) { if (d > 0 && viaOK(x, y) && (!hard ? occV[y * W + x] == 0 : true)) { end = c; break; } } else if (target[c] >= 0) { end = c; break; }
      auto relax = [&](int e, float nd) { if (stampv[e] != cur || nd < dist_[e] - 1e-6) { stampv[e] = cur; dist_[e] = nd; prev_[e] = c; q.push({nd, e}); } };
      for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) if (dx || dy) {
        int X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= W || Y >= H) continue; int e = id(l, X, Y);
        if (own[e] != 0 && own[e] != n) continue; if (hard && occT[e]) continue;
        float s = (dx && dy) ? 1.4142f : 1.f; if (l == 0 && dy && !dx) s *= 1.5f; if (l == 1 && dx && !dy) s *= 1.5f;
        relax(e, d + s * (1 + hist[e]) * (1 + pf * occT[e]));
      }
      if (viaOK(x, y) && !toPlane) { int e = id(1 - l, x, y); if (!(hard && (occV[y * W + x] || occT[e]))) relax(e, d + 9 * (1 + histV[y * W + x]) * (1 + pf * occV[y * W + x])); }
    }
    int ti = end >= 0 && !toPlane ? target[end] : -1;
    if (!toPlane) for (size_t i = 0; i < cells.size(); i++) if (!done[i]) for (int c : cells[i]) target[c] = -1;
    if (end < 0) { ok = false; if (toPlane) continue; break; }
    vector<int> p; for (int c = end; c >= 0; c = prev_[c]) p.push_back(c);
    if (toPlane) p.insert(p.begin(), (end + W * H) % (2 * W * H));
    routes[n].paths.push_back(p);
    if (!toPlane) { done[ti] = 1; tree.insert(tree.end(), p.begin(), p.end()); tree.insert(tree.end(), cells[ti].begin(), cells[ti].end()); }
  }
  return ok;
}
void commit(int n) {
  for (auto &p : routes[n].paths) { size_t i = 0;
    while (i + 1 < p.size()) { int a = p[i], b = p[i + 1]; int la = a / (W * H), lb = b / (W * H);
      if (la != lb) { vias.push_back({n, a % W * G, a / W % H * G}); i++; continue; }
      int dx = b % W - a % W, dy = b / W % H - a / W % H; size_t j = i + 1;
      while (j + 1 < p.size() && p[j + 1] / (W * H) == la && p[j + 1] % W - p[j] % W == dx && p[j + 1] / W % H - p[j] / W % H == dy) j++;
      segs.push_back({n, la, a % W * G, a / W % H * G, p[j] % W * G, p[j] / W % H * G, 2 * hw[n]}); i = j; } }
}
int main(int c, char **v) {
  FILE *f = fopen(v[1], "r"); double bw, bh; int nn, np; if (fscanf(f, "%lf %lf %d %d", &bw, &bh, &nn, &np) != 4) return 2;
  W = int(bw / G) + 1; H = int(bh / G) + 1; names.push_back(""); hw.push_back(0); plane.push_back(0);
  for (int i = 0; i < nn; i++) { char b[99]; double w; int pl; if (fscanf(f, "%98s %lf %d", b, &w, &pl) != 3) return 2; names.push_back(b); hw.push_back(w / 2); plane.push_back(pl); }
  for (int i = 0; i < np; i++) { Pad p; int h; if (fscanf(f, "%d %d %lf %lf %lf %lf %lf %lf %d", &p.net, &p.layers, &p.x, &p.y, &p.hx, &p.hy, &p.ang, &p.r, &h) != 9) return 2; p.hole = h; pads.push_back(p); }
  fclose(f); int N = 2 * W * H; occT.assign(N, 0); occV.assign(W * H, 0); hist.assign(N, 0); histV.assign(W * H, 0); dist_.assign(N, 0); prev_.assign(N, 0); stampv.assign(N, 0); routes.resize(nn + 1);
  int fail = 0; vector<int> own, ownV;
  for (int n = 1; n <= nn; n++) if (plane[n] || hw[n] > HW + 1e-6) { fixedMap(own, hw[n] + CLR, false); fixedMap(ownV, VR + 0.25, true);
    if (!routeNet(n, own, ownV, 0, true, plane[n])) { printf("FAILED wide/plane net %s\n", names[n].c_str()); fail++; } commit(n); }
  fixedMap(own, HW + CLR, false); fixedMap(ownV, VR + 0.25, true);
  vector<int> todo; for (int n = 1; n <= nn; n++) if (!plane[n] && hw[n] <= HW + 1e-6) todo.push_back(n);
  double pf = 0.5; int iters = c > 3 ? atoi(v[3]) : 120, best = 1 << 30;
  for (int it = 0; it < iters; it++) {
    int conf = 0; set<int> bad;
    for (int n : todo) { if (it) { cover(n, -1); bool clash = routes[n].paths.empty();
          for (auto &p : routes[n].paths) for (size_t i = 0; i < p.size() && !clash; i++) { if (occT[p[i]]) clash = true; if (i + 1 < p.size() && p[i] / (W * H) != p[i + 1] / (W * H) && occV[p[i] % (W * H)]) clash = true; }
          if (!clash && it % 8) { cover(n, 1); continue; } }
      routes[n].paths.clear(); if (!routeNet(n, own, ownV, pf, false, false)) bad.insert(n); cover(n, 1); }
    for (int n : todo) { cover(n, -1); bool b = false; for (auto &p : routes[n].paths) for (size_t i = 0; i < p.size(); i++) { if (occT[p[i]]) { hist[p[i]] += 0.4; conf++; b = true; }
          if (i + 1 < p.size() && p[i] / (W * H) != p[i + 1] / (W * H) && occV[p[i] % (W * H)]) { histV[p[i] % (W * H)] += 0.6; conf++; b = true; } } cover(n, 1); if (b) bad.insert(n); }
    printf("iter %d conflicts %d nets %zu\n", it, conf, bad.size()); fflush(stdout); if (!conf && bad.empty()) { best = 0; break; } best = min(best, conf); pf = min(pf * 1.35, 60.);
    if (it == iters - 1) for (int n : bad) printf("UNRESOLVED %s\n", names[n].c_str());
  }
  for (int n : todo) commit(n);
  f = fopen(v[2], "w"); for (auto &s : segs) fprintf(f, "S %s %d %.4f %.4f %.4f %.4f %.3f\n", names[s.net].c_str(), s.l, s.x1, s.y1, s.x2, s.y2, s.w);
  for (auto &q : vias) fprintf(f, "V %s %.4f %.4f\n", names[q.net].c_str(), q.x, q.y); fclose(f);
  return best || fail;
}
