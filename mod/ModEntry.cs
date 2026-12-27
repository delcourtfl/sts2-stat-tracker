using Godot;
using HarmonyLib;
using MegaCrit.Sts2.Core.Modding;
using Log = MegaCrit.Sts2.Core.Logging.Log;

namespace StatTracker;

/// <summary>The game finds this class through the attribute and calls Initialize() once at startup.</summary>
[ModInitializer(nameof(Initialize))]
public static class ModEntry
{
    private static readonly object Lock = new();
    private static StreamWriter? _file;

    public static void Initialize()
    {
        OpenFile();
        new Harmony("sts2-stat-tracker").PatchAll(typeof(ModEntry).Assembly);
        Write("loaded");
    }

    /// <summary>Events go to their own file, next to godot.log. It starts empty each time the game starts.</summary>
    private static void OpenFile()
    {
        try
        {
            var path = Path.Combine(OS.GetUserDataDir(), "logs", "stat-tracker.log");
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            // ReadWrite sharing: tools/bridge.py reads the file while the game writes it.
            _file = new StreamWriter(new FileStream(path, FileMode.Create, System.IO.FileAccess.Write, FileShare.ReadWrite))
                { AutoFlush = true };
            Log.Info($"[StatTracker] writing events to {path}");
        }
        catch (Exception e) { Log.Error($"[StatTracker] no separate file, using this log: {e}"); }
    }

    internal static void Write(string message)
    {
        lock (Lock)
        {
            if (_file == null) Log.Info($"[StatTracker] {message}");
            else _file.WriteLine($"[StatTracker] {message}");
        }
    }

    /// <summary>An exception in a patch would reach the game, so log it instead.</summary>
    internal static void Safely(Func<string> message)
    {
        try { Write(message()); }
        catch (Exception e) { Log.Error($"[StatTracker] {e}"); }
    }
}
