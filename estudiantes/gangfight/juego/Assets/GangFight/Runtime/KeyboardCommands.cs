using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace GangFight
{
    // Captures every press and release between two 25 Hz decisions so a short tap is never lost, and
    // replays them in order through the same button sequence an agent can emit.
    internal abstract class CommandQueue : ICommandSource
    {
        protected static readonly FighterButtons[] Buttons =
        {
            FighterButtons.Jump, FighterButtons.LeftGrip, FighterButtons.RightGrip,
            FighterButtons.RaiseArms, FighterButtons.Headbutt, FighterButtons.Kick
        };
        private readonly Queue<bool>[] transitions = new Queue<bool>[Buttons.Length];
        private FighterButtons physical, sampled, rearm;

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

        public void Poll()
        {
            if (!Connected)
                return;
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
            return Connected ? new FighterCommand(AxisX(), AxisZ(), sampled) : default;
        }

        public void Clear()
        {
            physical = sampled = rearm = 0;
            for (int i = 0; i < Buttons.Length; i++)
            {
                transitions[i].Clear();
                if (Connected && Held(i))
                    rearm |= Buttons[i];
            }
        }
    }

    internal enum KeyboardLayout { Full, Left, Right }

    internal sealed class KeyboardCommands : CommandQueue
    {
        private readonly KeyCode[][] keys;
        private readonly KeyCode[] up, down, left, right;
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
                    break;
            }
        }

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

        protected override bool Held(int index) => Any(keys[index], Input.GetKey);
        protected override bool Pressed(int index) => Any(keys[index], Input.GetKeyDown);
        protected override bool Released(int index) => Any(keys[index], Input.GetKeyUp);
        protected override int AxisX() => (Any(right, Input.GetKey) ? 1 : 0) - (Any(left, Input.GetKey) ? 1 : 0);
        protected override int AxisZ() => (Any(up, Input.GetKey) ? 1 : 0) - (Any(down, Input.GetKey) ? 1 : 0);
    }

    internal sealed class GamepadCommands : CommandQueue
    {
        private readonly int index;

        public GamepadCommands(int index) => this.index = index;

        private Gamepad Pad => index < Gamepad.all.Count ? Gamepad.all[index] : null;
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

        private bool Button(int button, System.Func<UnityEngine.InputSystem.Controls.ButtonControl, bool> test)
        {
            Gamepad pad = Pad;
            if (pad == null)
                return false;
            return button switch
            {
                0 => test(pad.buttonSouth),
                1 => test(pad.leftTrigger) || test(pad.leftShoulder),
                2 => test(pad.rightTrigger) || test(pad.rightShoulder),
                3 => test(pad.buttonNorth),
                4 => test(pad.buttonWest),
                _ => test(pad.buttonEast)
            };
        }

        protected override bool Held(int button) => Button(button, b => b.isPressed);
        protected override bool Pressed(int button) => Button(button, b => b.wasPressedThisFrame);
        protected override bool Released(int button) => Button(button, b => b.wasReleasedThisFrame);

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
        private static int Digital(float value) => value > .42f ? 1 : value < -.42f ? -1 : 0;
    }

    // Menu navigation from any keyboard or gamepad.
    internal static class MenuInput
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
            if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.KeypadEnter))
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
