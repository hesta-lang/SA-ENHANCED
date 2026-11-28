# SA Enhanced Death Animations — AML alpha

Target: GTA San Andreas Android 2.00, ARMv7 (armeabi-v7a), AML-only.

## Phase 1 behavior

- Loads the original Death Anims.ifp package containing 183 named clips.
- Replaces standard pedestrian death/KO animation requests with a random clip from the matching directional family: front, high-impact front, back, high-impact back, shot-front, head, left or right.
- Only applies the replacement when ped health is zero or lower.
- Excludes the player ped (CJ); CJ integration remains Phase 2.
- Leaves non-death animations and missing/invalid replacement clips on the vanilla path.
- Does not require CLEO.

## Build output

The GitHub Actions workflow packages both files side by side: libSAEnhancedDeathAnimations.so and Death Anims.ifp. Install both in the same AML mod directory. The runtime locates the IFP beside its loaded shared library.

## Validation status

The original IFP passed the static ANP3 parser: 183 animations, 4,471 bone tracks, 224,309 keyframes, and no trailing bytes. Two common ped DFF skeleton audits matched all 32 regular hierarchy IDs; five absent IDs were auxiliary Nub/end-site bones.

This is still an alpha implementation. A successful ARMv7 compile proves the native code builds, not that the target Android 2.00 binary loads the IFP or plays every clip correctly. Test in a clean game session first. If the IFP fails to load or a requested clip is unavailable, the runtime logs the failure and retains vanilla behavior for that animation. Do not merge into the main branch until in-game testing confirms stability.
