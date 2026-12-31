#include "Settings.h"

namespace
{
	std::string Clean(std::string s)
	{
		const auto first = s.find_first_not_of(" \t\r\n");
		if (first == std::string::npos) {
			return {};
		}
		s = s.substr(first, s.find_last_not_of(" \t\r\n") - first + 1);
		std::ranges::transform(s, s.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
		return s;
	}
}

void Settings::Load()
{
	stone = { "mountainslab01", "mountainslab02", "rocks01" };

	constexpr auto path = "Data/SKSE/Plugins/LocalTerrain.ini";
	std::ifstream file(path);
	if (!file.is_open()) {
		logs::warn("{} not found, using defaults", path);
		return;
	}
	std::string section;
	for (std::string line; std::getline(file, line);) {
		line = Clean(line.substr(0, line.find(';')));
		if (line.empty()) {
			continue;
		}
		if (line.front() == '[') {
			section = line.substr(1, line.find(']') - 1);
			continue;
		}
		const auto eq = line.find('=');
		if (eq == std::string::npos) {
			continue;
		}
		const auto key = Clean(line.substr(0, eq));
		const auto value = Clean(line.substr(eq + 1));
		if (section == "scale") {
			const float v = std::strtof(value.c_str(), nullptr);
			if (v > 0.01f && v < 100.0f) {
				uvScale[key] = v;
			}
		} else if (key == "benabled") {
			enabled = value != "0";
		} else if (key == "bparallax") {
			parallax = value != "0";
		} else if (key == "bblend") {
			blend = value != "0";
		} else if (key == "sstonetextures") {
			stone.clear();
			for (std::size_t p = 0; p <= value.size();) {
				const auto c = (std::min)(value.find(',', p), value.size());
				if (auto name = Clean(value.substr(p, c - p)); !name.empty()) {
					stone.push_back(std::move(name));
				}
				p = c + 1;
			}
		}
	}
}
