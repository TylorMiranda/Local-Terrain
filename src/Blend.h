#pragma once

#include "RegionMap.h"

// Feeds the blend shader: the region map and the second and third stone of whatever is being drawn.
namespace Blend
{
	inline constexpr std::uint32_t kNone = 31;

	// Lower five bits each: stone A, B, C. Carried to the shader in the material's envmap scale.
	inline constexpr float kCodeBase = 1000.0f;
	[[nodiscard]] inline std::uint32_t Pack(std::uint32_t a, std::uint32_t b, std::uint32_t c) { return a | (b << 5) | (c << 10); }

	// False when the installed Lighting.hlsl has no Local Terrain calls in it.
	[[nodiscard]] bool ShaderInstalled();
	void Init(const RegionMap& a_map);

	// Loads a region's three textures and keeps them while they are being drawn.
	void Require(std::uint32_t a_region, RE::BSTextureSet* a_textures);
}
