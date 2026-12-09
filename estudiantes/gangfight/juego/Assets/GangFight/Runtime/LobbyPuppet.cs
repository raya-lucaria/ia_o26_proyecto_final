using UnityEngine;

namespace GangFight
{
    // A luchador standing in the setup lobby. It never walks, jumps or spins: the menu uses those controls. A seat with a
    // device echoes that device's hands, arms, kick and headbutt, so each player can see which fighter is theirs; every
    // fighter also raises both arms now and then, like waving at the camera.
    internal sealed class LobbyPuppet : ICommandSource
    {
        private const FighterButtons Echoed = FighterButtons.LeftGrip | FighterButtons.RightGrip | FighterButtons.RaiseArms |
            FighterButtons.Headbutt | FighterButtons.Kick;
        private readonly ICommandSource device;
        private readonly float phase;

        public LobbyPuppet(ICommandSource device, int seat)
        {
            this.device = device;
            phase = seat * 1.7f;
        }

        public void Poll() => device?.Poll();

        public FighterCommand Read()
        {
            FighterButtons buttons = device != null ? device.Read().Buttons & Echoed : 0;
            if (Mathf.Repeat(Time.time + phase, 6.5f) < 1.1f)
                buttons |= FighterButtons.RaiseArms;
            return new FighterCommand(0, 0, buttons);
        }

        public void Clear() => device?.Clear();

        public void Resume() => device?.Resume();
    }
}
