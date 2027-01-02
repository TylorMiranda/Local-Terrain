#!/usr/bin/env python3
"""Add the Local Terrain blend calls to Aetherius's Lighting.hlsl. Aetherius itself is not changed.
usage: patch_aetherius.py AETHERIUS_CHECKOUT OUT_FILE
Every anchor must match exactly once. If Aetherius changes one of those lines this stops instead of guessing."""
import sys,subprocess
repo,out=sys.argv[1:3]
s=open(repo+"/package/Shaders/Lighting.hlsl",encoding="utf-8",newline="").read(); crlf="\r\n" in s; s=s.replace("\r\n","\n")
rev=subprocess.run(["git","-C",repo,"rev-parse","--short","HEAD"],capture_output=True,text=True).stdout.strip()
def after(anchor,new,before=False):
    global s
    n=s.count(anchor); assert n==1,f"anchor found {n} times, expected 1:\n{anchor}"
    s=s.replace(anchor,new+anchor if before else anchor+new)
s=f"// Patched by Local Terrain (tools/patch_aetherius.py) from Aetherius {rev}. Search LOCAL_TERRAIN for the changes.\n"+s
after('''#	if defined(EMAT) && (defined(ENVMAP) || defined(MULTI_LAYER_PARALLAX) || defined(EYE))
#		define EMAT_ENVMAP
#	endif
''','''
#	if defined(EMAT) && defined(ENVMAP) && !defined(PARALLAX) && !defined(MULTI_LAYER_PARALLAX) && !defined(EYE) && !defined(TRUE_PBR) && !defined(LANDSCAPE) && !defined(SKINNED) && !defined(MODELSPACENORMALS) && !defined(FUR_SHELLS)
#		define LOCAL_TERRAIN
#		define EM_PARALLAX_CUSTOM_HEIGHT
float EMParallaxCustomHeight(float2 uv, float mip);
#	endif
''')
after('''#	if defined(EMAT)
#		include "ExtendedMaterials/ExtendedMaterials.hlsli"
#	endif
''','''
#	if defined(LOCAL_TERRAIN)
#		include "LocalTerrain/LocalTerrain.hlsli"
static bool LocalTerrainMarching = true;  // Aetherius traces depth with one sampler and shadows it with another. Keep both
static bool LocalTerrainMeshTV = false;
static StochasticOffsets LocalTerrainMeshOffset = (StochasticOffsets)0;
float LocalTerrainOwnHeight(SamplerState samp, float2 uv, float mip)
{
	float height;
#		if defined(TERRAIN_VARIATION)
	[branch] if (LocalTerrainMeshTV)
		height = StochasticHeightChannel(TexEnvMaskSampler, samp, uv, mip, 3, LocalTerrainMeshOffset);
	else
#		endif
		height = TexEnvMaskSampler.SampleLevel(samp, uv, mip).w;
	return height;
}
float EMParallaxCustomHeight(float2 uv, float mip)
{
	float height;
	[branch] if (LocalTerrainMarching)
		height = LocalTerrainOwnHeight(SampTerrainParallaxSampler, uv, mip);
	else
		height = LocalTerrainOwnHeight(SampEnvMaskSampler, uv, mip);
	return LocalTerrain::Height(height, SampEnvMaskSampler, uv, mip);
}
#	endif
''')
after('''	float4 complexMaterialColor = 1.0;
''','''#			if defined(LOCAL_TERRAIN)
	LocalTerrainMeshTV = applyMeshTV;
	LocalTerrainMeshOffset = meshOffset;
	LocalTerrain::Setup(EnvmapData.x, input.WorldPosition.xyz + FrameBuffer::CameraPosAdjust[eyeIndex].xyz, uv, SampEnvMaskSampler);
#			endif
''')
after('''TexEnvMaskSampler, SampTerrainParallaxSampler, 3, displacementParams, applyMeshTV, meshOffset, parallaxSurfaceHeight);
''','''#			if defined(LOCAL_TERRAIN)
				LocalTerrainMarching = false;
#			endif
''')
after('''					MESH_TV_HEIGHT(sh0, TexEnvMaskSampler, SampEnvMaskSampler, uv, mipLevel, 3);
''','''#			if defined(LOCAL_TERRAIN)
					sh0 = EMParallaxCustomHeight(uv, mipLevel);
#			endif
''')
after('''	MESH_TV_SAMPLE_BIAS(rawBaseColor, TexColorSampler, SampColorSampler, diffuseUv, true);
''','''#			if defined(LOCAL_TERRAIN)
	LocalTerrain::Finish(TexEnvMaskSampler, SampEnvMaskSampler, diffuseUv);
	rawBaseColor = LocalTerrain::BlendColor(rawBaseColor, TexColorSampler, SampColorSampler, diffuseUv, SharedData::MipBias, pbrTextures);
#			endif
''')
after('''	MESH_TV_SAMPLE_BIAS(normalColor, TexNormalSampler, SampNormalSampler, uv, false);
''','''#		if defined(LOCAL_TERRAIN)
	normalColor = LocalTerrain::BlendNormal(normalColor, SampNormalSampler, uv, SharedData::MipBias);
#		endif
''')
open(out,"w",encoding="utf-8",newline="").write(s.replace("\n","\r\n") if crlf else s); print("patched from",rev)
