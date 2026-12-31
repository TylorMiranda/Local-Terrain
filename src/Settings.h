#pragma once

struct Settings
{
	static Settings& Get()
	{
		static Settings s;
		return s;
	}
	void Load();

	bool enabled{ true };
	bool parallax{ true };
	bool blend{ true };
	std::vector<std::string> stone;                   // diffuse file names to replace, lower case, no extension
	std::unordered_map<std::string, float> uvScale;   // region id -> texture repeats per original repeat
};
