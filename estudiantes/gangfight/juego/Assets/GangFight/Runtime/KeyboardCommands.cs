using System.Collections.Generic;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;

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
        // agent can emit. The spin bit also lets a fighter plant its feet when turning with a prop.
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
        protected abstract (int x, int z) Axes();
        protected abstract bool SpinHeld();
        // Reads analog controls once before Held, Pressed and Released are asked.
        protected virtual void Refresh() { }

        public void Poll()
        {
            if (!Connected)
                return;
            Refresh();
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
            (int x, int z) = Axes();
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
            return new FighterCommand(x, z, sampled | (spinning ? FighterButtons.Spin : 0));
        }

        // Network play: what the device reports this frame, without touching the queue. The host replays it
        // through its own queue (RemoteCommands).
        internal RemotePad Sample()
        {
            var pad = new RemotePad { Connected = Connected };
            if (!pad.Connected)
                return pad;
            Refresh();
            for (int i = 0; i < Buttons.Length; i++)
            {
                if (Held(i))
                    pad.Held |= (byte)(1 << i);
                if (Pressed(i))
                    pad.Pressed |= (byte)(1 << i);
                if (Released(i))
                    pad.Released |= (byte)(1 << i);
            }
            (pad.X, pad.Z) = Axes();
            pad.Spin = SpinHeld();
            return pad;
        }

        public void Clear()
        {
            physical = sampled = rearm = 0;
            spinning = false;
            bool connected = Connected;
            if (connected)
                Refresh();
            rearmSpin = connected && SpinHeld();
            for (int i = 0; i < Buttons.Length; i++)
            {
                transitions[i].Clear();
                if (connected && Held(i))
                    rearm |= Buttons[i];
            }
        }

        // Polling stops while the game is paused, so `physical` still holds what was down when it paused. A button
        // pressed to leave the pause (A on "CONTINUAR", B to go back) waits for its release instead of jumping or
        // spinning the fighter.
        public virtual void Resume()
        {
            if (!Connected)
                return;
            Refresh();
            for (int i = 0; i < Buttons.Length; i++)
                if (Held(i) && (physical & Buttons[i]) == 0)
                    rearm |= Buttons[i];
            if (SpinHeld() && !spinning)
                rearmSpin = true;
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
        protected override (int x, int z) Axes() => ((Any(right, KeyHeld) ? 1 : 0) - (Any(left, KeyHeld) ? 1 : 0),
            (Any(up, KeyHeld) ? 1 : 0) - (Any(down, KeyHeld) ? 1 : 0));
        protected override bool SpinHeld() => Any(spin, KeyHeld);
    }

    // One pad, bound to the device itself rather than to its place in Gamepad.all: that list closes up when a pad drops
    // out, which handed one player's fighter to another player's pad. A pad that reconnects comes back as the same
    // device, so its seat picks it up again on its own.
    //
    // Buttons by position, so the same thumb does the same thing on every pad:
    //   South (A, Cross) jumps · LT/RT (L2/R2) are the hands · North (Y, Triangle) raises the arms
    //   RB or LB (R1 or L1) headbutts · West (X, Square) kicks · hold East (B, Circle) to spin · Start/Options pauses.
    public sealed class GamepadCommands : CommandQueue
    {
        // A grip needs under a third of the trigger's travel and lets go a little below where it caught, so a resting
        // finger or a worn trigger does not flutter the hand open and closed.
        public const float TriggerPress = .3f, TriggerRelease = .18f;
        private readonly StickCompass compass = new();
        private Gamepad pad;
        private TriggerPair triggers;
        private TriggerState left, right;
        private bool leftPressed, rightPressed, leftReleased, rightReleased;

        private struct TriggerState
        {
            public bool Held;
            public uint Presses, Releases;

            public void Read(float value)
            {
                bool next = value >= (Held ? TriggerRelease : TriggerPress);
                if (next == Held)
                    return;
                Held = next;
                if (next)
                    Presses++;
                else
                    Releases++;
            }
        }

        private sealed class TriggerPair
        {
            private static readonly ConditionalWeakTable<Gamepad, TriggerPair> Devices = new();
            public TriggerState Left, Right;

            static TriggerPair() => InputSystem.onEvent += Record;

            public static TriggerPair For(Gamepad pad) => Devices.GetValue(pad, device =>
            {
                var pair = new TriggerPair();
                pair.Left.Read(device.leftTrigger.ReadValue());
                pair.Right.Read(device.rightTrigger.ReadValue());
                return pair;
            });

            private static void Record(InputEventPtr input, InputDevice device)
            {
                if (device is not Gamepad pad || !Devices.TryGetValue(pad, out TriggerPair pair))
                    return;

                // Keep both edges of a tap even when the device sends them in the same frame.
                if (pad.leftTrigger.ReadValueFromEvent(input, out float left))
                    pair.Left.Read(left);
                if (pad.rightTrigger.ReadValueFromEvent(input, out float right))
                    pair.Right.Read(right);
            }
        }

        public GamepadCommands(Gamepad pad) => Rebind(pad);

        public Gamepad Device => pad;
        public override bool Connected => pad != null && pad.added;
        public override string Label => Pads.NameOf(pad);
        // The camera's heading (degrees clockwise from +Z). The director keeps it current so that up on the stick
        // walks up the screen on stages whose camera is turned a little.
        public float ViewYaw { get; set; }

        // A seat whose pad dropped out takes another one. Buttons already held on it wait for a release.
        public void Rebind(Gamepad next)
        {
            pad = next;
            triggers = pad != null ? TriggerPair.For(pad) : null;
            left = triggers?.Left ?? default;
            right = triggers?.Right ?? default;
            compass.Reset();
            Clear();
        }

        protected override void Refresh()
        {
            // Read the state as well, for device resets that do not carry a trigger event.
            triggers.Left.Read(pad.leftTrigger.ReadValue());
            triggers.Right.Read(pad.rightTrigger.ReadValue());
            leftPressed = triggers.Left.Presses != left.Presses;
            rightPressed = triggers.Right.Presses != right.Presses;
            leftReleased = triggers.Left.Releases != left.Releases;
            rightReleased = triggers.Right.Releases != right.Releases;
            left = triggers.Left;
            right = triggers.Right;
        }

        protected override bool Held(int button) => button switch
        {
            0 => pad.buttonSouth.isPressed,
            1 => left.Held,
            2 => right.Held,
            3 => pad.buttonNorth.isPressed,
            4 => pad.rightShoulder.isPressed || pad.leftShoulder.isPressed,
            _ => pad.buttonWest.isPressed
        };

        protected override bool Pressed(int button) => button switch
        {
            0 => pad.buttonSouth.wasPressedThisFrame,
            1 => leftPressed,
            2 => rightPressed,
            3 => pad.buttonNorth.wasPressedThisFrame,
            4 => pad.rightShoulder.wasPressedThisFrame || pad.leftShoulder.wasPressedThisFrame,
            _ => pad.buttonWest.wasPressedThisFrame
        };

        protected override bool Released(int button) => button switch
        {
            0 => pad.buttonSouth.wasReleasedThisFrame,
            1 => leftReleased,
            2 => rightReleased,
            3 => pad.buttonNorth.wasReleasedThisFrame,
            // Letting go of one bumper while the other stays down is not a release.
            4 => (pad.rightShoulder.wasReleasedThisFrame || pad.leftShoulder.wasReleasedThisFrame) && !Held(4),
            _ => pad.buttonWest.wasReleasedThisFrame
        };

        protected override bool SpinHeld() => pad.buttonEast.isPressed;

        protected override (int x, int z) Axes()
        {
            // The d-pad is exact, so it skips the stick's hysteresis.
            Vector2 dpad = pad.dpad.ReadValue();
            if (dpad.sqrMagnitude > .25f)
                return compass.Read(dpad.x, dpad.y, ViewYaw, sticky: false);
            Vector2 stick = pad.leftStick.ReadValue();
            return compass.Read(stick.x, stick.y, ViewYaw);
        }
    }

    // Menu navigation from any keyboard or gamepad. It also remembers which kind of device was used last, so the
    // on-screen prompts can show that device's buttons.
    public static class MenuInput
    {
        private static float repeat;
        private static Vector2Int held;
        private static int trackedFrame = -1;
        private static bool usingPad, decided;
        private static Gamepad lastPad;

        // The frame the menu last moved, for its sound.
        internal static int MovedAt { get; private set; } = -1;

        // The pad that was used last, or the first one connected.
        internal static Gamepad LastPad => lastPad != null && lastPad.added ? lastPad : Gamepad.all.Count > 0 ? Gamepad.all[0] : null;

        // What the prompts should show: the last device touched; pads win at startup if one is connected.
        internal static Scheme Scheme
        {
            get
            {
                Track();
                return usingPad && LastPad is { } pad ? Scheme.Gamepad(Pads.FamilyOf(pad)) : Scheme.Keyboard();
            }
        }

        internal static void Track()
        {
            if (trackedFrame == Time.frameCount)
                return;
            trackedFrame = Time.frameCount;
            if (!decided && Time.frameCount > 2)
            {
                decided = true;
                usingPad = Gamepad.all.Count > 0;
            }
            if (Keyboard.current != null && Keyboard.current.anyKey.wasPressedThisFrame)
                usingPad = false;
            foreach (Gamepad pad in Gamepad.all)
                if (pad.wasUpdatedThisFrame && Touched(pad))
                {
                    usingPad = decided = true;
                    lastPad = pad;
                }
        }

        private static bool Touched(Gamepad pad) =>
            pad.buttonSouth.wasPressedThisFrame || pad.buttonEast.wasPressedThisFrame || pad.buttonWest.wasPressedThisFrame ||
            pad.buttonNorth.wasPressedThisFrame || pad.startButton.wasPressedThisFrame || pad.selectButton.wasPressedThisFrame ||
            pad.leftShoulder.wasPressedThisFrame || pad.rightShoulder.wasPressedThisFrame ||
            pad.leftTrigger.wasPressedThisFrame || pad.rightTrigger.wasPressedThisFrame ||
            pad.dpad.ReadValue().sqrMagnitude > .25f || pad.leftStick.ReadValue().sqrMagnitude > .36f;

        public static Vector2Int Direction()
        {
            Track();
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
                MovedAt = Time.frameCount;
                return raw;
            }
            repeat -= Time.unscaledDeltaTime;
            if (repeat > 0)
                return Vector2Int.zero;
            repeat = .12f;
            MovedAt = Time.frameCount;
            return raw;
        }

        // Enter, Space, or A/Cross on any pad. Start/Options also confirms, except in the pause menu, where it only
        // toggles the pause and must not pick the highlighted item.
        public static bool Confirm(bool start = true)
        {
            // Alt+Enter toggles fullscreen and must not also pick the highlighted item.
            bool alt = Input.GetKey(KeyCode.LeftAlt) || Input.GetKey(KeyCode.RightAlt);
            if (!alt && (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter)) || Input.GetKeyDown(KeyCode.Space))
                return true;
            foreach (Gamepad pad in Gamepad.all)
                if (pad.buttonSouth.wasPressedThisFrame || start && pad.startButton.wasPressedThisFrame)
                    return true;
            return false;
        }

        // Esc, Backspace, or B/Circle on any pad. In the pause menu Esc already toggles the pause, so it is left out.
        public static bool Back(bool escape = true)
        {
            if (escape && Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.Backspace))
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

        // The pad that confirmed this frame (A/Cross or Start/Options), or null for the keyboard and mouse.
        internal static Gamepad Pressing()
        {
            foreach (Gamepad pad in Gamepad.all)
                if (pad.buttonSouth.wasPressedThisFrame || pad.startButton.wasPressedThisFrame)
                    return pad;
            return null;
        }

        // A pad that pressed A/Cross this frame and is not in `taken`, or null.
        internal static Gamepad Joining(System.Func<Gamepad, bool> taken)
        {
            foreach (Gamepad pad in Gamepad.all)
                if (pad.buttonSouth.wasPressedThisFrame && !taken(pad))
                    return pad;
            return null;
        }
    }
}
