# Pit materials (prebuilt `.filamat`)

The Filament dice pit expects three binary material packages here:

| File | Kind |
|------|------|
| die (r4) | Lit die face, requires `uv0` + `tangents`; compiled on device and cached |
| `felt-1.76.0-r4.filamat` | Table felt (r3 program, renamed to rotate the cache key) |
| `shadow-1.76.0-r4.filamat` | Contact shadow (r3 program, renamed to rotate the cache key) |

The felt and shadow programs are baked and shipped. The die program is
compiled on device on first launch because the r3 prebuilt only required
`uv0`: Filament then skipped the TBN entirely and the tangent-space bevel
normal map was discarded, which rendered the solid as a dark blob. `PitMaterial`
loads shipped assets first, then the on-device cache, and compiles the die
material with `MaterialBuilder` when neither exists. The runtime path is
verified on the BLU B160V (`PitMaterialSmokeTest`).

## Why they matter

Shipping the felt and shadow prebuilts keeps two of the three materials off
the runtime compile path. The die still needs `filamat-android` because its
tangent-aware program is compiled on device; dropping that dependency requires
a `matc` rebake of `die.mat` with `-a opengl -a vulkan`.

## Bake sources

The `.mat` files next to this README are the bake sources, ported 1:1 from
`ui/pit/PitMaterial.kt` (same fragment shaders, sampler/uniform names,
blending and culling). They ship in the APK as documentation — a few KB —
and are inert at runtime; only the `.filamat` files are loaded.

- `die.mat` — `DieFace`, lit, `baseColorMap` + `normalMap` samplers,
  `roughness` / `metallic` float uniforms, requires `uv0` and `tangents`
  so Filament builds the TBN used by the tangent-space bevel normal map.
- `felt.mat` — `FeltTable`, lit, `baseColorMap` only, roughness 0.94.
- `shadow.mat` — `ContactShadow`, lit, `baseColorMap` only, transparent
  blending, no culling, no depth write.

## How to re-bake

Baked with `matc` from Filament 1.76.0 (the exact version the app links —
a mismatch is exactly the skew this avoids). Repeatable via
`spoke_kt/scripts/bake-pit-materials.sh`, or by hand:

```sh
# Linux: download filament-1.76.0-linux.tgz from
# https://github.com/google/filament/releases/tag/v1.76.0
# (use the release-assets API endpoint — the github.com redirect URL 404s
# behind some proxies) and extract bin/matc.
matc -p mobile -a opengl -a vulkan -o die-1.76.0-r4.filamat die.mat
matc -p mobile -a opengl -a vulkan -o felt-1.76.0-r4.filamat felt.mat
matc -p mobile -a opengl -a vulkan -o shadow-1.76.0-r4.filamat shadow.mat
```

Windows: the same commands with `matc.exe` from
`filament-1.76.0-windows.tgz` (or Git Bash / WSL with the Linux tools).

Verify with `matinfo` (same release): each binary must report
`Version: 76`, its material name (`DieFace` / `FeltTable` /
`ContactShadow`), `lit` shading, and `-p mobile -a opengl -a vulkan`.
The die binary must list the `roughness` / `metallic` uniforms and both
samplers; the shadow binary must list `Culling: none`,
`Blending: transparent`, `Depth write: false`.

Drop the three resulting `.filamat` files into this directory using the
names above (`PitMaterial.fileName()` / `assetPath()` derive them from
`Kind` + `VERSION`). Bump `PitMaterial.VERSION` if the material program
changes so the cache key rotates.
