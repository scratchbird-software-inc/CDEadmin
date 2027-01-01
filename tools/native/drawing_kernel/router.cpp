// CDEadmin - Multi-engine Database Administration
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
// The path search of the connector planner (web/pgadmin/cdeadmin/ddn_render/planner.py), which explains the method and holds the same search in Python.
// The two give the same routes to the last bit: amounts are added in the same order, and equal costs are taken in the order (cost, state).
// Compile without contracted or fast floating point (CMakeLists.txt does).

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <functional>
#include <limits>
#include <new>
#include <queue>
#include <unordered_map>
#include <utility>
#include <vector>

#if defined(_WIN32)
#define EXPORTED extern "C" __declspec(dllexport)
#else
#define EXPORTED extern "C" __attribute__((visibility("default")))
#endif

namespace {

constexpr double TOLERANCE = 0.01;
constexpr double FAR = std::numeric_limits<double>::infinity();
constexpr int STEP_X[4] = {1, 0, -1, 0};
constexpr int STEP_Y[4] = {0, 1, 0, -1};

struct Point { double x, y; };
struct Box { double x, y, w, h; };
struct Connector { int32_t si, sj, start, ti, tj, end; };   // the grid places of both stubs (-1 when not on the grid) and the headings
struct Ends { Point from, to; };                            // where the connector meets its two boxes

// A routed segment as one grid line sees it. It is kept with every step of the line it can matter to, so a step looks only at what is near it.
struct Passing { double place, start, end; int32_t owner; bool crosses, shares, touches; };

class Router {
public:
    Router(int nx, const double* xs, int ny, const double* ys, int boxes, const Box* grown, int count, const Connector* connectors, const Ends* ends,
           double bend, double crossing)
        : W(nx), H(ny), X(xs, xs + nx), Y(ys, ys + ny), grown(grown, grown + boxes), connectors(connectors), ends(ends), bend(bend), crossing(crossing),
          rows(size_t(nx) * ny), columns(size_t(nx) * ny), held(count), routes(count), open(size_t(nx) * ny * 4, -1), hugged(size_t(nx) * ny * 4, -1), inside(size_t(nx) * ny, 0),
          extra(size_t(nx) * ny * 4), best(size_t(nx) * ny * 4), origin(size_t(nx) * ny * 4), seen(size_t(nx) * ny * 4, 0),
          rest(size_t(nx) * ny * 4), ahead(size_t(nx) * ny * 4, 0) {
        for (const Box& g : this->grown) {
            auto i0 = std::upper_bound(X.begin(), X.end(), g.x + TOLERANCE) - X.begin(), i1 = std::lower_bound(X.begin(), X.end(), g.x + g.w - TOLERANCE) - X.begin();
            auto j0 = std::upper_bound(Y.begin(), Y.end(), g.y + TOLERANCE) - Y.begin(), j1 = std::lower_bound(Y.begin(), Y.end(), g.y + g.h - TOLERANCE) - Y.begin();
            for (auto j = j0; j < j1; ++j)
                for (auto i = i0; i < i1; ++i) inside[j * W + i] = 1;
        }
    }

    void run(int count, const int32_t* order) {
        for (int n = 0; n < count; ++n) {
            search(order[n], routes[order[n]]);
            record(order[n]);
        }
        std::vector<int32_t> again;
        for (int n = 0; n < count; ++n) {
            if (!search(order[n], again)) continue;
            routes[order[n]] = again;
            record(order[n]);
        }
    }

    const std::vector<std::vector<int32_t>>& result() const { return routes; }

private:
    int W, H;
    std::vector<double> X, Y;
    std::vector<Box> grown;
    const Connector* connectors;
    const Ends* ends;
    double bend, crossing;
    std::vector<std::vector<Passing>> rows, columns;         // per step: from grid place (i, j) one to the right, and one down
    std::vector<std::vector<std::vector<Passing>*>> held;    // per connector: the steps that hold one of its segments
    std::vector<std::vector<int32_t>> routes;                // the grid points of each route, empty when there is none
    std::vector<int8_t> open, hugged;                        // per step: -1 not known yet
    std::vector<uint8_t> inside;
    struct Extra { uint32_t round = 0, from = 0, to = 0; };
    std::vector<Extra> extra;                                // per step: what it adds in this search, as a part of amounts
    std::vector<double> amounts, best;
    std::vector<int32_t> origin;
    std::vector<uint32_t> seen;                              // the search that wrote best and origin
    std::vector<double> rest;                                // what is still to pay from a state to the goal
    std::vector<uint32_t> ahead;                             // the search that wrote rest
    uint32_t round = 0;

    bool can_move(int i, int j, int d) {
        const int ni = i + STEP_X[d], nj = j + STEP_Y[d];
        if (ni < 0 || nj < 0 || ni >= W || nj >= H || inside[size_t(nj) * W + ni]) return false;
        int8_t& known = open[(size_t(j) * W + i) * 4 + d];
        if (known < 0) {
            const double lx = std::min(X[i], X[ni]), hx = std::max(X[i], X[ni]), ly = std::min(Y[j], Y[nj]), hy = std::max(Y[j], Y[nj]);
            known = 1;
            for (const Box& g : grown)
                if (lx < g.x + g.w - TOLERANCE && hx > g.x + TOLERANCE && ly < g.y + g.h - TOLERANCE && hy > g.y + TOLERANCE) { known = 0; break; }
        }
        return known != 0;
    }

    bool hugs(int i, int j, int d) {
        int8_t& known = hugged[(size_t(j) * W + i) * 4 + d];
        if (known < 0) {
            const Point a{X[i], Y[j]}, b{X[i + STEP_X[d]], Y[j + STEP_Y[d]]};
            known = 0;
            for (const Box& g : grown) {
                if (std::abs(a.y - b.y) < TOLERANCE) {
                    if ((std::abs(a.y - g.y) < TOLERANCE || std::abs(a.y - g.y - g.h) < TOLERANCE) && std::max(a.x, b.x) > g.x + TOLERANCE &&
                        std::min(a.x, b.x) < g.x + g.w - TOLERANCE) { known = 1; break; }
                } else if ((std::abs(a.x - g.x) < TOLERANCE || std::abs(a.x - g.x - g.w) < TOLERANCE) && std::max(a.y, b.y) > g.y + TOLERANCE &&
                           std::min(a.y, b.y) < g.y + g.h - TOLERANCE) { known = 1; break; }
            }
        }
        return known != 0;
    }

    // The cost of arriving by this step: every amount is added to the running cost in turn. The amounts are worked out once in a search.
    double arrive(double cost, int i, int j, int d, int k) {
        const double length = std::abs(X[i + STEP_X[d]] - X[i]) + std::abs(Y[j + STEP_Y[d]] - Y[j]);
        Extra& known = extra[(size_t(j) * W + i) * 4 + d];
        if (known.round != round) {
            known.round = round;
            known.from = uint32_t(amounts.size());
            collect(i, j, d, k, length);
            known.to = uint32_t(amounts.size());
        }
        pending = known;
        return cost + length;
    }
    Extra pending;

    void collect(int i, int j, int d, int k, double length) {
        const double x = X[i], y = Y[j], nx = X[i + STEP_X[d]], ny = Y[j + STEP_Y[d]];
        const bool upright = d & 1;
        if (hugs(i, j, d)) amounts.push_back(length * 0.5);
        const double begin = upright ? y : x, far = upright ? ny : nx, lo = std::min(begin, far), hi = std::max(begin, far);
        const size_t at = size_t(j - (d == 3)) * W + i - (d == 2);
        for (const Passing& s : upright ? columns[at] : rows[at]) {
            if (s.owner == k) continue;
            if (s.crosses && (far > begin ? begin + TOLERANCE < s.place && s.place <= far + TOLERANCE : begin - TOLERANCE > s.place && s.place >= far - TOLERANCE)) {
                amounts.push_back(crossing);
                continue;
            }
            if (s.shares) {
                const double shared = std::min(hi, s.end) - std::max(lo, s.start);
                if (shared > 0) { amounts.push_back(shared * 0.5); continue; }
            }
            if (s.touches && s.start - TOLERANCE <= far && far <= s.end + TOLERANCE) amounts.push_back(crossing / 2);
        }
    }

    // Two searches. The first goes back from the goal and finds what the rest of the way costs from every state that a best route can use. The second is the
    // search planner.py describes, which settles equal costs by (cost, state), but it leaves out every state from which the goal cannot be reached for the best
    // cost. No such state is on a best route, so the route is the one the full search finds.
    struct State { double key, cost; int32_t at; bool operator>(const State& o) const { return key > o.key || (key == o.key && at > o.at); } };
    using Heap = std::priority_queue<State, std::vector<State>, std::greater<State>>;

    bool search(int k, std::vector<int32_t>& path) {
        path.clear();
        const Connector& c = connectors[k];
        if (c.si < 0 || c.sj < 0 || c.ti < 0 || c.tj < 0) return false;
        ++round;
        amounts.clear();
        const double limit = look_back(c, k);
        if (limit == FAR) return false;
        const int32_t last = (c.tj * W + c.ti) * 4 + c.end;
        follow(c, k, limit, last);
        for (int32_t s = last; s >= 0; s = origin[s])
            if (path.empty() || path.back() != (s >> 2)) path.push_back(s >> 2);
        std::reverse(path.begin(), path.end());
        return true;
    }

    double step(double cost, int i, int j, int d, int k, bool turned) {
        double total = arrive(cost, i, j, d, k) + (turned ? bend : 0.0);
        for (uint32_t n = pending.from; n < pending.to; ++n) total += amounts[n];
        return total;
    }

    // Fills rest and ahead for the states that a best route can use, and answers with the best cost and a little room for the rounding of sums.
    double look_back(const Connector& c, int k) {
        Heap heap;
        const int32_t first = (c.sj * W + c.si) * 4 + c.start;
        const double sx = X[c.si], sy = Y[c.sj];
        double limit = FAR;
        auto reach = [&](double cost, int i, int j, int d) {
            const int32_t to = (j * W + i) * 4 + d;
            if (ahead[to] == round && !(cost < rest[to])) return;
            const double least = cost + std::abs(X[i] - sx) + std::abs(Y[j] - sy) + bend * turns(c.start, d, c.si - i, c.sj - j);      // no route through here costs less
            if (least > limit) return;
            rest[to] = cost; ahead[to] = round;
            heap.push({least, cost, to});
        };
        for (int d = 0; d < 4; ++d) reach(d == c.end ? 0.0 : bend, c.ti, c.tj, d);                         // at the goal one bend gives any heading
        while (!heap.empty()) {
            const State top = heap.top();
            heap.pop();
            if (top.key > limit) break;
            if (top.cost > rest[top.at]) continue;
            if (top.at == first && limit == FAR) limit = top.cost + 1e-6 * (1.0 + top.cost);
            const int node = top.at >> 2, d = top.at & 3, i = node % W - STEP_X[d], j = node / W - STEP_Y[d];
            if (i < 0 || j < 0 || i >= W || j >= H || !can_move(i, j, d)) continue;
            for (int from = 0; from < 4; ++from)
                if (d != (from + 2) % 4) reach(step(top.cost, i, j, d, k, d != from), i, j, from);
        }
        return limit;
    }

    void follow(const Connector& c, int k, double limit, int32_t last) {
        Heap heap;
        auto reach = [&](double cost, int i, int j, int d, int32_t from) {
            const int32_t to = (j * W + i) * 4 + d;
            if (ahead[to] != round || cost + rest[to] > limit || (seen[to] == round && !(cost < best[to]))) return;
            best[to] = cost; origin[to] = from; seen[to] = round;
            heap.push({cost, cost, to});
        };
        reach(0.0, c.si, c.sj, c.start, -1);
        while (!heap.empty()) {
            const State top = heap.top();
            heap.pop();
            if (top.cost > best[top.at]) continue;
            if (top.at == last) return;
            const int node = top.at >> 2, heading = top.at & 3, i = node % W, j = node / W;
            for (int d = 0; d < 4; ++d)
                if (d != (heading + 2) % 4 && can_move(i, j, d)) reach(step(top.cost, i, j, d, k, d != heading), i + STEP_X[d], j + STEP_Y[d], d, top.at);
            if (i == c.ti && j == c.tj && heading != c.end) reach(top.cost + bend, i, j, c.end, top.at);
        }
    }

    // The fewest bends from a place (di, dj) beyond the goal with this heading to the goal with its own. At the goal one bend gives any heading.
    static int turns(int heading, int end, int di, int dj) {
        const int ahead = -(di * STEP_X[heading] + dj * STEP_Y[heading]);                  // how far the goal lies ahead, in grid lines
        const int aside = di * STEP_Y[heading] + dj * STEP_X[heading];
        if (ahead >= 0 && aside == 0) return heading == end ? 0 : 1;
        if (ahead >= 0) return (end & 1) != (heading & 1) && (-di * STEP_X[end] - dj * STEP_Y[end]) > 0 ? 1 : 2;
        return end == (heading + 2) % 4 ? 2 : aside == 0 ? 3 : (end & 1) != (heading & 1) ? 2 : 3;
    }

    static std::vector<Point> simplify(const std::vector<Point>& points) {
        std::vector<Point> out;
        for (const Point& p : points) {
            if (!out.empty() && std::abs(out.back().x - p.x) < TOLERANCE && std::abs(out.back().y - p.y) < TOLERANCE) continue;
            if (out.size() >= 2) {
                const Point a = out[out.size() - 2], b = out.back();
                if ((std::abs(a.x - b.x) < TOLERANCE && std::abs(b.x - p.x) < TOLERANCE) || (std::abs(a.y - b.y) < TOLERANCE && std::abs(b.y - p.y) < TOLERANCE)) out.pop_back();
            }
            out.push_back(p);
        }
        return out;
    }

    // ``across`` holds the places of the lines, ``steps`` the places along them; ``stride`` and ``next`` lead from one line and one step to the next.
    void pass(std::vector<std::vector<Passing>>& lines, const std::vector<double>& across, const std::vector<double>& steps, size_t stride, size_t next,
              double pv, double qv, double po, double qo, int k) {
        const double lo = std::min(pv, qv), hi = std::max(pv, qv), start = std::min(po, qo), end = std::max(po, qo);
        const bool along = std::abs(pv - qv) < TOLERANCE;
        const auto stop = std::upper_bound(across.begin(), across.end(), hi + 2 * TOLERANCE) - across.begin();
        // the steps that reach the stretch from start to end, with room to spare for the tolerances of collect()
        const auto first = std::max<std::ptrdiff_t>(0, std::lower_bound(steps.begin(), steps.end(), start - 4 * TOLERANCE) - steps.begin() - 1);
        const auto last = std::min<std::ptrdiff_t>(std::ptrdiff_t(steps.size()) - 1, std::upper_bound(steps.begin(), steps.end(), end + 4 * TOLERANCE) - steps.begin());
        for (auto n = std::lower_bound(across.begin(), across.end(), lo - 2 * TOLERANCE) - across.begin(); n < stop; ++n) {
            const double v = across[n];
            const bool crosses = !along && lo + TOLERANCE < v && v < hi - TOLERANCE;
            const bool shares = along && std::abs(po - qo) >= TOLERANCE && std::abs(v - pv) < TOLERANCE;
            const bool touches = lo - TOLERANCE <= v && v <= hi + TOLERANCE;
            if (!(crosses || shares || touches)) continue;
            for (auto m = first; m < last; ++m) {
                auto& step = lines[size_t(n) * stride + size_t(m) * next];
                step.push_back({po, start, end, k, crosses, shares, touches});
                held[k].push_back(&step);
            }
        }
    }

    void record(int k) {
        for (auto* step : held[k])
            step->erase(std::remove_if(step->begin(), step->end(), [k](const Passing& s) { return s.owner == k; }), step->end());
        held[k].clear();
        if (routes[k].empty()) return;
        std::vector<Point> points{ends[k].from};
        for (int32_t node : routes[k]) points.push_back({X[node % W], Y[node / W]});
        points.push_back(ends[k].to);
        points = simplify(points);
        for (size_t n = 1; n < points.size(); ++n) {
            const Point p = points[n - 1], q = points[n];
            pass(rows, Y, X, size_t(W), 1, p.y, q.y, p.x, q.x, k);
            pass(columns, X, Y, 1, size_t(W), p.x, q.x, p.y, q.y, k);
        }
    }
};

// The lines drawn so far and how often a few segments cross them (planner.py, _Drawn): the segments are found by squares of the plane.
class Drawn {
public:
    void set(int32_t number, const double* points, int32_t count) {
        if (size_t(number) >= version.size()) version.resize(size_t(number) + 1, 0);
        ++version[number];
        for (int32_t n = 1; n < count; ++n) {
            Piece s{{points[2 * n - 2], points[2 * n - 1]}, {points[2 * n], points[2 * n + 1]}, number, version[number]};
            const auto at = int32_t(pieces.size());
            pieces.push_back(s);
            seen.push_back(0);
            Span span;
            if (!squares(s, span)) { wide.push_back(at); continue; }
            for (int64_t i = span.i0; i <= span.i1; ++i)
                for (int64_t j = span.j0; j <= span.j1; ++j) cells[key(i, j)].push_back(at);
        }
    }

    int32_t crossings(const double* points, int32_t count, const int32_t* without, int32_t left_out) {
        int32_t found = 0;
        for (int32_t n = 1; n < count; ++n) {
            const Piece s{{points[2 * n - 2], points[2 * n - 1]}, {points[2 * n], points[2 * n + 1]}, -1, 0};
            ++round;
            auto look = [&](int32_t at) {
                if (seen[at] == round) return;
                seen[at] = round;
                const Piece& o = pieces[at];
                if (o.version != version[o.number] || std::find(without, without + left_out, o.number) != without + left_out) return;
                found += cross(s, o);
            };
            Span span;
            if (!squares(s, span)) {
                for (int32_t at = 0; at < int32_t(pieces.size()); ++at) look(at);
                continue;
            }
            for (int32_t at : wide) look(at);
            for (int64_t i = span.i0; i <= span.i1; ++i)
                for (int64_t j = span.j0; j <= span.j1; ++j) {
                    const auto cell = cells.find(key(i, j));
                    if (cell != cells.end()) for (int32_t at : cell->second) look(at);
                }
        }
        return found;
    }

private:
    struct Piece { Point p, q; int32_t number, version; };
    struct Span { int64_t i0, j0, i1, j1; };
    std::vector<int32_t> version, wide;
    std::vector<Piece> pieces;
    std::vector<uint32_t> seen;
    uint32_t round = 0;
    std::unordered_map<uint64_t, std::vector<int32_t>> cells;

    static uint64_t key(int64_t i, int64_t j) { return (uint64_t(uint32_t(i)) << 32) | uint32_t(j); }

    static bool squares(const Piece& s, Span& span) {
        const double x0 = std::min(s.p.x, s.q.x) - 1e-6, x1 = std::max(s.p.x, s.q.x) + 1e-6, y0 = std::min(s.p.y, s.q.y) - 1e-6, y1 = std::max(s.p.y, s.q.y) + 1e-6;
        if (!(std::abs(x0) < 1e9 && std::abs(x1) < 1e9 && std::abs(y0) < 1e9 && std::abs(y1) < 1e9)) return false;
        span = {int64_t(std::floor(x0 / 256)), int64_t(std::floor(y0 / 256)), int64_t(std::floor(x1 / 256)), int64_t(std::floor(y1 / 256))};
        return (span.i1 - span.i0 + 1) * (span.j1 - span.j0 + 1) <= 400;
    }

    static int32_t cross(const Piece& a, const Piece& b) {
        const double dx = a.q.x - a.p.x, dy = a.q.y - a.p.y;
        const double side_r = dx * (b.p.y - a.p.y) - dy * (b.p.x - a.p.x), side_u = dx * (b.q.y - a.p.y) - dy * (b.q.x - a.p.x);
        if (!((side_r > 0 && side_u < 0) || (side_r < 0 && side_u > 0))) return 0;
        const double ex = b.q.x - b.p.x, ey = b.q.y - b.p.y;
        const double side_p = ex * (a.p.y - b.p.y) - ey * (a.p.x - b.p.x), side_q = ex * (a.q.y - b.p.y) - ey * (a.q.x - b.p.x);
        return (side_p > 0 && side_q < 0) || (side_p < 0 && side_q > 0);
    }
};

}  // namespace

EXPORTED int32_t studio_kernel_version() { return 2; }

// The routes of all connectors: for each one the number of its grid points, then those points (row * nx + column). Returns null when memory runs out.
// The caller gives the result back to studio_release.
EXPORTED int32_t* studio_route(int32_t nx, const double* xs, int32_t ny, const double* ys, int32_t boxes, const double* grown, int32_t count,
                               const int32_t* connectors, const double* ends, const int32_t* order, double bend, double crossing, int64_t* length) {
    try {
        Router router(nx, xs, ny, ys, boxes, reinterpret_cast<const Box*>(grown), count, reinterpret_cast<const Connector*>(connectors),
                      reinterpret_cast<const Ends*>(ends), bend, crossing);
        router.run(count, order);
        int64_t total = count;
        for (const auto& route : router.result()) total += int64_t(route.size());
        auto* out = static_cast<int32_t*>(std::malloc(sizeof(int32_t) * size_t(std::max<int64_t>(total, 1))));
        if (!out) return nullptr;
        int32_t* at = out;
        for (const auto& route : router.result()) {
            *at++ = int32_t(route.size());
            at = std::copy(route.begin(), route.end(), at);
        }
        *length = total;
        return out;
    } catch (const std::bad_alloc&) {
        return nullptr;
    }
}

EXPORTED void studio_release(int32_t* value) { std::free(value); }

// The lines drawn so far. studio_drawn_set gives a line new points (1, or 0 when memory runs out); studio_drawn_crossings counts, or answers -1.
EXPORTED void* studio_drawn_new() { return new (std::nothrow) Drawn(); }

EXPORTED int32_t studio_drawn_set(void* drawn, int32_t number, const double* points, int32_t count) {
    try { static_cast<Drawn*>(drawn)->set(number, points, count); return 1; } catch (const std::bad_alloc&) { return 0; }
}

EXPORTED int32_t studio_drawn_crossings(void* drawn, const double* points, int32_t count, const int32_t* without, int32_t left_out) {
    return static_cast<Drawn*>(drawn)->crossings(points, count, without, left_out);
}

EXPORTED void studio_drawn_release(void* drawn) { delete static_cast<Drawn*>(drawn); }
