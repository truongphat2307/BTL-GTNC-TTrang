// Unit test cho phần TV3. Không cần thư viện ngoài: chạy `ctest` hoặc `test_conflict <thư mục data>`.
#include <algorithm>
#include <cstdio>
#include <exception>
#include <fstream>
#include <functional>
#include <string>
#include <vector>

#include "mapf/conflict.hpp"
#include "mapf/conflict_table.hpp"
#include "mapf/instance_io.hpp"
#include "mapf/mdd.hpp"

using namespace mapf;

static int g_fail = 0, g_pass = 0;
static std::string g_data_dir = "tests/data";

#define CHECK(cond)                                                              \
    do {                                                                         \
        if (cond) ++g_pass;                                                      \
        else { ++g_fail; std::printf("  FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond); } \
    } while (0)

static Grid grid_from(const std::vector<std::string>& rows) {
    Grid g;
    g.height = static_cast<int>(rows.size());
    g.width = static_cast<int>(rows[0].size());
    g.passable.assign(static_cast<size_t>(g.width * g.height), 0);
    for (int y = 0; y < g.height; ++y)
        for (int x = 0; x < g.width; ++x)
            g.passable[static_cast<size_t>(g.id(x, y))] = rows[static_cast<size_t>(y)][static_cast<size_t>(x)] == '.';
    return g;
}

// ----------------------------------------------------------------- detector
static void test_vertex_conflict() {
    std::vector<Path> p = {{0, 1, 2}, {4, 1, 5}};
    auto c = first_conflict_between(p[0], p[1], 0, 1);
    CHECK(c.has_value());
    CHECK(c->type == ConflictType::Vertex && c->v1 == 1 && c->t == 1);
}

static void test_edge_swap() {
    std::vector<Path> p = {{0, 1}, {1, 0}};
    auto c = first_conflict_between(p[0], p[1], 0, 1);
    CHECK(c.has_value());
    CHECK(c->type == ConflictType::Edge && c->v1 == 0 && c->v2 == 1 && c->t == 1);
}

static void test_following_is_not_conflict() {
    // a1 đi vào ô a2 vừa rời đi: hợp lệ trong mô hình đã chốt (không cấm following)
    std::vector<Path> p = {{0, 1, 2}, {1, 2, 3}};
    CHECK(!first_conflict_between(p[0], p[1], 0, 1).has_value());
}

static void test_stay_at_target() {
    // a0 tới goal 2 lúc t=1 rồi đứng yên; a1 đi ngang qua ô 2 lúc t=3
    std::vector<Path> p = {{1, 2}, {6, 7, 8, 2, 3}};
    auto c = first_conflict_between(p[0], p[1], 0, 1);
    CHECK(c.has_value());
    CHECK(c->type == ConflictType::Vertex && c->v1 == 2 && c->t == 3);
}

static void test_wait_then_swap_not_edge() {
    // cùng đứng yên ở ô khác nhau: không có edge conflict giả
    std::vector<Path> p = {{0, 0, 0}, {1, 1, 1}};
    CHECK(!first_conflict_between(p[0], p[1], 0, 1).has_value());
}

static void test_start_collision_t0() {
    std::vector<Path> p = {{3, 4}, {3, 2}};
    auto c = first_conflict_between(p[0], p[1], 0, 1);
    CHECK(c.has_value() && c->t == 0);
}

static void test_detect_all_and_count() {
    std::vector<Path> p = {{0, 1, 2}, {2, 1, 0}, {10, 11, 12}};
    auto all = detect_all(p);
    CHECK(all.size() == 1);  // a0, a1 gặp nhau ở ô 1 lúc t=1
    CHECK(count_conflicting_pairs(p) == 1);
    std::vector<Path> q = {{0, 1}, {1, 0}, {5, 0, 1}};
    // (0,1) edge t1; (0,2) vertex ô 1 lúc t=2 (a0 đứng yên); (1,2) vertex ô 0 lúc t=1
    CHECK(detect_all(q).size() == 3);
    CHECK(count_conflicting_pairs(q) == 3);
}

static void test_first_vs_earliest() {
    // cặp (0,1) va chạm muộn (t=4); cặp (1,2) va chạm sớm (t=1)
    std::vector<Path> p = {
        {20, 21, 22, 23, 24},
        {30, 31, 32, 33, 24},
        {40, 31, 42}};
    auto f = select_conflict(p, ConflictPolicy::First);
    auto e = select_conflict(p, ConflictPolicy::Earliest);
    CHECK(f && f->a1 == 0 && f->a2 == 1 && f->t == 4);
    CHECK(e && e->a1 == 1 && e->a2 == 2 && e->t == 1);
    std::vector<Path> none = {{0, 1}, {5, 6}};
    CHECK(!select_conflict(none, ConflictPolicy::First));
    CHECK(!select_conflict(none, ConflictPolicy::Earliest));
}

static void test_earliest_matches_bruteforce() {
    // Earliest phải trùng với min(earlier) trên detect_all, cho nhiều bộ path giả ngẫu nhiên
    unsigned s = 12345;
    auto rnd = [&]() { s = s * 1103515245u + 12345u; return (s >> 16) & 0x7fff; };
    for (int trial = 0; trial < 300; ++trial) {
        std::vector<Path> p(5);
        for (auto& path : p) {
            const int len = 1 + static_cast<int>(rnd() % 6);
            for (int t = 0; t < len; ++t) path.push_back(static_cast<int>(rnd() % 6));
        }
        auto all = detect_all(p);
        auto e = select_conflict(p, ConflictPolicy::Earliest);
        if (all.empty()) { CHECK(!e); continue; }
        Conflict best = all[0];
        for (auto& c : all) if (earlier(c, best)) best = c;
        CHECK(e && *e == best);
    }
}

// ----------------------------------------------------------------- MDD
static void test_mdd_open_grid() {
    Grid g = grid_from({"...", "...", "..."});
    Mdd m = build_mdd(g, g.id(0, 0), g.id(2, 2), 4);
    CHECK(!m.empty());
    CHECK(m.width(0) == 1 && m.width(1) == 2 && m.width(2) == 3 && m.width(3) == 2 && m.width(4) == 1);
    CHECK(build_mdd(g, g.id(0, 0), g.id(2, 2), 3).empty());  // không có path cost 3
    Mdd m5 = build_mdd(g, g.id(0, 0), g.id(2, 2), 5);           // cost 5 = có 1 bước wait
    CHECK(!m5.empty() && m5.width(1) == 3);
}

static void test_mdd_constraints() {
    Grid g = grid_from({"...", "...", "..."});
    MddConstraints cons;
    cons.vertex_blocked = [&](Vertex v, int t) { return v == g.id(1, 0) && t == 1; };
    Mdd m = build_mdd(g, g.id(0, 0), g.id(2, 2), 4, cons);
    CHECK(!m.empty() && m.width(1) == 1 && m.levels[1][0] == g.id(0, 1));

    MddConstraints goal_cons;
    goal_cons.goal_last_blocked = 6;  // goal bị cấm lúc t=6 -> cost 4 không hợp lệ
    CHECK(build_mdd(g, g.id(0, 0), g.id(2, 2), 4, goal_cons).empty());
    CHECK(!build_mdd(g, g.id(0, 0), g.id(2, 2), 7, goal_cons).empty());

    MddConstraints edge_cons;
    edge_cons.edge_blocked = [&](Vertex u, Vertex v, int t) { return u == g.id(0, 0) && v == g.id(1, 0) && t == 1; };
    Mdd me = build_mdd(g, g.id(0, 0), g.id(2, 2), 4, edge_cons);
    CHECK(!me.empty() && me.width(1) == 1 && me.levels[1][0] == g.id(0, 1));
}

static void test_cardinal_classification() {
    // Hành lang 1 ô: hai agent đi ngược chiều -> mọi path tối ưu đều bị ép -> cardinal
    Grid corridor = grid_from({"....."});
    std::vector<Agent> ag = {{corridor.id(0, 0), corridor.id(4, 0)}, {corridor.id(4, 0), corridor.id(0, 0)}};
    std::vector<Path> p = {{0, 1, 2, 3, 4}, {4, 3, 2, 1, 0}};
    MddCardinality cls([&](int a) {
        return build_mdd(corridor, ag[static_cast<size_t>(a)].start, ag[static_cast<size_t>(a)].goal,
                         path_cost(p[static_cast<size_t>(a)]));
    });
    auto c = select_conflict(p, ConflictPolicy::CardinalFirst, std::ref(cls));
    CHECK(c && cls(*c) == Cardinality::Cardinal);

    // Lưới mở 3x3: a0 có nhiều đường tối ưu, a1 đi hành lang trên cùng bắt buộc qua (1,0) lúc t=1
    Grid g = grid_from({"...", "...", "..."});
    Conflict v{0, 1, ConflictType::Vertex, g.id(1, 1), -1, 2};
    Mdd m0 = build_mdd(g, g.id(0, 0), g.id(2, 2), 4);  // level 2 rộng 3 -> không bị ép
    Mdd m1 = build_mdd(g, g.id(1, 0), g.id(1, 2), 2);  // đường thẳng duy nhất qua (1,1) lúc t=1
    Conflict v2{0, 1, ConflictType::Vertex, g.id(1, 1), -1, 1};
    CHECK(classify_with_mdds(v, m0, m1) == Cardinality::NonCardinal);
    CHECK(classify_with_mdds(v2, m0, m1) == Cardinality::SemiCardinal);

    // Conflict ở goal sau khi agent đã tới: agent đó bị ép (cost phải tăng)
    Mdd mg = build_mdd(corridor, corridor.id(0, 0), corridor.id(2, 0), 2);
    Conflict at_goal{0, 1, ConflictType::Vertex, corridor.id(2, 0), -1, 5};
    CHECK(mdd_forces(mg, at_goal, 0));
}

static void test_cardinal_first_prefers_cardinal() {
    // a0, a1: va chạm sớm nhưng non-cardinal; a1, a2 va chạm muộn hơn nhưng cardinal.
    std::vector<Path> p = {{0, 1}, {9, 1, 2}, {3, 2}};
    auto classify = [](const Conflict& c) {
        return (c.a1 == 1 && c.a2 == 2) ? Cardinality::Cardinal : Cardinality::NonCardinal;
    };
    SelectionStats st;
    auto c = select_conflict(p, ConflictPolicy::CardinalFirst, classify, &st);
    CHECK(c && c->a1 == 1 && c->a2 == 2);
    CHECK(st.classified >= 2 && st.cardinal >= 1);
}

static void test_cardinal_early_matches_full() {
    // Dừng sớm ở cardinal đầu tiên phải chọn đúng conflict như khi phân loại hết,
    // và đúng bằng min theo (rank, earlier) trên detect_all.
    unsigned s = 777;
    auto rnd = [&]() { s = s * 1103515245u + 12345u; return (s >> 16) & 0x7fff; };
    int fewer = 0;
    for (int trial = 0; trial < 500; ++trial) {
        std::vector<Path> p(6);
        for (auto& path : p) {
            const int len = 1 + static_cast<int>(rnd() % 7);
            for (int t = 0; t < len; ++t) path.push_back(static_cast<int>(rnd() % 6));
        }
        const unsigned salt = rnd();
        auto classify = [salt](const Conflict& c) {
            const unsigned h = static_cast<unsigned>(c.a1 * 31 + c.a2 * 17 + c.t * 7 + c.v1 * 3) ^ salt;
            return h % 5 == 0 ? Cardinality::Cardinal : h % 5 < 3 ? Cardinality::SemiCardinal : Cardinality::NonCardinal;
        };
        auto rank = [&](const Conflict& c) {
            const Cardinality k = classify(c);
            return k == Cardinality::Cardinal ? 0 : k == Cardinality::SemiCardinal ? 1 : 2;
        };
        SelectionStats se, sf;
        auto early = select_conflict(p, ConflictPolicy::CardinalFirst, classify, &se, true);
        auto full = select_conflict(p, ConflictPolicy::CardinalFirst, classify, &sf);
        auto all = detect_all(p);
        CHECK(sf.classified == static_cast<long long>(all.size()));
        CHECK(se.classified <= sf.classified);
        if (se.classified < sf.classified) ++fewer;
        if (all.empty()) { CHECK(!early && !full); continue; }
        Conflict best = all[0];
        for (auto& c : all)
            if (rank(c) < rank(best) || (rank(c) == rank(best) && earlier(c, best))) best = c;
        CHECK(early && full && *early == best && *full == best);
    }
    CHECK(fewer > 0);  // bộ test phải có ca dừng sớm thật sự
}

// Phần mở rộng: đi dọc một nhánh CT ngẫu nhiên, mỗi bước đổi path một agent. Bảng kế thừa phải
// trùng bảng dò lại từ đầu, và conflict chọn ra phải trùng select_conflict gốc.
static void test_conflict_table_matches_scratch() {
    unsigned seed = 4242;
    auto rnd = [&seed]() { seed = seed * 1103515245u + 12345u; return (seed >> 16) & 0x7fff; };
    auto random_path = [&] {
        Path p;
        const int len = 1 + static_cast<int>(rnd() % 9);
        for (int t = 0; t < len; ++t) p.push_back(static_cast<int>(rnd() % 8));
        return p;
    };
    for (int trial = 0; trial < 200; ++trial) {
        const int k = 2 + static_cast<int>(rnd() % 7);
        std::vector<Path> p;
        std::vector<unsigned> salt;  // đổi path thì loại conflict của agent đó cũng đổi, như MDD thật
        for (int i = 0; i < k; ++i) { p.push_back(random_path()); salt.push_back(rnd()); }
        auto classify = [&](const Conflict& c) {
            const unsigned h = static_cast<unsigned>(c.t * 7 + c.v1 * 3) ^ salt[static_cast<size_t>(c.a1)] ^ (salt[static_cast<size_t>(c.a2)] * 5);
            return h % 5 == 0 ? Cardinality::Cardinal : h % 5 < 3 ? Cardinality::SemiCardinal : Cardinality::NonCardinal;
        };
        for (const bool lazy : {false, true}) {
            ConflictTable table = ConflictTable::from_scratch(p);
            for (int step = 0; step < 12; ++step) {
                const auto want = select_conflict(p, ConflictPolicy::CardinalFirst, classify);
                const auto got = table.select(classify, nullptr, lazy);
                CHECK(want.has_value() == got.has_value() && (!want || *want == *got));
                const int a = static_cast<int>(rnd() % static_cast<unsigned>(k));
                p[static_cast<size_t>(a)] = random_path();
                salt[static_cast<size_t>(a)] = rnd();
                table = ConflictTable::derive(table, p, a);
                const ConflictTable ref = ConflictTable::from_scratch(p);
                bool same = ref.items().size() == table.items().size();
                for (size_t i = 0; same && i < ref.items().size(); ++i) same = ref.items()[i].c == table.items()[i].c;
                CHECK(same);
                int pairs = 0;
                for (int j = 0; j < k; ++j)
                    if (j != a && first_conflict_between(p[static_cast<size_t>(a)], p[static_cast<size_t>(j)], a, j)) ++pairs;
                CHECK(table.pairs_with(a) == pairs);
            }
        }
    }
}

static void test_mdd_reuses_distances() {
    Grid g = grid_from({"....", ".@..", "...."});
    std::vector<int> d(12, 1 << 30);  // khoảng cách tới goal (3,2), tính tay bằng lặp Bellman
    d[static_cast<size_t>(g.id(3, 2))] = 0;
    for (int it = 0; it < 12; ++it)
        for (int v = 0; v < 12; ++v) {
            if (!g.free(v)) continue;
            Vertex nb[4];
            const int n = g.neighbors(v, nb);
            for (int i = 0; i < n; ++i) d[static_cast<size_t>(v)] = std::min(d[static_cast<size_t>(v)], d[static_cast<size_t>(nb[i])] + 1);
        }
    for (int cost = 4; cost < 9; ++cost)
        CHECK(build_mdd(g, g.id(0, 0), g.id(3, 2), cost, {}, &d).levels == build_mdd(g, g.id(0, 0), g.id(3, 2), cost).levels);
}

// ----------------------------------------------------------------- I/O
static void test_read_instance() {
    Instance inst = read_instance(g_data_dir + "/tiny.inst");
    CHECK(inst.grid.width == 5 && inst.grid.height == 4);
    CHECK(inst.agents.size() == 2);
    CHECK(inst.agents[0].start == inst.grid.id(0, 0) && inst.agents[0].goal == inst.grid.id(4, 3));
    CHECK(!inst.grid.free(2, 1));  // ô '@'
    bool threw = false;
    try { read_instance(g_data_dir + "/bad_blocked.inst"); } catch (const std::exception&) { threw = true; }
    CHECK(threw);
}

static void test_path_cost() {
    CHECK(path_cost({5}) == 0);
    CHECK(path_cost({1, 2, 3}) == 2);
    CHECK(path_cost({1, 2, 3, 3, 3}) == 2);   // wait sau goal không tính
    CHECK(path_cost({3, 2, 3}) == 2);         // rời goal rồi quay lại: tính tới lần đến cuối
    CHECK(path_cost({1, 1, 2}) == 2);         // wait trước goal có tính
}

int main(int argc, char** argv) {
    if (argc > 1) g_data_dir = argv[1];
    const std::vector<std::pair<const char*, std::function<void()>>> tests = {
        {"vertex_conflict", test_vertex_conflict},
        {"edge_swap", test_edge_swap},
        {"following_is_not_conflict", test_following_is_not_conflict},
        {"stay_at_target", test_stay_at_target},
        {"wait_then_swap_not_edge", test_wait_then_swap_not_edge},
        {"start_collision_t0", test_start_collision_t0},
        {"detect_all_and_count", test_detect_all_and_count},
        {"first_vs_earliest", test_first_vs_earliest},
        {"earliest_matches_bruteforce", test_earliest_matches_bruteforce},
        {"mdd_open_grid", test_mdd_open_grid},
        {"mdd_constraints", test_mdd_constraints},
        {"cardinal_classification", test_cardinal_classification},
        {"cardinal_first_prefers_cardinal", test_cardinal_first_prefers_cardinal},
        {"cardinal_early_matches_full", test_cardinal_early_matches_full},
        {"conflict_table_matches_scratch", test_conflict_table_matches_scratch},
        {"mdd_reuses_distances", test_mdd_reuses_distances},
        {"read_instance", test_read_instance},
        {"path_cost", test_path_cost},
    };
    for (auto& [name, fn] : tests) {
        const int before = g_fail;
        try { fn(); } catch (const std::exception& e) { ++g_fail; std::printf("  EXCEPTION %s\n", e.what()); }
        std::printf("[%s] %s\n", g_fail == before ? " OK " : "FAIL", name);
    }
    std::printf("\n%d checks passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}
