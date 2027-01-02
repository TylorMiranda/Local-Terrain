#ifndef LOCAL_TERRAIN_HLSLI
#define LOCAL_TERRAIN_HLSLI
// Local Terrain: fades one region's stone into the next across a single object.
// The plugin marks its materials by envmap scale (1000 + A + 32 B + 1024 C; the mask is black, so the scale has no visual effect)
// and binds stones B and C. Stone A is the material's own texture set. Lighting.hlsl gets its calls from tools/patch_aetherius.py.

namespace LocalTerrain
{
	Texture2D<uint2> RegionMap : register(t29);  // x: four region ids, y: four weights. Last row holds west, north, units per texel
	Texture2D<float4> ColorB : register(t32);
	Texture2D<float4> NormalB : register(t33);
	Texture2D<float4> MaskB : register(t34);
	Texture2D<float4> ColorC : register(t100);
	Texture2D<float4> NormalC : register(t101);
	Texture2D<float4> MaskC : register(t105);

	static const float CodeBase = 1000.0;
	static const uint None = 31;
	static const float OutcropAmount = 1.1;  // how far big outcrops and tongues reach across the border
	static const float ReliefAmount = 0.45;   // how much high rock wins over low rock
	static const float EdgeSoftness = 0.10;

	static bool Active = false;
	static float3 Macro = float3(1, 0, 0);   // region shares at this spot
	static float3 March = float3(1, 0, 0);   // shares used while tracing depth
	static float3 Weight = float3(1, 0, 0);  // final shares, after relief
	static float3 Outcrop = 0.5;
	static float2 Dx = 0;
	static float2 Dy = 0;

	uint Hash(uint3 v)
	{
		uint h = v.x * 0x8da6b343u ^ v.y * 0xd8163841u ^ v.z * 0xcb1ab31fu;
		h ^= h >> 15;
		h *= 0x2c1b3c6du;
		h ^= h >> 12;
		h *= 0x297a2d39u;
		return h ^ (h >> 15);
	}

	float ValueNoise(float3 p, uint seed)
	{
		p.x += seed * 101.0;
		int3 c = (int3)floor(p);
		float3 f = p - c;
		f = f * f * (3.0 - 2.0 * f);
		float4 z0, z1;
		[unroll] for (uint i = 0; i < 4; ++i)
		{
			int3 o = int3(i & 1, i >> 1, 0);
			z0[i] = (Hash(asuint(c + o)) & 0xffffu) / 65535.0;
			z1[i] = (Hash(asuint(c + o + int3(0, 0, 1))) & 0xffffu) / 65535.0;
		}
		float4 z = lerp(z0, z1, f.z);
		return lerp(lerp(z.x, z.y, f.x), lerp(z.z, z.w, f.x), f.y);
	}

	// Seeded by region, not by object, so neighbouring objects agree on where the outcrops are.
	float OutcropNoise(float3 p, uint seed)
	{
		return ValueNoise(p / 900.0, seed) * 0.55 + ValueNoise(p / 310.0, seed + 40u) * 0.3 + ValueNoise(p / 90.0, seed + 80u) * 0.15;
	}

	float3 Shares(uint2 texel, uint3 ids)
	{
		float3 result = 0;
		[unroll] for (uint i = 0; i < 4; ++i)
		{
			uint id = (texel.x >> (i * 8)) & 255u;
			result += (id == ids) * float(((texel.y >> (i * 8)) & 255u) / 255.0);
		}
		return result;
	}

	float3 Resolve(float3 relief, float softness)
	{
		float3 gate = saturate(Macro * 4.0) * saturate((1.0 - Macro) * 4.0);
		float3 score = Macro + ((Outcrop - 0.5) * OutcropAmount + (relief - 0.5) * ReliefAmount) * gate;
		score = Macro > 0.001 ? score : -10.0;
		float3 b = max(score - max(score.x, max(score.y, score.z)) + softness, 0.0);
		return b / (b.x + b.y + b.z);
	}

	void Setup(float envmapScale, float3 worldPosition, float2 uv, SamplerState samp)
	{
		Dx = ddx(uv);
		Dy = ddy(uv);
		[branch] if (envmapScale > CodeBase - 0.5)
		{
			uint code = (uint)(envmapScale - CodeBase + 0.5);
			uint3 ids = uint3(code, code >> 5, code >> 10) & 31u;
			uint width, height;
			RegionMap.GetDimensions(width, height);
			[branch] if (ids.y != None && height > 2)
			{
				float4 info = asfloat(uint4(RegionMap.Load(int3(0, height - 1, 0)), RegionMap.Load(int3(1, height - 1, 0))));
				float2 p = float2(worldPosition.x - info.x, info.y - worldPosition.y) / info.z - 0.5;
				p = clamp(p, 0.0, float2(width, height - 1) - 1.01);
				int2 c = (int2)p;
				float2 f = p - c;
				float3 m = lerp(
					lerp(Shares(RegionMap.Load(int3(c, 0)), ids), Shares(RegionMap.Load(int3(c + int2(1, 0), 0)), ids), f.x),
					lerp(Shares(RegionMap.Load(int3(c + int2(0, 1), 0)), ids), Shares(RegionMap.Load(int3(c + int2(1, 1), 0)), ids), f.x), f.y);
				// A stone that isn't loaded reads as zero. Give its share to the others.
				m.y *= MaskB.SampleLevel(samp, uv, 15).w > 0.0;
				m.z *= (ids.z != None) && MaskC.SampleLevel(samp, uv, 15).w > 0.0;
				float sum = m.x + m.y + m.z;
				Macro = sum > 0.001 ? m / sum : float3(1, 0, 0);
				[branch] if (Macro.x < 0.999)
				{
					Active = true;
					Outcrop.x = OutcropNoise(worldPosition, ids.x);
					Outcrop.y = OutcropNoise(worldPosition, ids.y);
					[branch] if (Macro.z > 0.001)
						Outcrop.z = OutcropNoise(worldPosition, ids.z);
					March = Weight = Resolve(0.5, 0.25);
				}
			}
		}
	}

	// Depth of the blended surface. a: stone A's height at the same spot
	float Height(float a, SamplerState samp, float2 uv, float mip)
	{
		[branch] if (Active)
		{
			a *= March.x;
			[branch] if (March.y > 0.0)
				a += March.y * MaskB.SampleLevel(samp, uv, mip).w;
			[branch] if (March.z > 0.0)
				a += March.z * MaskC.SampleLevel(samp, uv, mip).w;
		}
		return a;
	}

	// Call once the depth-shifted uv is known.
	void Finish(Texture2D<float4> maskA, SamplerState samp, float2 uv)
	{
		[branch] if (Active)
			Weight = Resolve(float3(maskA.SampleGrad(samp, uv, Dx, Dy).w, MaskB.SampleGrad(samp, uv, Dx, Dy).w, MaskC.SampleGrad(samp, uv, Dx, Dy).w), EdgeSoftness);
	}

	float3 Average(Texture2D<float4> tex, SamplerState samp, bool pbr)
	{
		return Color::DiffuseToWorking(tex.SampleLevel(samp, 0.5, 12), pbr).rgb;
	}

	float4 BlendColor(float4 a, Texture2D<float4> colorA, SamplerState samp, float2 uv, float mipBias, bool pbr)
	{
		[branch] if (Active)
		{
			float2 dx = Dx * exp2(mipBias), dy = Dy * exp2(mipBias);
			// Through the band every stone drifts toward the local mix of colors, so contrast eases in instead of starting at a line.
			float3 meanA = Average(colorA, samp, pbr), meanB = Average(ColorB, samp, pbr), meanC = Average(ColorC, samp, pbr);
			float3 mix = meanA * Macro.x + meanB * Macro.y + meanC * Macro.z;
			float drift = 0.5 * saturate(2.0 * (1.0 - max(Macro.x, max(Macro.y, Macro.z))));
			float3 result = Weight.x * a.rgb * lerp(1.0, mix / max(meanA, 0.01), drift);
			[branch] if (Weight.y > 0.0)
				result += Weight.y * Color::DiffuseToWorking(ColorB.SampleGrad(samp, uv, dx, dy), pbr).rgb * lerp(1.0, mix / max(meanB, 0.01), drift);
			[branch] if (Weight.z > 0.0)
				result += Weight.z * Color::DiffuseToWorking(ColorC.SampleGrad(samp, uv, dx, dy), pbr).rgb * lerp(1.0, mix / max(meanC, 0.01), drift);
			a.rgb = result;
		}
		return a;
	}

	// xyz: normal, w: gloss
	float4 BlendNormal(float4 a, SamplerState samp, float2 uv, float mipBias)
	{
		[branch] if (Active)
		{
			float2 dx = Dx * exp2(mipBias), dy = Dy * exp2(mipBias);
			a *= Weight.x;
			[branch] if (Weight.y > 0.0)
				a += Weight.y * NormalB.SampleGrad(samp, uv, dx, dy);
			[branch] if (Weight.z > 0.0)
				a += Weight.z * NormalC.SampleGrad(samp, uv, dx, dy);
		}
		return a;
	}
}

#endif
