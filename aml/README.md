# SA Enhanced Death Animations — AML port

Target: GTA San Andreas Android 2.00, ARMv7 (armeabi-v7a), AML.

This is the native AML port foundation. The first milestone is a loader/build probe, not yet an installable gameplay feature.

Planned behavior:
- Preserve all 183 clips from the original Death Anims.ifp.
- Phase 1: replace death animations on NPC pedestrians, excluding CJ.
- Phase 2: add CJ after separate compatibility tests.
- Fall back to vanilla whenever a custom clip cannot be safely played.
- No CLEO dependency.

The static IFP/DFF audit confirms package structure and regular skeleton IDs on two common ped models. It does not prove Android runtime loading or playback. A speculative death hook could crash the game or conflict with mission tasks, so the runtime replacement will only be enabled after those interfaces are verified for the 32-bit Android 2.00 build.

The CI bootstrap uses the Android SDK already present on the GitHub runner and installs the NDK directly; it deliberately avoids the setup-android action's obsolete default SDK package request.
