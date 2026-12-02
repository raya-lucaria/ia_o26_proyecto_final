using System;
using UnityEngine;

namespace GangFight
{
    // One seat's controls as a device reports them in one frame. Button bits follow CommandQueue's order:
    // jump, left hand, right hand, raise arms, headbutt, kick.
    internal struct RemotePad
    {
        public const int ButtonCount = 6;
        public int X, Z;
        public byte Held, Pressed, Released;
        public bool Spin, Connected;
    }

    // On the host: the controls of a seat played from the other computer. The device state goes through the
    // same queue as a local keyboard, so taps, holds, spins and round-reset rearming behave the same.
    internal sealed class RemoteCommands : CommandQueue
    {
        private readonly Func<bool> online;
        private readonly byte[] presses = new byte[RemotePad.ButtonCount], releases = new byte[RemotePad.ButtonCount];
        private readonly byte[] seenPresses = new byte[RemotePad.ButtonCount], seenReleases = new byte[RemotePad.ButtonCount];
        private byte held;
        private int x, z;
        private bool spin, connected, started;
        private uint sequence;
        private float receivedAt = -10;

        public RemoteCommands(Func<bool> online) => this.online = online;

        public override string Label => "En red";
        // Controls that stop arriving (the other computer froze for a moment) let go instead of holding the last
        // direction and buttons until the connection times out.
        public override bool Connected => connected && online() && Time.unscaledTime - receivedAt < .35f;
        public int Received { get; private set; }

        // A new connection counts presses from zero again: forget what the last one sent.
        public void Restart()
        {
            started = false;
            held = 0;
            x = z = 0;
            spin = connected = false;
        }

        // Press and release counters wrap around, so a tap survives even if the datagram that saw it is lost.
        public void Receive(uint number, int axisX, int axisZ, byte heldBits, bool spinning, bool deviceConnected, byte[] pressCounts,
            byte[] releaseCounts)
        {
            if (started && unchecked((int)(number - sequence)) <= 0)
                return;
            sequence = number;
            x = Math.Sign(axisX);
            z = Math.Sign(axisZ);
            held = heldBits;
            spin = spinning;
            connected = deviceConnected;
            receivedAt = Time.unscaledTime;
            Array.Copy(pressCounts, presses, presses.Length);
            Array.Copy(releaseCounts, releases, releases.Length);
            if (!started)
            {
                Array.Copy(presses, seenPresses, presses.Length);
                Array.Copy(releases, seenReleases, releases.Length);
                started = true;
            }
            Received++;
        }

        protected override bool Held(int index) => (held & (1 << index)) != 0;

        protected override bool Pressed(int index)
        {
            bool pressed = presses[index] != seenPresses[index];
            seenPresses[index] = presses[index];
            return pressed;
        }

        protected override bool Released(int index)
        {
            bool released = releases[index] != seenReleases[index];
            seenReleases[index] = releases[index];
            return released;
        }

        protected override (int x, int z) Axes() => (x, z);
        protected override bool SpinHeld() => spin;

        // The host stops polling while paused. Presses the other computer made meanwhile were for its own menu, so
        // they are forgotten instead of reaching the fighter after the pause.
        public override void Resume()
        {
            Array.Copy(presses, seenPresses, presses.Length);
            Array.Copy(releases, seenReleases, releases.Length);
            base.Resume();
        }
    }

    // On the joining computer: counts presses and releases of one local device between datagrams.
    internal sealed class RemoteSender
    {
        public readonly int Seat;
        public readonly CommandQueue Source;
        public readonly byte[] Presses = new byte[RemotePad.ButtonCount], Releases = new byte[RemotePad.ButtonCount];
        public RemotePad State;

        public RemoteSender(int seat, CommandQueue source)
        {
            Seat = seat;
            Source = source;
        }

        public void Sample() => Count(Source.Sample());

        public void Count(RemotePad pad)
        {
            for (int i = 0; i < RemotePad.ButtonCount; i++)
            {
                if ((pad.Pressed & (1 << i)) != 0)
                    Presses[i]++;
                if ((pad.Released & (1 << i)) != 0)
                    Releases[i]++;
            }
            State = pad;
        }

        public void Write(NetWriter w)
        {
            w.Byte((byte)Seat);
            w.SByte(State.X);
            w.SByte(State.Z);
            w.Byte(State.Held);
            w.Byte((byte)((State.Spin ? 1 : 0) | (State.Connected ? 2 : 0)));
            for (int i = 0; i < RemotePad.ButtonCount; i++)
                w.Byte(Presses[i]);
            for (int i = 0; i < RemotePad.ButtonCount; i++)
                w.Byte(Releases[i]);
        }
    }

    // Test input for a joining computer with nobody at the keys (--gf-net-script): walk right, then left, with
    // a jump and a punch now and then, so a test can check that the host moves this seat's fighter.
    internal sealed class ScriptedPad
    {
        private float clock;
        private byte previous;

        public RemotePad Next(float dt)
        {
            clock += dt;
            float phase = clock % 8;
            var pad = new RemotePad { Connected = true, X = phase < 4 ? 1 : -1 };
            if (clock % 3 < .3f)
                pad.Held |= 1;
            if (clock % 2.2f < .08f)
                pad.Held |= 2;
            pad.Pressed = (byte)(pad.Held & ~previous);
            pad.Released = (byte)(previous & ~pad.Held);
            previous = pad.Held;
            return pad;
        }
    }
}
