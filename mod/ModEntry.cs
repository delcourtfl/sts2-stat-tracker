using HarmonyLib;
using MegaCrit.Sts2.Core.Logging;
using MegaCrit.Sts2.Core.Modding;

namespace StatTracker;

/// <summary>The game finds this class through the attribute and calls Initialize() once at startup.</summary>
[ModInitializer(nameof(Initialize))]
public static class ModEntry
{
    public static void Initialize()
    {
        new Harmony("sts2-stat-tracker").PatchAll(typeof(ModEntry).Assembly);
        Write("loaded");
    }

    internal static void Write(string message) => Log.Info($"[StatTracker] {message}");

    /// <summary>An exception in a patch would reach the game, so log it instead.</summary>
    internal static void Safely(Func<string> message)
    {
        try { Write(message()); }
        catch (Exception e) { Log.Error($"[StatTracker] {e}"); }
    }
}
