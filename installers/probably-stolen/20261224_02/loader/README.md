# BepInEx changes in this release

The game ships Harmony 2.4.2 as `0Harmony.dll`, and its mod loader and Workshop mods are built against it. BepInEx 5 loads HarmonyX under the same assembly name, so mods that use newer Harmony members stop with missing-method errors.

[`Program.cs`](Program.cs) gives HarmonyX its own assembly name and turns off the BepInEx hooks on mod loading and stack traces. The game, its mods and the Korean patch then share the Harmony that comes with the game.

## Files

The inputs are BepInEx 5.4.23.5, HarmonyX 2.10.2 and MonoMod 22.3.23.4, as shipped in `BepInEx/core/` of `payload.zip` in the [previous release 20261212_02](https://hangulpatchstudio.com/dl/175). The SHA-256 of that `payload.zip` is `920006ca607a31172878097e744977db4440ee932b71b8ebca52a07694040c2c`.

| Input | SHA-256 | Output | SHA-256 | Change |
| --- | --- | --- | --- | --- |
| `0Harmony.dll` | `9710c782b13742fa23b9fc2c3608263ba6f1d08ef1342898fc26a8f539d3f247` | `HPS.HarmonyX.dll` | `fe731f7832297118d72880b2695a3fe32bc6e22bd67444616de35d7e23d9b2f7` | assembly renamed from `0Harmony` to `HPS.HarmonyX`; `StackTraceFixes.Install` disabled |
| `0Harmony20.dll` | `c755a5ab2712915a32f9a850d580a8c1b70ff1653bc76600f2767aa8ffccc663` | `0Harmony20.dll` | `aa408b2c2eced0c58037143c18cd968f337a963bd9b238ff572d9fb4a92c2cad` | reference changed to `HPS.HarmonyX` |
| `BepInEx.Harmony.dll` | `00c8f2ac48593e4d45ce4eb26ce4e68b18113c5c489b38b8bf0850f65830d601` | `BepInEx.Harmony.dll` | `866dac0540d427795565156366795f638cf66d91879ff1f4896b77e731071574` | reference changed to `HPS.HarmonyX` |
| `BepInEx.Preloader.dll` | `55d3895351a9d16b63b6f35f1c01b44ac650979e853d0bd3a442b92a082af64f` | `BepInEx.Preloader.dll` | `3fedc7bace805ba2e21981f17264cfd41ce1ec7614ebb1d89840a2fcce534cf8` | reference changed to `HPS.HarmonyX`; `HarmonyInteropFix.Apply` disabled; preload list points to `HPS.HarmonyX.dll` |
| `BepInEx.dll` | `8255b28902886085c578b9e427d3073c97002db85176d2090cdeda90ef14ce70` | `BepInEx.dll` | `c80aadd7160e7f057e34de7e4cfe030d420579eb4878908b49a9e689b7260034` | reference changed to `HPS.HarmonyX` |
| `HarmonyXInterop.dll` | `7ce1342d3afa0334b59a3e38c0aed15e162b9abe9d46f95f34be44af47f3b493` | `HarmonyXInterop.dll` | `3b047d7420a5829ed81c0d5f9bf5036fdd392e4e05693749d1722c5dc3d2382f` | reference changed to `HPS.HarmonyX` |
| `Mono.Cecil.Mdb.dll` | `5896d1898f616701fff18f3b2c71e6b844d2390ef9f41e1c5fccce8cb27c698e` | `Mono.Cecil.Mdb.dll` | `5896d1898f616701fff18f3b2c71e6b844d2390ef9f41e1c5fccce8cb27c698e` | unchanged |
| `Mono.Cecil.Pdb.dll` | `174db44a067f58561510af746f3caeb032037762c57a31c8d9ee32db25174984` | `Mono.Cecil.Pdb.dll` | `174db44a067f58561510af746f3caeb032037762c57a31c8d9ee32db25174984` | unchanged |
| `Mono.Cecil.Rocks.dll` | `54ac539fb5ddc8b44c0e9acd0fcb7324f89d1a072edf8ebc1b06dd691e3d3927` | `Mono.Cecil.Rocks.dll` | `54ac539fb5ddc8b44c0e9acd0fcb7324f89d1a072edf8ebc1b06dd691e3d3927` | unchanged |
| `Mono.Cecil.dll` | `7ae470288fff4a402899c254d0a76cefef55877f5c54f96e83c797cc5bb6e2f6` | `Mono.Cecil.dll` | `7ae470288fff4a402899c254d0a76cefef55877f5c54f96e83c797cc5bb6e2f6` | unchanged |
| `MonoMod.RuntimeDetour.dll` | `df8446a470962e9c49ee0d83dea4e45980d80808b1cc52b8d7b590a03a4f0731` | `MonoMod.RuntimeDetour.dll` | `df8446a470962e9c49ee0d83dea4e45980d80808b1cc52b8d7b590a03a4f0731` | unchanged |
| `MonoMod.Utils.dll` | `73b071e2133e9962a1d29b6440ba51f69fa2c2d63589a99d23b74aee81d15d7c` | `MonoMod.Utils.dll` | `73b071e2133e9962a1d29b6440ba51f69fa2c2d63589a99d23b74aee81d15d7c` | unchanged |

## Build and run

Use the .NET 10 SDK. Extract the inputs into one folder and run these commands from this directory.

```powershell
$env:HPS_BEPINEX_CORE = 'C:\path\to\BepInEx\core'
dotnet build .\CorePatch.csproj -c Release -o .\out\tool
dotnet .\out\tool\CorePatch.dll $env:HPS_BEPINEX_CORE .\out\patched\core
```

A verification run with this source produced the same bytes as the files shipped in this release.

BepInEx, HarmonyX and MonoMod are MIT licensed. Their license texts are in `BepInEx/plugins/ProbablyStolen.Korean/licenses/` of the release payload.
