#include "StoneSwap.h"

#include "Blend.h"
#include "RegionMap.h"
#include "Settings.h"

namespace
{
	constexpr RE::FormID kTamriel = 0x3C;

	struct Region
	{
		std::string id;
		RE::NiPointer<RE::BSTextureSet> textures;
		float uvScale{ 1.0f };
	};

	RegionMap map;
	std::vector<Region> regions;  // same order as map.names; textures is null when that stone isn't installed
	// Aetherius reads surface type from words in the path: "landscape" and "rocks" make these stone.
	const std::string kFolder = "textures\\landscape\\rocks\\LocalTerrain\\";
	std::atomic_bool ready{ false };
	bool blending{ false };

	struct Choice
	{
		const Region* region{ nullptr };
		std::uint32_t code{ 0 };  // stones for the blend shader, 0 when it is off
	};

	std::atomic_uint32_t objects{ 0 }, surfaces{ 0 }, shared{ 0 }, failed{ 0 };

	// "textures\pbr\landscape\mountains\MountainSlab02.dds" -> "mountainslab02"
	std::string FileStem(const char* a_path)
	{
		std::string s = a_path ? a_path : "";
		if (const auto slash = s.find_last_of("\\/"); slash != std::string::npos) {
			s.erase(0, slash + 1);
		}
		if (const auto dot = s.find_last_of('.'); dot != std::string::npos) {
			s.erase(dot);
		}
		std::ranges::transform(s, s.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
		return s;
	}

	bool TextureExists(const std::string& a_path)
	{
		RE::BSResourceNiBinaryStream stream(a_path);
		return stream.good();
	}

	Choice Choose(RE::TESObjectREFR* a_ref)
	{
		auto world = a_ref->GetWorldspace();
		// City worldspaces (Whiterun, Solitude...) share Tamriel's coordinates.
		for (int i = 0; world && world->parentWorld && i < 8; ++i) {
			world = world->parentWorld;
		}
		if (!world || world->GetFormID() != kTamriel) {
			return {};
		}
		const auto usable = [](std::uint8_t a_id) { return a_id < regions.size() && regions[a_id].textures; };
		if (blending) {
			// Every region the object reaches into, strongest first. The shader works out who wins where.
			const auto lo = a_ref->GetBoundMin(), hi = a_ref->GetBoundMax();
			const float x = (std::max)(std::abs(lo.x), std::abs(hi.x)), y = (std::max)(std::abs(lo.y), std::abs(hi.y)), z = (std::max)(std::abs(lo.z), std::abs(hi.z));
			const float radius = (std::min)(std::sqrt(x * x + y * y + z * z) * a_ref->GetScale(), 12000.0f);
			const auto around = map.Around(a_ref->GetPositionX(), a_ref->GetPositionY(), radius);
			if (around.empty() || !usable(around[0].first)) {
				return {};
			}
			std::array ids{ static_cast<std::uint32_t>(around[0].first), Blend::kNone, Blend::kNone };
			for (std::size_t i = 1, n = 1; i < around.size() && n < 3; ++i) {
				if (around[i].second > 0.002f && usable(around[i].first)) {
					ids[n++] = around[i].first;
				}
			}
			for (std::size_t i = 1; i < 3; ++i) {
				if (ids[i] != Blend::kNone) {
					Blend::Require(ids[i], regions[ids[i]].textures.get());
				}
			}
			return { &regions[ids[0]], Blend::Pack(ids[0], ids[1], ids[2]) };
		}
		const auto sample = map.At(a_ref->GetPositionX(), a_ref->GetPositionY());
		if (!sample) {
			return {};
		}
		const auto pick = RegionMap::Pick(*sample, a_ref->GetFormID());
		return usable(pick) ? Choice{ &regions[pick], 0 } : Choice{};
	}

	void SwapSurface(RE::BSGeometry* a_geometry, const Choice& a_choice)
	{
		const Region& a_region = *a_choice.region;
		using Flag = RE::BSShaderProperty::EShaderPropertyFlag8;
		using Texture = RE::BSTextureSet::Texture;

		const auto property = a_geometry->lightingShaderProp_cast();
		const auto old = property ? static_cast<RE::BSLightingShaderMaterialBase*>(property->material) : nullptr;
		if (!old || !old->textureSet) {
			return;
		}
		const auto stem = FileStem(old->textureSet->GetTexturePath(Texture::kDiffuse));
		const auto& stone = Settings::Get().stone;
		if (std::ranges::find(stone, stem) == stone.end()) {
			// Our own texture on an object that hasn't been processed means the engine shares this property between objects.
			if (stem != a_region.id && std::ranges::any_of(regions, [&](const Region& r) { return r.id == stem; })) {
				++shared;
			} else {
				return;
			}
		}

		// Depth goes through "complex material": an environment map surface whose mask is black with height in its alpha.
		// The plain parallax type would share a texture slot with Skyrim's projected snow, and mountains would lose their snow texture.
		const bool parallax = Settings::Get().parallax;
		const auto fresh = RE::BSLightingShaderMaterialBase::CreateMaterial(
			parallax ? RE::BSShaderMaterial::Feature::kEnvironmentMap : RE::BSShaderMaterial::Feature::kDefault);
		if (!fresh) {
			++failed;
			return;
		}
		fresh->textureSetLock = 0;  // garbage here would spin the engine's texture load forever
		fresh->CopyBaseMembers(old);

		// True PBR (from PGPatcher and similar) reuses shader flags and specular fields for its own data. Undo that.
		const bool wasPBR = property->flags.any(RE::BSShaderProperty::EShaderPropertyFlag::kMenuScreen);
		if (wasPBR) {
			fresh->specularColor = RE::NiColor(1.0f, 1.0f, 1.0f);
			fresh->specularColorScale = 1.0f;
			fresh->specularPower = 30.0f;
			fresh->subSurfaceLightRolloff = 0.0f;
			fresh->rimLightPower = 0.0f;
			fresh->refractionPower = 0.0f;
			fresh->materialAlpha = 1.0f;
		}
		fresh->ClearTextures();
		fresh->OnLoadTextureSet(0, a_region.textures.get());
		fresh->textureSet = a_region.textures;
		for (auto i : { 0, 1 }) {
			fresh->texCoordScale[i].x *= a_region.uvScale;
			fresh->texCoordScale[i].y *= a_region.uvScale;
		}

		bool good = fresh->diffuseTexture && fresh->normalTexture;
		if (parallax) {
			const auto env = static_cast<RE::BSLightingShaderMaterialEnvmap*>(fresh);
			env->envMapScale = a_choice.code ? Blend::kCodeBase + static_cast<float>(a_choice.code) : 1.0f;
			// The engine pools equal materials. A sliver of difference it surely compares keeps different stone pairs apart.
			fresh->specularPower += static_cast<float>(a_choice.code) * 2e-5f;
			good = good && env->envTexture && env->envMaskTexture;
		}
		if (good) {
			property->SetMaterial(fresh, true);  // the engine keeps its own pooled copy
			for (const auto flag : { Flag::kParallax, Flag::kParallaxOcclusion, Flag::kMultiLayerParallax, Flag::kGlowMap }) {
				property->SetFlags(flag, false);
			}
			if (wasPBR) {
				for (const auto flag : { Flag::kMenuScreen, Flag::kVertexLighting, Flag::kSoftLighting, Flag::kRimLighting,
						 Flag::kBackLighting, Flag::kAnisotropicLighting, Flag::kEffectLighting, Flag::kFitSlope }) {
					property->SetFlags(flag, false);
				}
			}
			property->SetFlags(Flag::kEnvMap, parallax);
			property->SetupGeometry(a_geometry);
			property->FinishSetupGeometry(a_geometry);
			++surfaces;
		} else if (failed++ < 5) {
			logs::error("textures for {} did not load", a_region.id);
		}

		const auto heap = RE::MemoryManager::GetSingleton()->GetThreadScrapHeap();
		fresh->~BSLightingShaderMaterialBase();
		heap->Deallocate(fresh);
	}

	void Process(RE::TESObjectREFR* a_ref, RE::NiAVObject* a_root)
	{
		const auto base = a_ref->GetBaseObject();
		if (!base || !(base->Is(RE::FormType::Static) || base->Is(RE::FormType::MovableStatic))) {
			return;
		}
		const auto choice = Choose(a_ref);
		if (!choice.region) {
			return;
		}
		const auto before = surfaces.load();
		RE::BSVisit::TraverseScenegraphGeometries(a_root, [&](RE::BSGeometry* a_geometry) {
			SwapSurface(a_geometry, choice);
			return RE::BSVisit::BSVisitControl::kContinue;
		});
		if (surfaces.load() != before) {
			if (const auto n = ++objects; n <= 5 || n % 500 == 0) {
				logs::info("{} objects, {} surfaces changed ({} shared, {} failed). Last: {:08X} in {}", n, surfaces.load(), shared.load(),
					failed.load(), a_ref->GetFormID(), choice.region->id);
			}
		}
	}

	struct Load3D
	{
		static RE::NiAVObject* thunk(RE::TESObjectREFR* a_this, bool a_background)
		{
			const auto root = func(a_this, a_background);
			if (root && ready) {
				Process(a_this, root);
			}
			return root;
		}
		static inline REL::Relocation<decltype(thunk)> func;
	};
}

void StoneSwap::Init()
{
	constexpr auto path = "Data/SKSE/Plugins/LocalTerrain/Tamriel.ltmap";
	if (!map.Load(path)) {
		logs::error("could not read {}", path);
		return;
	}
	int installed = 0;
	for (const auto& id : map.names) {
		auto& region = regions.emplace_back();
		region.id = id;
		if (const auto it = Settings::Get().uvScale.find(id); it != Settings::Get().uvScale.end()) {
			region.uvScale = it->second;
		}
		const auto stem = kFolder + id;
		if (!TextureExists(stem + ".dds")) {
			continue;
		}
		const auto set = RE::BSShaderTextureSet::Create();
		if (!set) {
			continue;
		}
		using Texture = RE::BSTextureSet::Texture;
		set->SetTexturePath(Texture::kDiffuse, (stem + ".dds").c_str());
		set->SetTexturePath(Texture::kNormal, (stem + "_n.dds").c_str());
		set->SetTexturePath(Texture::kEnvironment, (kFolder + "black_cube.dds").c_str());
		set->SetTexturePath(Texture::kEnvironmentMask, (stem + "_m.dds").c_str());
		region.textures = RE::NiPointer<RE::BSTextureSet>(set);
		++installed;
		logs::info("stone installed: {}", id);
	}
	logs::info("{} of {} regions have stone installed", installed, regions.size());
	if (Settings::Get().blend && Settings::Get().parallax && installed > 1) {
		blending = Blend::ShaderInstalled();
		if (blending) {
			Blend::Init(map);
		} else {
			logs::info("blend: Aetherius's Lighting.hlsl with Local Terrain's changes is not active, so each object keeps one stone");
		}
	}
	ready = installed > 0;
}

void StoneSwap::Install()
{
	REL::Relocation<std::uintptr_t> vtbl{ RE::VTABLE_TESObjectREFR[0] };
	Load3D::func = vtbl.write_vfunc(0x6A, Load3D::thunk);
	logs::info("hooked TESObjectREFR::Load3D");
}
