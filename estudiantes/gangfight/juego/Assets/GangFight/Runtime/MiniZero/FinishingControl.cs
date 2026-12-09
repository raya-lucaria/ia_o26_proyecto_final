using System;

namespace GangFight.MiniZero
{
    public static class FinishingControl
    {
        public static FighterCommand Command(int action, DuelUnit own, DuelUnit other, int phase)
        {
            var command = DuelState.Command(action, own, other, phase);
            if (action == 13 || action == 15 && phase < 2)
                return new FighterCommand(command.X, command.Z, command.Buttons | FighterButtons.RaiseArms);
            return command;
        }
        public static float Potential(DuelState state, bool holdsRival)
        {
            if (!holdsRival || state.Terminal || !state.A.Grip || state.B.Ko <= 0 || state.HalfSize <= 0) return 0;
            float progress = Math.Max(Math.Abs(state.B.X), Math.Abs(state.B.Z)) / state.HalfSize;
            return .15f * Math.Min(1, Math.Max(0, progress));
        }
    }
}
