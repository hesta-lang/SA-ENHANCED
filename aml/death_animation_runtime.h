#pragma once

#include <aml-psdk/game_sa/Events.h>
#include <aml-psdk/game_sa/anim/AnimManager.h>
#include <aml-psdk/game_sa/anim/AnimBlendAssociation.h>
#include <aml-psdk/game_sa/anim/AnimBlendNode.h>
#include <aml-psdk/game_sa/anim/AnimBlendClumpData.h>
#include <aml-psdk/game_sa/entity/Ped.h>
#include <aml-psdk/game_sa/other/Pools.h>
#include <aml-psdk/renderware/RpClump.h>

#include <dlfcn.h>
#include <cstdlib>
#include <ctime>
#include <cstdio>
#include <cerrno>
#include <string>
#include <vector>

namespace DeathAnimationRuntime
{
    using AddAnimationFn = decltype(CAnimManager::AddAnimation1);
    using BlendAnimationFn = decltype(CAnimManager::BlendAnimation1);

    static AddAnimationFn g_originalAddAnimation = nullptr;
    static BlendAnimationFn g_originalBlendAnimation = nullptr;
    static CAnimBlock* g_deathBlock = nullptr;
    static i32 g_deathBlockIndex = -1;
    static bool g_initialized = false;
    static bool g_hooksInstalled = false;

    static std::vector<CAnimBlendHierarchy*> g_front;
    static std::vector<CAnimBlendHierarchy*> g_frontHigh;
    static std::vector<CAnimBlendHierarchy*> g_back;
    static std::vector<CAnimBlendHierarchy*> g_backHigh;
    static std::vector<CAnimBlendHierarchy*> g_shotFront;
    static std::vector<CAnimBlendHierarchy*> g_head;
    static std::vector<CAnimBlendHierarchy*> g_left;
    static std::vector<CAnimBlendHierarchy*> g_right;

    static bool IsDeathAnimation(AnimationId id)
    {
        switch(id)
        {
            case ANIM_STD_KO_FRONT:
            case ANIM_STD_KO_LEFT:
            case ANIM_STD_KO_BACK:
            case ANIM_STD_KO_RIGHT:
            case ANIM_STD_KO_SHOT_FACE:
            case ANIM_STD_KO_SHOT_STOMACH:
            case ANIM_STD_HIGHIMPACT_FRONT:
            case ANIM_STD_HIGHIMPACT_LEFT:
            case ANIM_STD_HIGHIMPACT_BACK:
            case ANIM_STD_HIGHIMPACT_RIGHT:
                return true;
            default:
                return false;
        }
    }

    static std::vector<CAnimBlendHierarchy*>* GetPoolFor(AnimationId id)
    {
        switch(id)
        {
            case ANIM_STD_KO_FRONT: return &g_front;
            case ANIM_STD_KO_BACK: return &g_back;
            case ANIM_STD_KO_LEFT: return &g_left;
            case ANIM_STD_KO_RIGHT: return &g_right;
            case ANIM_STD_KO_SHOT_FACE: return &g_head;
            case ANIM_STD_KO_SHOT_STOMACH: return &g_shotFront;
            case ANIM_STD_HIGHIMPACT_FRONT: return &g_frontHigh;
            case ANIM_STD_HIGHIMPACT_BACK: return &g_backHigh;
            case ANIM_STD_HIGHIMPACT_LEFT: return &g_left;
            case ANIM_STD_HIGHIMPACT_RIGHT: return &g_right;
            default: return nullptr;
        }
    }

    static bool LoadClipGroup(const char* prefix, int first, int last,
                              std::vector<CAnimBlendHierarchy*>& output)
    {
        char name[16];
        for(int i = first; i <= last; ++i)
        {
            snprintf(name, sizeof(name), "%s%d", prefix, i);
            CAnimBlendHierarchy* clip = CAnimManager::GetAnimation(name, g_deathBlock);
            if(clip && clip->m_fTotalTime > 0.0f)
                output.push_back(clip);
        }
        return !output.empty();
    }

    static bool IsReadableNonEmptyFile(const std::string& path)
    {
        FILE* file = fopen(path.c_str(), "rb");
        if(!file) return false;

        const bool readable = fseek(file, 0, SEEK_END) == 0 && ftell(file) > 0;
        fclose(file);
        return readable;
    }

    static bool LoadAnimationPackage()
    {
        // AML copies loaded .so files into its private data directory. Therefore
        // dladdr() points at the temporary copy, not the user's /mods directory.
        // Resolve the IFP from AML's public game-data paths instead.
        std::vector<std::string> candidates;

        if(aml)
        {
            const char* root = aml->GetAndroidDataRootPath();
            if(root && root[0])
                candidates.push_back(std::string(root) + "/mods/Death Anims.ifp");

            const char* internalMods = aml->GetInternalModsPath();
            if(internalMods && internalMods[0])
                candidates.push_back(std::string(internalMods) + "/Death Anims.ifp");

            const char* dataPath = aml->GetAndroidDataPath();
            if(dataPath && dataPath[0])
                candidates.push_back(std::string(dataPath) + "/Death Anims.ifp");
        }

        std::string path;
        for(const std::string& candidate : candidates)
        {
            if(IsReadableNonEmptyFile(candidate))
            {
                path = candidate;
                break;
            }
            logger->Info("IFP candidate is not readable: %s", candidate.c_str());
        }

        if(path.empty())
        {
            logger->Error("Death Anims.ifp was not found in AML /mods, internal mods, or Android data files. Runtime remains disabled.");
            return false;
        }

        // Do not use LoadAnimFile(const char*) here. On this Android build that
        // wrapper opens the filename internally and the game parser can reach
        // RwStreamRead with a null stream when RenderWare cannot open the path.
        // Open the RenderWare stream explicitly and validate it before parsing.
        RwStream* stream = RwStreamOpen(rwSTREAMFILENAME, rwSTREAMREAD, path.c_str());
        if(!stream)
        {
            logger->Error("RenderWare could not open Death Anims.ifp: %s (errno=%d). Runtime remains disabled.",
                          path.c_str(), errno);
            return false;
        }

        logger->Info("RenderWare stream opened for Death Anims.ifp: %s", path.c_str());
        CAnimManager::LoadAnimFile(stream, true, nullptr);
        RwStreamClose(stream, nullptr);

        g_deathBlock = CAnimManager::GetAnimationBlock("Death Anims");
        if(!g_deathBlock || !g_deathBlock->bLoaded || g_deathBlock->animationCount != 183)
        {
            logger->Error("Death Anims.ifp did not load as the expected 183-clip block.");
            g_deathBlock = nullptr;
            return false;
        }

        g_deathBlockIndex = CAnimManager::GetAnimationBlockIndex("Death Anims");
        if(g_deathBlockIndex < 0)
        {
            logger->Error("The Death Anims block has no valid animation-block index.");
            g_deathBlock = nullptr;
            return false;
        }

        const bool valid =
            LoadClipGroup("F", 1, 54, g_front) &&
            LoadClipGroup("HF", 1, 15, g_frontHigh) &&
            LoadClipGroup("B", 1, 21, g_back) &&
            LoadClipGroup("HB", 1, 10, g_backHigh) &&
            LoadClipGroup("SF", 1, 44, g_shotFront) &&
            LoadClipGroup("H", 1, 13, g_head) &&
            LoadClipGroup("L", 1, 13, g_left) &&
            LoadClipGroup("R", 1, 13, g_right);

        const size_t total = g_front.size() + g_frontHigh.size() + g_back.size() +
            g_backHigh.size() + g_shotFront.size() + g_head.size() +
            g_left.size() + g_right.size();

        if(!valid || total != 183)
        {
            logger->Error("Animation name validation failed: resolved %u of 183 clips.",
                          static_cast<unsigned>(total));
            return false;
        }

        CAnimManager::AddAnimBlockRef(g_deathBlockIndex);
        logger->Info("Loaded and indexed all 183 death animations.");
        return true;
    }

    static CPed* FindPedForClump(RpClump* clump)
    {
        if(!clump || !CPools::ms_pPedPool) return nullptr;
        CPedPool* pool = CPools::ms_pPedPool;
        for(int i = 0; i < pool->GetSize(); ++i)
        {
            CPed* ped = pool->GetAt(i);
            if(ped && ped->m_pRwClump == clump)
                return ped;
        }
        return nullptr;
    }

    static CAnimBlendHierarchy* ChooseClip(AnimationId id)
    {
        std::vector<CAnimBlendHierarchy*>* clips = GetPoolFor(id);
        if(!clips || clips->empty()) return nullptr;
        const size_t start = static_cast<size_t>(rand()) % clips->size();
        for(size_t offset = 0; offset < clips->size(); ++offset)
        {
            CAnimBlendHierarchy* candidate = (*clips)[(start + offset) % clips->size()];
            if(candidate && candidate->m_fTotalTime > 0.0f)
                return candidate;
        }
        return nullptr;
    }

    static void RebindAssociation(RpClump* clump, CAnimBlendAssociation* association,
                                  CAnimBlendHierarchy* replacementHierarchy)
    {
        if(!clump || !association || !replacementHierarchy ||
           association->m_pHierarchy == replacementHierarchy)
            return;

        CAnimBlendHierarchy* originalHierarchy = association->m_pHierarchy;
        const float phase = originalHierarchy && originalHierarchy->m_fTotalTime > 0.0f
            ? association->m_fCurrentTime / originalHierarchy->m_fTotalTime : 0.0f;

        CAnimManager::UncompressAnimation(replacementHierarchy);
        CAnimBlendAssociation replacement(clump, replacementHierarchy);
        replacement.m_nFlags = association->m_nFlags & ~ANIMATION_BLOCK_REFERENCED;
        if(replacementHierarchy->m_fTotalTime > 0.0f)
            replacement.SetCurrentTime(phase * replacementHierarchy->m_fTotalTime);

        CAnimBlendNode* oldNodes = association->m_pNodeArray;
        association->m_pNodeArray = replacement.m_pNodeArray;
        replacement.m_pNodeArray = oldNodes;
        association->m_nNumBlendNodes = replacement.m_nNumBlendNodes;
        association->m_fCurrentTime = replacement.m_fCurrentTime;
        association->m_pHierarchy = replacementHierarchy;

        for(i32 i = 0; i < association->m_nNumBlendNodes; ++i)
            association->m_pNodeArray[i].m_pAnimBlendAssociation = association;

        const bool hadBlockReference = (association->m_nFlags & ANIMATION_BLOCK_REFERENCED) != 0;
        association->m_nFlags &= ~ANIMATION_BLOCK_REFERENCED;
        association->ReferenceAnimBlock();
        if(hadBlockReference && originalHierarchy)
            CAnimManager::RemoveAnimBlockRef(originalHierarchy->m_nAnimBlockId);
    }

    static CAnimBlendAssociation* ApplyDeathReplacement(RpClump* clump, AssocGroupId group,
                                                         AnimationId id,
                                                         CAnimBlendAssociation* association)
    {
        if(!association || group != ANIM_STD_PED || !IsDeathAnimation(id) || !g_deathBlock)
            return association;

        CPed* ped = FindPedForClump(clump);
        // Phase 1 deliberately excludes the player (CJ); do not alter non-death knockdowns.
        if(!ped || ped->IsPlayer() || ped->GetHealth() > 0.0f)
            return association;

        CAnimBlendHierarchy* clip = ChooseClip(id);
        if(!clip) return association;

        RebindAssociation(clump, association, clip);
        return association;
    }

    static CAnimBlendAssociation* HookAddAnimation(RpClump* clump, AssocGroupId group,
                                                    AnimationId id)
    {
        CAnimBlendAssociation* association = g_originalAddAnimation
            ? g_originalAddAnimation(clump, group, id) : nullptr;
        return ApplyDeathReplacement(clump, group, id, association);
    }

    static CAnimBlendAssociation* HookBlendAnimation(RpClump* clump, AssocGroupId group,
                                                      AnimationId id, float blendDelta)
    {
        CAnimBlendAssociation* association = g_originalBlendAnimation
            ? g_originalBlendAnimation(clump, group, id, blendDelta) : nullptr;
        return ApplyDeathReplacement(clump, group, id, association);
    }

    static bool InstallHooks()
    {
        bool addHooked = false;
        bool blendHooked = false;

        void* addAddress = GetMainLibrarySymbol(
            "_ZN12CAnimManager12AddAnimationEP7RpClump12AssocGroupId11AnimationId");
        if(addAddress)
            addHooked = aml->Hook(addAddress, reinterpret_cast<void*>(&HookAddAnimation),
                                  reinterpret_cast<void**>(&g_originalAddAnimation));

        void* blendAddress = GetMainLibrarySymbol(
            "_ZN12CAnimManager14BlendAnimationEP7RpClump12AssocGroupId11AnimationIdf");
        if(blendAddress)
            blendHooked = aml->Hook(blendAddress, reinterpret_cast<void*>(&HookBlendAnimation),
                                    reinterpret_cast<void**>(&g_originalBlendAnimation));

        g_hooksInstalled = addHooked || blendHooked;
        if(!g_hooksInstalled)
            logger->Error("Could not hook the Android SA animation entry points.");
        else
            logger->Info("Death-animation hooks installed (Add=%d, Blend=%d).",
                         addHooked ? 1 : 0, blendHooked ? 1 : 0);
        return g_hooksInstalled;
    }

    static void InitializeOnGameThread()
    {
        if(g_initialized) return;
        if(!LoadAnimationPackage()) return;

        srand(static_cast<unsigned>(time(nullptr)));
        if(!InstallHooks())
        {
            logger->Error("Runtime replacement disabled; vanilla animation behavior is untouched.");
            return;
        }

        g_initialized = true;
        logger->Info("NPC death animation replacement is active. Player ped is excluded.");
    }

    static void Install()
    {
        Events::gameProcessEvent += []()
        {
            InitializeOnGameThread();
        };
    }
}
