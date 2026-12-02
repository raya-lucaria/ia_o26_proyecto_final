using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace GangFight
{
    // Captures every press and release between two 25 Hz decisions so a short tap is never lost, and
    // replays them in order through the same button sequence an agent can emit.
    public abstract class CommandQueue : ICommandSource
    {
        protected static readonly FighterButtons[] Buttons =
        {
            FighterButtons.Jump, FighterButtons.LeftGrip, FighterButtons.RightGrip,
            FighterButtons.RaiseArms, FighterButtons.Headbutt, FighterButtons.Kick
        };
        // Holding spin sweeps the eight move directions clockwise, two decisions each: a full turn every .64 s
        // at 25 Hz. A held rival swings around and flies off when the hands let go, with the same steering an
        // agent can emit.
        private static readonly (int x, int z)[] Circle =
        {
            (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1)
        };
        private readonly Queue<bool>[] transitions = new Queue<bool>[Buttons.Length];
        private FighterButtons physical, sampled, rearm;
        private bool rearmSpin, spinning;
        private int spinStep, spinStart;

        protected CommandQueue()
        {
            for (int i = 0; i < Buttons.Length; i++)
                transitions[i] = new Queue<bool>();
        }

        public abstract string Label { get; }
        public virtual bool Connected => true;
        protected abstract bool Held(int index);
        protected abstract bool Pressed(int index);
        protected abstract bool Released(int index);
        protected abstract int AxisX();
        protected abstract int AxisZ();
        protected abstract bool SpinHeld();

        public void Poll()
        {
            if (!Connected)
                return;
            // A spin held through a round reset waits until it is let go.
            if (!SpinHeld())
                rearmSpin = false;
            for (int i = 0; i < Buttons.Length; i++)
            {
                FighterButtons button = Buttons[i];
                bool held = Held(i);
                if ((rearm & button) != 0)
                {
                    if (!held)
                        rearm &= ~button;
                    continue;
                }
                if (Pressed(i))
                    Capture(i, button, true);
                if (Released(i))
                    Capture(i, button, false);
                Capture(i, button, held);
            }
        }

        private void Capture(int index, FighterButtons button, bool held)
        {
            if (((physical & button) != 0) == held)
                return;
            physical = held ? physical | button : physical & ~button;
            transitions[index].Enqueue(held);
        }

        public FighterCommand Read()
        {
            for (int i = 0; i < Buttons.Length; i++)
                if (transitions[i].TryDequeue(out bool held))
                {
                    FighterButtons button = Buttons[i];
                    sampled = held ? sampled | button : sampled & ~button;
                }
            if (!Connected)
                return default;
            int x = AxisX(), z = AxisZ();
            if (SpinHeld() && !rearmSpin)
            {
                // The turn starts from the direction being held, if any.
                if (!spinning)
                {
                    spinStep = 0;
                    spinStart = System.Math.Max(0, System.Array.IndexOf(Circle, (x, z)));
                }
                (x, z) = Circle[(spinStart + spinStep / 2) % Circle.Length];
                spinStep = (spinStep + 1) % (Circle.Length * 2);
                spinning = true;
            }
            else
                spinning = false;
            return new FighterCommand(x, z, sampled);
        }

        // Network play: what the device reports this frame, without touching the queue. The host replays it
        // through its own queue (RemoteCommands).
        internal RemotePad Sample()
        {
            var pad = new RemotePad { Connected = Connected };
            if (!pad.Connected)
                return pad;
            for (int i = 0; i < Buttons.Length; i++)
            {
                if (Held(i))
                    pad.Held |= (byte)(1 << i);
                if (Pressed(i))
                    pad.Pressed |= (byte)(1 << i);
                if (Released(i))
                    pad.Released |= (byte)(1 << i);
            }
            pad.X = AxisX();
            pad.Z = AxisZ();
            pad.Spin = SpinHeld();
            return pad;
        }

        public void Clear()
        {
            physical = sampled = rearm = 0;
            spinning = false;
            rearmSpin = Connected && SpinHeld();
            for (int i = 0; i < Buttons.Length; i++)
            {
                transitions[i].Clear();
                if (Connected && Held(i))
                    rearm |= Buttons[i];
            }
        }

        // Polling stops while the game is paused, so `physical` still holds what was down when it paused.
        public void Resume()
        {
            if (!Connected)
                return;
            for (int i = 0; i < Buttons.Length; i++)
                if (Held(i) && (physical & Buttons[i]) == 0)
                    rearm |= Buttons[i];
        }
    }

    internal enum KeyboardLayout { Full, Left, Right }

    public sealed class KeyboardCommands : CommandQueue
    {
        private readonly KeyCode[][] keys;
        private readonly KeyCode[] up, down, left, right, spin;
        private readonly KeyboardLayout layout;

        public KeyboardCommands() : this(KeyboardLayout.Full) { }

        internal KeyboardCommands(KeyboardLayout layout)
        {
            this.layout = layout;
            switch (layout)
            {
                case KeyboardLayout.Left:
                    keys = new[]
                    {
                        new[] { KeyCode.Space }, new[] { KeyCode.Q }, new[] { KeyCode.E },
                        new[] { KeyCode.R }, new[] { KeyCode.F }, new[] { KeyCode.C }
                    };
                    up = new[] { KeyCode.W };
                    down = new[] { KeyCode.S };
                    left = new[] { KeyCode.A };
                    right = new[] { KeyCode.D };
                    spin = new[] { KeyCode.X };
                    break;
                case KeyboardLayout.Right:
                    keys = new[]
                    {
                        new[] { KeyCode.RightShift, KeyCode.Return, KeyCode.Keypad0 }, new[] { KeyCode.J, KeyCode.Keypad1 },
                        new[] { KeyCode.L, KeyCode.Keypad3 }, new[] { KeyCode.I, KeyCode.Keypad5 },
                        new[] { KeyCode.K, KeyCode.Keypad2 }, new[] { KeyCode.Comma, KeyCode.Keypad6 }
                    };
                    up = new[] { KeyCode.UpArrow };
                    down = new[] { KeyCode.DownArrow };
                    left = new[] { KeyCode.LeftArrow };
                    right = new[] { KeyCode.RightArrow };
                    spin = new[] { KeyCode.Period };
                    break;
                default:
                    keys = new[]
                    {
                        new[] { KeyCode.Space }, new[] { KeyCode.J }, new[] { KeyCode.L },
                        new[] { KeyCode.I }, new[] { KeyCode.K }, new[] { KeyCode.Comma }
                    };
                    up = new[] { KeyCode.W };
                    down = new[] { KeyCode.S };
                    left = new[] { KeyCode.A };
                    right = new[] { KeyCode.D };
                    spin = new[] { KeyCode.E };
                    break;
            }
        }

        internal KeyboardLayout Layout => layout;

        public override string Label => layout switch
        {
            KeyboardLayout.Left => "Teclado izq.",
            KeyboardLayout.Right => "Teclado der.",
            _ => "Teclado"
        };

        private static bool Any(KeyCode[] codes, System.Func<KeyCode, bool> test)
        {
            foreach (KeyCode code in codes)
                if (test(code))
                    return true;
            return false;
        }

        // Cached delegates: passing Input.GetKey as a method group allocated a new delegate on every call, about
        // twenty per frame for each keyboard player.
        private static readonly System.Func<KeyCode, bool> KeyHeld = Input.GetKey, KeyDown = Input.GetKeyDown, KeyUp = Input.GetKeyUp;

        protected override bool Held(int index) => Any(keys[index], KeyHeld);
        protected override bool Pressed(int index) => Any(keys[index], KeyDown);
        protected override bool Released(int index) => Any(keys[index], KeyUp);
        protected override int AxisX() => (Any(right, KeyHeld) ? 1 : 0) - (Any(left, KeyHeld) ? 1 : 0);
        protected override int AxisZ() => (Any(up, KeyHeld) ? 1 : 0) - (Any(down, KeyHeld) ? 1 : 0);
        protected override bool SpinHeld() => Any(spin, KeyHeld);
    }

    public sealed class GamepadCommands : CommandQueue
    {
        private readonly int index;
        private Gamepad device;

        public GamepadCommands(int index) => this.index = index;

        // Bound to the pad itself, not to its place in Gamepad.all: that list closes up when a pad drops out, which
        // handed one player's fighter to the other player's pad for the rest of the match. A reconnected pad comes
        // back as the same device.
        private Gamepad Pad
        {
            get
            {
                if (device == null && index >= 0 && index < Gamepad.all.Count)
                    device = Gamepad.all[index];
                return device != null && device.added ? device : null;
            }
        }
        public override bool Connected => Pad != null;
        public override string Label => $"Mando {index + 1}";
        private float rumbleUntil;

        // Short force feedback; the director calls Tick every frame to stop it on time.
        public void Rumble(float low, float high, float seconds)
        {
            Gamepad pad = Pad;
            if (pad == null)
                return;
            pad.SetMotorSpeeds(low, high);
            rumbleUntil = Mathf.Max(rumbleUntil, Time.unscaledTime + seconds);
        }

        public void Tick()
        {
            if (rumbleUntil > 0 && Time.unscaledTime >= rumbleUntil)
            {
                rumbleUntil = 0;
                Pad?.SetMotorSpeeds(0, 0);
            }
        }

        // Xbox layout: A jumps, LT and RT are the hands, Y raises the arms, RB headbutts, X kicks and holding
        // B spins. Start pauses.
        private bool Button(int button, System.Func<UnityEngine.InputSystem.Controls.ButtonControl, bool> test)
        {
            Gamepad pad = Pad;
            if (pad == null)
                return false;
            return button switch
            {
                0 => test(pad.buttonSouth),
                1 => test(pad.leftTrigger),
                2 => test(pad.rightTrigger),
                3 => test(pad.buttonNorth),
                4 => test(pad.rightShoulder),
                _ => test(pad.buttonWest)
            };
        }

        protected override bool Held(int button) => Button(button, b => b.isPressed);
        protected override bool Pressed(int button) => Button(button, b => b.wasPressedThisFrame);
        protected override bool Released(int button) => Button(button, b => b.wasReleasedThisFrame);
        protected override bool SpinHeld() => Pad is { } pad && pad.buttonEast.isPressed;

        private Vector2 Stick()
        {
            Gamepad pad = Pad;
            if (pad == null)
                return Vector2.zero;
            Vector2 stick = pad.leftStick.ReadValue();
            Vector2 dpad = pad.dpad.ReadValue();
            return stick.sqrMagnitude > dpad.sqrMagnitude ? stick : dpad;
        }

        protected override int AxisX() => Digital(Stick().x);
        protected override int AxisZ() => Digital(Stick().y);
        // The dead zone ignores small stick drift.
        private static int Digital(float value) => value >= .35f ? 1 : value <= -.35f ? -1 : 0;
    }

    // Menu navigation from any keyboard or gamepad.
    public static class MenuInput
    {
        private static float repeat;
        private static Vector2Int held;

        public static Vector2Int Direction()
        {
            Vector2Int raw = Vector2Int.zero;
            if (Input.GetKey(KeyCode.UpArrow) || Input.GetKey(KeyCode.W)) raw.y++;
            if (Input.GetKey(KeyCode.DownArrow) || Input.GetKey(KeyCode.S)) raw.y--;
            if (Input.GetKey(KeyCode.RightArrow) || Input.GetKey(KeyCode.D)) raw.x++;
            if (Input.GetKey(KeyCode.LeftArrow) || Input.GetKey(KeyCode.A)) raw.x--;
            foreach (Gamepad pad in Gamepad.all)
            {
                Vector2 v = pad.leftStick.ReadValue() + pad.dpad.ReadValue();
                if (v.y > .5f) raw.y = 1;
                if (v.y < -.5f) raw.y = -1;
                if (v.x > .5f) raw.x = 1;
                if (v.x < -.5f) raw.x = -1;
            }
            raw.x = Mathf.Clamp(raw.x, -1, 1);
            raw.y = Mathf.Clamp(raw.y, -1, 1);
            if (raw == Vector2Int.zero)
            {
                held = raw;
                return raw;
            }
            if (raw != held)
            {
                held = raw;
                repeat = .38f;
                return raw;
            }
            repeat -= Time.unscaledDeltaTime;
            if (repeat > 0)
                return Vector2Int.zero;
            repeat = .12f;
            return raw;
        }

        public static bool Confirm()
        {
            // Alt+Enter toggles fullscreen and must not also pick the highlighted item.
            bool alt = Input.GetKey(KeyCode.LeftAlt) || Input.GetKey(KeyCode.RightAlt);
            if (!alt && (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter)) || Input.GetKeyDown(KeyCode.Space))
                return true;
            foreach (Gamepad pad in Gamepad.all)
                if (pad.buttonSouth.wasPressedThisFrame || pad.startButton.wasPressedThisFrame)
                    return true;
            return false;
        }

        public static bool Back()
        {
            if (Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.Backspace))
                return true;
            foreach (Gamepad pad in Gamepad.all)
                if (pad.buttonEast.wasPressedThisFrame)
                    return true;
            return false;
        }

        public static bool Pause()
        {
            if (Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.P))
                return true;
            foreach (Gamepad pad in Gamepad.all)
                if (pad.startButton.wasPressedThisFrame)
                    return true;
            return false;
        }
    }
}
