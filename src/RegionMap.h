#pragma once
// Region weights for one worldspace, written by tools/map/pack_ltmap.py. No engine types, so tests can use it.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>

class RegionMap
{
public:
	static constexpr std::uint8_t kNone = 255;
	struct Sample
	{
		std::array<std::uint8_t, 4> region{ kNone, kNone, kNone, kNone };
		std::array<std::uint8_t, 4> weight{};  // strongest first, sums to 255
	};

	bool Load(const char* a_path)
	{
		std::ifstream f(a_path, std::ios::binary);
		char magic[4]{};
		std::int32_t h[7]{};  // west, south, east, north cell; width; height; region count
		if (!f.read(magic, 4) || std::memcmp(magic, "LTM1", 4) != 0 || !f.read(reinterpret_cast<char*>(h), sizeof(h))) {
			return false;
		}
		if (h[4] <= 0 || h[5] <= 0 || h[4] > 8192 || h[5] > 8192 || h[6] <= 0 || h[6] > 254) {
			return false;
		}
		west = h[0];
		north = h[3];
		width = h[4];
		height = h[5];
		unitsPerPixel = 4096.0f * static_cast<float>(h[2] - h[0] + 1) / static_cast<float>(width);
		names.clear();
		for (int i = 0; i < h[6]; ++i) {
			char name[33]{};
			f.read(name, 32);
			names.emplace_back(name);
		}
		pixels.resize(static_cast<std::size_t>(width) * height);
		static_assert(sizeof(Sample) == 8);
		return static_cast<bool>(f.read(reinterpret_cast<char*>(pixels.data()), static_cast<std::streamsize>(pixels.size() * sizeof(Sample))));
	}

	[[nodiscard]] const Sample* At(float a_x, float a_y) const
	{
		const float px = (a_x - static_cast<float>(west) * 4096.0f) / unitsPerPixel;
		const float py = (static_cast<float>(north + 1) * 4096.0f - a_y) / unitsPerPixel;
		if (!(px >= 0.0f && py >= 0.0f && px < static_cast<float>(width) && py < static_cast<float>(height))) {
			return nullptr;
		}
		return &pixels[static_cast<std::size_t>(py) * width + static_cast<std::size_t>(px)];
	}

	// The same object always gets the same answer. Odds follow the weights, so a border fades object by object.
	[[nodiscard]] static std::uint8_t Pick(const Sample& a_sample, std::uint32_t a_formID)
	{
		std::uint32_t h = a_formID * 2654435761u;
		h ^= h >> 15;
		h *= 2246822519u;
		h ^= h >> 13;
		int roll = static_cast<int>(h % 255u);
		for (std::size_t i = 0; i < 4; ++i) {
			roll -= a_sample.weight[i];
			if (roll < 0) {
				return a_sample.region[i];
			}
		}
		return a_sample.region[0];
	}

	std::vector<std::string> names;

private:
	std::vector<Sample> pixels;
	int west{ 0 }, north{ 0 }, width{ 0 }, height{ 0 };
	float unitsPerPixel{ 512.0f };
};
