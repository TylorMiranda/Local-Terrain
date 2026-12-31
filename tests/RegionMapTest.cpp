// g++ -std=c++20 -Isrc tests/RegionMapTest.cpp -o t && ./t dist/SKSE/Plugins/LocalTerrain/Tamriel.ltmap
#include "RegionMap.h"
#include <cstdio>
#include <cstdlib>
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
	printf("%d failures\n", bad);
	return bad;
}
