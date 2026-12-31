// g++ -std=c++20 -Isrc tests/RegionMapTest.cpp -o t && ./t dist/SKSE/Plugins/LocalTerrain/Tamriel.ltmap
#include "RegionMap.h"
#include <cstdio>
#include <cstdlib>
#include <cmath>
int main(int, char** v)
{
	RegionMap m;
	if (!m.Load(v[1])) return puts("load failed"), 1;
	struct { int x, y; const char* id; } cases[] = { { 4, -3, "whiterun_plain" }, { -24, -5, "karth_canyonlands" }, { 32, -4, "aalto_travertine" }, { 12, 2, "yorgrim_basalt" },
		{ 8, 25, "dawnstar_orebelt" }, { 26, 25, "winterhold_shelf" }, { 13, -9, "throat_nunatak" }, { -8, -22, "jerall_piedmont" }, { -16, 25, "haafingar_coast" } };
	int bad = 0;
	for (auto& c : cases) {
		auto s = m.At((c.x + .5f) * 4096, (c.y + .5f) * 4096);
		auto got = s ? m.names[s->region[0]] : "none";
		if (got != c.id) bad++, printf("cell %d,%d: %s, wanted %s\n", c.x, c.y, got.c_str(), c.id);
	}
	RegionMap::Sample half{ { 1, 2, 255, 255 }, { 155, 100, 0, 0 } };
	int ones = 0;
	for (std::uint32_t i = 0; i < 100000; ++i) ones += RegionMap::Pick(half, 0x10000 + i * 7) == 1;
	printf("pick share %.3f, expected %.3f\n", ones / 1e5, 155 / 255.);
	if (std::abs(ones / 1e5 - 155 / 255.) > .01 || m.At(1e9f, 0) || m.At(-1e9f, 0)) bad++;
	auto a = m.Around(28.5f * 4096, 1.5f * 4096, 4000);
	float t = 0;
	for (auto& [id, share] : a) t += share, printf("around the Aalto border: %s %.2f\n", m.names[id].c_str(), share);
	if (a.size() < 2 || std::abs(t - 1) > .001 || !std::is_sorted(a.begin(), a.end(), [](auto& x, auto& y) { return x.second > y.second; })) bad++;
	std::vector<std::uint32_t> px;
	std::uint32_t w = 0, h = 0;
	m.Export(px, w, h);
	float info[3];
	std::memcpy(info, &px[size_t(w) * (h - 1) * 2], 12);
	// read one spot the way the shader does
	int tx = int((32.5f * 4096 - info[0]) / info[2]), ty = int((info[1] - -3.5f * 4096) / info[2]);
	if (m.names[px[(size_t(ty) * w + tx) * 2] & 255] != "aalto_travertine") bad++, puts("exported map disagrees");
	printf("%d failures\n", bad);
	return bad;
}
