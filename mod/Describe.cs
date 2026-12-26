using MegaCrit.Sts2.Core.Entities.Creatures;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.ValueProps;

namespace StatTracker;

/// <summary>Short, greppable text for game objects. "-" means the game gave us nothing.</summary>
internal static class Describe
{
    // Last digits only: enough to tell teammates apart without writing full Steam ids to the log.
    public static string Player(MegaCrit.Sts2.Core.Entities.Players.Player? p) =>
        p == null ? "-" : $"{p.Character.Id.Entry}#{p.NetId % 10000}";

    public static string Creature(Creature? c)
    {
        if (c == null) return "-";
        if (c.IsPlayer) return Player(c.Player);
        var name = $"{c.ModelId.Entry}@{c.CombatId}";
        return c.PetOwner == null ? name : $"{name}(pet of {Player(c.PetOwner)})";
    }

    public static string Card(CardModel? card) =>
        card == null ? "-" : $"{card.Id.Entry}(owner {Player(card.Owner)})";

    public static string Damage(Creature? dealer, Creature target, DamageResult r, ValueProp props, CardModel? card) =>
        $"from={Creature(dealer)} to={Creature(target)} unblocked={r.UnblockedDamage} blocked={r.BlockedDamage} " +
        $"overkill={r.OverkillDamage} total={r.TotalDamage} hpNow={target.CurrentHp} killed={r.WasTargetKilled} " +
        $"props={props} card={Card(card)}";
}
