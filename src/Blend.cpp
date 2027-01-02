#include "Blend.h"

#include <chrono>
#include <d3d11.h>

namespace
{
	using Clock = std::chrono::steady_clock;

	struct Stone
	{
		RE::NiPointer<RE::BSTextureSet> set;
		std::array<RE::NiPointer<RE::NiSourceTexture>, 3> textures;  // color, normal, mask
		Clock::time_point used{};
	};

	std::mutex lock;
	std::array<Stone, Blend::kNone> stones;
	std::atomic_uint32_t reload{ 0 };  // bit per region that was drawn after being dropped
	std::vector<std::uint32_t> mapPixels;
	UINT mapWidth{ 0 }, mapHeight{ 0 };
	ID3D11ShaderResourceView* mapView{ nullptr };
	std::atomic_bool active{ false };

	ID3D11DeviceContext* Context()
	{
		const auto renderer = RE::BSGraphics::Renderer::GetSingleton();
		return renderer ? reinterpret_cast<ID3D11DeviceContext*>(renderer->GetRuntimeData().context) : nullptr;
	}

	void CreateMap(ID3D11DeviceContext* a_context)
	{
		ID3D11Device* device = nullptr;
		a_context->GetDevice(&device);
		if (!device) {
			return;
		}
		D3D11_TEXTURE2D_DESC desc{};
		desc.Width = mapWidth;
		desc.Height = mapHeight;
		desc.MipLevels = desc.ArraySize = 1;
		desc.Format = DXGI_FORMAT_R32G32_UINT;
		desc.SampleDesc.Count = 1;
		desc.Usage = D3D11_USAGE_IMMUTABLE;
		desc.BindFlags = D3D11_BIND_SHADER_RESOURCE;
		const D3D11_SUBRESOURCE_DATA data{ mapPixels.data(), mapWidth * 8, 0 };
		ID3D11Texture2D* texture = nullptr;
		if (SUCCEEDED(device->CreateTexture2D(&desc, &data, &texture))) {
			if (FAILED(device->CreateShaderResourceView(texture, nullptr, &mapView))) {
				mapView = nullptr;
			}
			texture->Release();
		}
		device->Release();
		if (mapView) {
			logs::info("blend: region map is on the GPU");
		} else {
			logs::error("blend: could not create the region map texture, blending is off");
			active = false;
		}
	}

	void Load(std::uint32_t a_region)
	{
		RE::NiPointer<RE::BSTextureSet> set;
		{
			std::scoped_lock l(lock);
			set = stones[a_region].set;
		}
		if (!set) {
			return;
		}
		using Texture = RE::BSTextureSet::Texture;
		std::array<RE::NiPointer<RE::NiSourceTexture>, 3> loaded;
		set->SetTexture(Texture::kDiffuse, loaded[0]);
		set->SetTexture(Texture::kNormal, loaded[1]);
		set->SetTexture(Texture::kEnvironmentMask, loaded[2]);
		std::scoped_lock l(lock);
		stones[a_region].textures = loaded;
		stones[a_region].used = Clock::now();
		if (!loaded[0] || !loaded[1] || !loaded[2]) {
			logs::error("blend: textures for region {} did not load", a_region);
		}
	}

	// Drops stones that haven't been on screen for five minutes, so a long trip doesn't pile up all of them in video memory.
	void DropUnused()
	{
		const auto now = Clock::now();
		std::array<std::array<RE::NiPointer<RE::NiSourceTexture>, 3>, Blend::kNone> dropped;
		{
			std::scoped_lock l(lock);
			for (std::size_t i = 0; i < stones.size(); ++i) {
				if (stones[i].textures[0] && now - stones[i].used > std::chrono::minutes(5)) {
					dropped[i].swap(stones[i].textures);
				}
			}
		}
	}

	ID3D11ShaderResourceView* View(const RE::NiPointer<RE::NiSourceTexture>& a_texture)
	{
		return a_texture && a_texture->rendererTexture ? reinterpret_cast<ID3D11ShaderResourceView*>(a_texture->rendererTexture->resourceView) : nullptr;
	}

	void Bind(std::uint32_t a_code)
	{
		const auto context = Context();
		if (!context) {
			return;
		}
		if (!mapView) {
			CreateMap(context);
			if (!mapView) {
				return;
			}
		}
		const std::array ids{ (a_code >> 5) & 31u, (a_code >> 10) & 31u };
		std::array<std::array<ID3D11ShaderResourceView*, 3>, 2> views{};
		{
			std::scoped_lock l(lock);
			for (std::size_t i = 0; i < 2; ++i) {
				if (ids[i] >= stones.size()) {
					continue;
				}
				auto& stone = stones[ids[i]];
				stone.used = Clock::now();
				if (!stone.textures[0]) {
					if (stone.set && !(reload.fetch_or(1u << ids[i]) & (1u << ids[i]))) {
						SKSE::GetTaskInterface()->AddTask([id = ids[i]] {
							Load(id);
							reload.fetch_and(~(1u << id));
						});
					}
					continue;
				}
				// All three or none: the shader treats an empty mask as "stone not there".
				const std::array v{ View(stone.textures[0]), View(stone.textures[1]), View(stone.textures[2]) };
				if (v[0] && v[1] && v[2]) {
					views[i] = v;
				}
			}
			// Slots no other pixel shader in Aetherius or the game uses. Must match LocalTerrain.hlsli.
			context->PSSetShaderResources(29, 1, &mapView);
			context->PSSetShaderResources(32, 3, views[0].data());
			context->PSSetShaderResources(100, 2, views[1].data());
			context->PSSetShaderResources(105, 1, &views[1][2]);
		}
	}

	struct SetupMaterial
	{
		static void thunk(RE::BSShader* a_this, const RE::BSShaderMaterial* a_material)
		{
			func(a_this, a_material);
			if (!active || !a_material || a_material->GetFeature() != RE::BSShaderMaterial::Feature::kEnvironmentMap) {
				return;
			}
			const float scale = static_cast<const RE::BSLightingShaderMaterialEnvmap*>(a_material)->envMapScale;
			if (scale > Blend::kCodeBase - 0.5f && scale < Blend::kCodeBase + 32768.0f) {
				if (const auto code = static_cast<std::uint32_t>(scale - Blend::kCodeBase + 0.5f); ((code >> 5) & 31u) != Blend::kNone) {
					Bind(code);
				}
			}
		}
		static inline REL::Relocation<decltype(thunk)> func;
	};
}

bool Blend::ShaderInstalled()
{
	std::ifstream shader("Data/Shaders/Lighting.hlsl"), include("Data/Shaders/LocalTerrain/LocalTerrain.hlsli");
	if (!shader.is_open() || !include.is_open()) {
		return false;
	}
	for (std::string line; std::getline(shader, line);) {
		if (line.find("LocalTerrain::Setup") != std::string::npos) {
			return true;
		}
	}
	return false;
}

void Blend::Init(const RegionMap& a_map)
{
	a_map.Export(mapPixels, mapWidth, mapHeight);
	REL::Relocation<std::uintptr_t> vtbl{ RE::VTABLE_BSLightingShader[0] };
	SetupMaterial::func = vtbl.write_vfunc(0x4, SetupMaterial::thunk);
	active = true;
	logs::info("blend: on, region map {}x{}", mapWidth, mapHeight);
}

void Blend::Require(std::uint32_t a_region, RE::BSTextureSet* a_textures)
{
	if (a_region >= stones.size()) {
		return;
	}
	bool load = false;
	{
		std::scoped_lock l(lock);
		auto& stone = stones[a_region];
		if (!stone.set) {
			stone.set = RE::NiPointer<RE::BSTextureSet>(a_textures);
		}
		stone.used = Clock::now();
		load = !stone.textures[0];
	}
	if (load) {
		Load(a_region);
	}
	static std::atomic_uint32_t calls{ 0 };
	if (++calls % 256 == 0) {
		DropUnused();
	}
}
