using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace GangFight
{
    // Human controls share the same discrete command stream as bots and replays.
    public sealed class KeyboardCommands : IDisposable
    {
        private static readonly (string key, string pad, FighterButtons button)[] Bindings =
        {
            ("space", "buttonSouth", FighterButtons.Jump),
            ("j", "leftTrigger", FighterButtons.LeftGrip),
            ("l", "rightTrigger", FighterButtons.RightGrip),
            ("i", "buttonNorth", FighterButtons.RaiseArms),
            ("k", "rightShoulder", FighterButtons.Headbutt),
            ("comma", "buttonWest", FighterButtons.Kick)
        };
        private static readonly (int x, int z)[] Circle =
        {
            (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1)
        };
        private readonly InputActionMap map = new("GangFight human");
        private readonly InputAction[] actions = new InputAction[Bindings.Length];
        private readonly Queue<bool>[] transitions = new Queue<bool>[Bindings.Length];
        private readonly InputAction movement, spin, restart;
        private FighterButtons physical, sampled, rearm;
        private bool rearmSpin, spinning;
        private int spinStep, spinStart;

        public bool GamepadConnected => Gamepad.current != null;
        public bool RestartPressed => restart.WasPressedThisFrame();

        public KeyboardCommands()
        {
            for (int i = 0; i < Bindings.Length; i++)
            {
                int index = i;
                var binding = Bindings[i];
                transitions[i] = new Queue<bool>();
                var action = actions[i] = map.AddAction(binding.button.ToString(), InputActionType.Button);
                action.AddBinding("<Keyboard>/" + binding.key);
                action.AddBinding("<Gamepad>/" + binding.pad);
                action.performed += _ => Capture(index, binding.button, true);
                action.canceled += _ => Capture(index, binding.button, false);
            }
            movement = map.AddAction("Move", InputActionType.Value);
            movement.AddBinding("<Gamepad>/leftStick");
            movement.AddCompositeBinding("2DVector")
                .With("Up", "<Keyboard>/w").With("Down", "<Keyboard>/s")
                .With("Left", "<Keyboard>/a").With("Right", "<Keyboard>/d");
            spin = map.AddAction("Spin", InputActionType.Button);
            spin.AddBinding("<Gamepad>/buttonEast");
            spin.AddBinding("<Keyboard>/e");
            restart = map.AddAction("Restart", InputActionType.Button);
            restart.AddBinding("<Gamepad>/start");
            restart.AddBinding("<Keyboard>/r");
            map.Enable();
        }

        private void Capture(int index, FighterButtons button, bool held)
        {
            if ((rearm & button) != 0)
            {
                if (!held)
                    rearm &= ~button;
                return;
            }
            if (((physical & button) != 0) == held)
                return;
            physical = held ? physical | button : physical & ~button;
            transitions[index].Enqueue(held);
        }

        public FighterCommand Read()
        {
            for (int i = 0; i < Bindings.Length; i++)
                if (transitions[i].Count > 0)
                {
                    bool held = transitions[i].Dequeue();
                    FighterButtons button = Bindings[i].button;
                    sampled = held ? sampled | button : sampled & ~button;
                }
            Vector2 move = movement.ReadValue<Vector2>();
            int x = Axis(move.x), z = Axis(move.y);
            bool heldSpin = spin.IsPressed();
            if (!heldSpin)
                rearmSpin = false;
            if (heldSpin && !rearmSpin)
            {
                if (!spinning)
                {
                    spinStep = 0;
                    spinStart = 0;
                    for (int i = 0; i < Circle.Length; i++)
                        if (Circle[i] == (x, z))
                            spinStart = i;
                }
                // An eight-direction sweep uses the existing physical steering and throw system.
                // Two decisions per direction at 25 Hz: one revolution every .64 seconds.
                (x, z) = Circle[(spinStart + spinStep / 2) % Circle.Length];
                spinStep = (spinStep + 1) % 16;
                spinning = true;
            }
            else
                spinning = false;
            return new FighterCommand(x, z, sampled);
        }

        public void Clear()
        {
            physical = sampled = rearm = 0;
            spinning = false;
            rearmSpin = spin.IsPressed();
            for (int i = 0; i < Bindings.Length; i++)
            {
                transitions[i].Clear();
                if (actions[i].IsPressed())
                    rearm |= Bindings[i].button;
            }
        }

        public void SetFocus(bool focused)
        {
            if (!focused)
                map.Disable();
            else
                map.Enable();
            Clear();
        }

        private static int Axis(float value) => Mathf.Abs(value) >= .35f ? Math.Sign(value) : 0;

        public void Dispose() => map.Dispose();
    }
}
