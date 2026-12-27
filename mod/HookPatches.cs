using HarmonyLib;
using MegaCrit.Sts2.Core.Combat;
using MegaCrit.Sts2.Core.Entities.Cards;
using MegaCrit.Sts2.Core.Entities.Creatures;
using MegaCrit.Sts2.Core.Entities.Players;
using MegaCrit.Sts2.Core.Hooks;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Runs;
using MegaCrit.Sts2.Core.ValueProps;

namespace StatTracker;

// One patch per game hook. Harmony matches parameters by name, so they must be spelled as in the game.
// The hooks are async: a prefix runs exactly when the hook is called, before any other reaction to it.

[HarmonyPatch(typeof(Hook), nameof(Hook.BeforeCombatStart))]
internal static class CombatStartPatch
{
    // The seed tells tools/bridge.py whether this is still the same run.
    private static void Prefix(IRunState runState, ICombatState? combatState) => ModEntry.Safely(() =>
        $"COMBAT START run={runState.Rng.StringSeed} ascension={runState.AscensionLevel} floor={runState.TotalFloor} " +
        $"encounter={combatState?.Encounter?.Id.Entry ?? "-"} players={string.Join(",", runState.Players.Select(Describe.Player))}");
}

[HarmonyPatch(typeof(Hook), nameof(Hook.AfterCombatEnd))]
internal static class CombatEndPatch
{
    private static void Prefix() => ModEntry.Safely(() => "COMBAT END");
}

[HarmonyPatch(typeof(Hook), nameof(Hook.AfterSideTurnStart))]
internal static class TurnPatch
{
    private static void Prefix(CombatSide side) => ModEntry.Safely(() => $"TURN side={side}");
}

[HarmonyPatch(typeof(Hook), nameof(Hook.AfterDamageGiven))]
internal static class DamageGivenPatch
{
    private static void Prefix(Creature? dealer, DamageResult results, ValueProp props, Creature target, CardModel? cardSource) =>
        ModEntry.Safely(() => "DAMAGE GIVEN " + Describe.Damage(dealer, target, results, props, cardSource));
}

[HarmonyPatch(typeof(Hook), nameof(Hook.AfterDamageReceived))]
internal static class DamageReceivedPatch
{
    private static void Prefix(Creature? dealer, DamageResult result, ValueProp props, Creature target, CardModel? cardSource) =>
        ModEntry.Safely(() => "DAMAGE RECEIVED " + Describe.Damage(dealer, target, result, props, cardSource));
}

[HarmonyPatch(typeof(Hook), nameof(Hook.AfterBlockGained))]
internal static class BlockPatch
{
    private static void Prefix(Creature creature, decimal amount, ValueProp props, CardModel? cardSource) =>
        ModEntry.Safely(() => $"BLOCK to={Describe.Creature(creature)} amount={amount} props={props} card={Describe.Card(cardSource)}");
}

[HarmonyPatch(typeof(Hook), nameof(Hook.AfterCardPlayed))]
internal static class CardPlayedPatch
{
    private static void Prefix(CardPlay cardPlay) =>
        ModEntry.Safely(() => $"CARD by={Describe.Player(cardPlay.Player)} card={Describe.Card(cardPlay.Card)} " +
            $"target={Describe.Creature(cardPlay.Target)} auto={cardPlay.IsAutoPlay} play={cardPlay.PlayIndex}/{cardPlay.PlayCount}");
}

[HarmonyPatch(typeof(Hook), nameof(Hook.AfterPowerAmountChanged))]
internal static class PowerPatch
{
    private static void Prefix(PowerModel power, decimal amount, Creature? applier, CardModel? cardSource) =>
        ModEntry.Safely(() => $"POWER {power.Id.Entry} on={Describe.Creature(power.Owner)} change={amount} " +
            $"by={Describe.Creature(applier)} card={Describe.Card(cardSource)}");
}
