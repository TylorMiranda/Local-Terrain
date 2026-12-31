-- Local Terrain: regional stone for Skyrim SE/AE
-- Targets every flat runtime from 1.5.97 through 1.6.1179 in one DLL via Address Library.

set_config("skyrim_vr", false)

includes("lib/commonlibsse-ng")

set_project("LocalTerrain")
set_version("0.3.0")
set_license("GPL-3.0")
set_languages("c++23")
set_warnings("allextra")

add_rules("mode.debug", "mode.releasedbg")
add_rules("plugin.vsxmake.autoupdate")

target("LocalTerrain")
    add_rules("commonlibsse-ng.plugin", {
        name = "LocalTerrain",
        author = "Thorium AI",
        description = "Swaps mountain and rock textures by geological region."
    })

    add_files("src/**.cpp")
    add_headerfiles("src/**.h")
    add_includedirs("src")
    set_pcxxheader("src/pch.h")
    add_syslinks("d3d11")
