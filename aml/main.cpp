#include <mod/amlmod.h>
#include <mod/logger.h>
MYMOD(hesta.saenhanced.deathanims, SA Enhanced Death Animations, 0.1.0-alpha, hesta-lang)
ON_MOD_LOAD()
{
    logger->SetTag("SA Enhanced Death Animations");
    logger->Info("AML bootstrap loaded for GTA SA Android 2.00 ARMv7.");
    logger->Info("Gameplay replacement remains disabled until the Android 2.00 death hook is validated.");
}
