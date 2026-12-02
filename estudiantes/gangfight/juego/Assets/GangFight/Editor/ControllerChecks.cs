using System;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.DualShock;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.InputSystem.Switch;
using UnityEngine.InputSystem.XInput;

namespace GangFight.Editor
{
    // Uses virtual devices. A physical controller is still needed to check its OS connection, rumble and light bar.
    public static class ControllerChecks
    {
        [MenuItem("GangFight/Pruebas/Controles de mando")]
        public static void Run()
        {
            var pad = InputSystem.AddDevice<Gamepad>();
            try
            {
                var controls = new GamepadCommands(pad);
                void Send(GamepadState state)
                {
                    InputSystem.QueueStateEvent(pad, state);
                    InputSystem.Update();
                    // The play session polls every source once per frame.
                    controls.Poll();
                }
                Send(default);
                Require(controls.Connected, "virtual gamepad detected");
                Send(new GamepadState { leftStick = new Vector2(1, -1) });
                var move = controls.Read();
                Require(move.X == 1 && move.Z == -1, "left stick moves across arena");
                Send(new GamepadState { leftStick = new Vector2(.05f, -.05f) });
                move = controls.Read();
                Require(move.X == 0 && move.Z == 0, "stick drift is ignored");

                // Eight 45° sectors with a little hysteresis, so a stick held between two does not flicker.
                Send(new GamepadState { leftStick = Angle(30) });
                Require(Same(controls.Read(), 1, 1), "30° is the up-right diagonal");
                Send(new GamepadState { leftStick = Angle(17) });
                Require(Same(controls.Read(), 1, 1), "a stick drifting back stays on its diagonal");
                Send(new GamepadState { leftStick = Angle(8) });
                Require(Same(controls.Read(), 0, 1), "well inside the next sector it switches");
                Send(default);
                Require(Same(controls.Read(), 0, 0), "a centered stick stops");
                // On a stage whose camera is turned, up on the stick still walks up the screen.
                controls.ViewYaw = -10;
                Send(new GamepadState { leftStick = Angle(30) });
                Require(Same(controls.Read(), 0, 1), "the camera's heading turns the stick");
                controls.ViewYaw = 0;
                Send(new GamepadState().WithButton(GamepadButton.DpadRight));
                Require(Same(controls.Read(), 1, 0), "the d-pad moves too");
                Send(default);
                controls.Read();

                Send(new GamepadState().WithButton(GamepadButton.South).WithButton(GamepadButton.West));
                Send(default); // Complete taps between two decisions must survive.
                Require(controls.Read().Buttons == (FighterButtons.Jump | FighterButtons.Kick), "A jumps and X kicks, even on fast taps");
                Require(controls.Read().Buttons == 0, "fast taps release on the next decision");

                Send(new GamepadState { leftTrigger = 1, rightTrigger = 1 });
                Require(controls.Read().Buttons == (FighterButtons.LeftGrip | FighterButtons.RightGrip), "LT and RT act independently");
                Send(new GamepadState { rightTrigger = 1 });
                Require(controls.Read().Buttons == FighterButtons.RightGrip, "left release preserves right grip");
                controls.Clear();
                Require(controls.Read().Buttons == 0, "round reset suppresses a held trigger");
                Send(default);
                Send(new GamepadState { rightTrigger = 1 });
                Require(controls.Read().Has(FighterButtons.RightGrip), "trigger rearms after release");
                Send(default);
                controls.Read();

                // A grip catches at under a third of the travel and only lets go below where it caught.
                Send(new GamepadState { leftTrigger = .25f });
                Require(!controls.Read().Has(FighterButtons.LeftGrip), "a resting finger does not grip");
                Send(new GamepadState { leftTrigger = .4f });
                Require(controls.Read().Has(FighterButtons.LeftGrip), "a light pull grips");
                Send(new GamepadState { leftTrigger = .22f });
                Require(controls.Read().Has(FighterButtons.LeftGrip), "easing off a little keeps the grip");
                Send(new GamepadState { leftTrigger = .1f });
                Require(!controls.Read().Has(FighterButtons.LeftGrip), "letting go opens the hand");
                Send(default);
                controls.Read();

                Send(new GamepadState().WithButton(GamepadButton.East));
                var first = controls.Read();
                Require(first.X == 0 && first.Z == 1, "B begins rotation");
                for (int i = 1; i < 16; i++)
                {
                    var step = controls.Read();
                    Require(step.X != 0 || step.Z != 0, "spin keeps steering");
                }
                var again = controls.Read();
                Require(again.X == first.X && again.Z == first.Z, "B completes a repeatable revolution");
                controls.Clear();
                Require(controls.Read().X == 0 && controls.Read().Z == 0, "held B cannot restart rotation after round reset");
                Send(default);
                Send(new GamepadState().WithButton(GamepadButton.East));
                Require(controls.Read().Z == 1, "B rearms after release");
                Send(default);
                Require(controls.Read().X == 0 && controls.Read().Z == 0, "releasing B stops automatic steering");

                Send(new GamepadState().WithButton(GamepadButton.North).WithButton(GamepadButton.RightShoulder));
                Require(controls.Read().Buttons == (FighterButtons.RaiseArms | FighterButtons.Headbutt), "Y raises arms and RB headbutts");
                Send(default);
                controls.Read();
                // LB headbutts too, so the hand that is not gripping can do it; one bumper let go while the other is
                // down is not a release.
                Send(new GamepadState().WithButton(GamepadButton.LeftShoulder));
                Require(controls.Read().Buttons == FighterButtons.Headbutt, "LB headbutts");
                Send(new GamepadState().WithButton(GamepadButton.LeftShoulder).WithButton(GamepadButton.RightShoulder));
                Send(new GamepadState().WithButton(GamepadButton.RightShoulder));
                Require(controls.Read().Buttons == FighterButtons.Headbutt && controls.Read().Buttons == FighterButtons.Headbutt,
                    "swapping bumpers keeps one headbutt");
                Send(default);
                controls.Read();

                // The pause stops polling. A button pressed to leave it waits for its release.
                InputSystem.QueueStateEvent(pad, new GamepadState().WithButton(GamepadButton.South));
                InputSystem.Update();
                controls.Resume();
                Send(new GamepadState().WithButton(GamepadButton.South));
                Require(controls.Read().Buttons == 0, "A that left the pause does not jump");
                Send(default);
                Send(new GamepadState().WithButton(GamepadButton.South));
                Require(controls.Read().Has(FighterButtons.Jump), "A jumps again after its release");
                Send(default);
                controls.Read();

                // In the game Start pauses (MenuInput.Pause) and the pause menu restarts the round. Outside Play
                // the press-this-frame flag that MenuInput reads does not update, so only check Start stays free.
                Send(new GamepadState().WithButton(GamepadButton.Start));
                Require(pad.startButton.isPressed && controls.Read().Buttons == 0, "Start stays free for the pause menu");
                Send(default);
                Send(new GamepadState { leftTrigger = 1 });
                Require(controls.Read().Has(FighterButtons.LeftGrip), "LT grips before the disconnect");
                InputSystem.RemoveDevice(pad);
                InputSystem.Update();
                controls.Poll();
                Require(!controls.Connected && controls.Read().Buttons == 0, "disconnect releases held controls");

                Families();
                StaysWithItsPad();
                Debug.Log("GANGFIGHT_CONTROLLER_OK");
            }
            finally
            {
                if (pad.added)
                    InputSystem.RemoveDevice(pad);
            }
        }

        // Prompts and names follow the controller family, whatever the connection.
        private static void Families()
        {
            var sense = InputSystem.AddDevice<DualSenseGamepadHID>();
            var xbox = InputSystem.AddDevice<XInputController>();
            var pro = InputSystem.AddDevice<SwitchProControllerHID>();
            var plain = InputSystem.AddDevice<Gamepad>();
            try
            {
                Require(Pads.FamilyOf(sense) == PadFamily.PlayStation && Pads.NameOf(sense) == "DualSense", "a DualSense is a PlayStation pad");
                Require(Pads.FamilyOf(xbox) == PadFamily.Xbox && Pads.NameOf(xbox) == "Xbox", "an XInput pad is an Xbox pad");
                Require(Pads.FamilyOf(pro) == PadFamily.Nintendo, "a Switch Pro pad is a Nintendo pad");
                Require(Pads.FamilyOf(plain) == PadFamily.Generic && Pads.NameOf(plain) == "Mando", "an unknown pad is a generic one");
                Require(PadLabels.Of(PadFamily.PlayStation, PadControl.RightTrigger) == "R2" &&
                    PadLabels.Of(PadFamily.Xbox, PadControl.RightTrigger) == "RT", "triggers are named per family");

                // The DualSense reads like any pad: Cross jumps and R2 grips.
                var controls = new GamepadCommands(sense);
                using (StateEvent.From(sense, out var eventPtr))
                {
                    sense.leftStick.WriteValueIntoEvent(Vector2.zero, eventPtr);
                    sense.rightTrigger.WriteValueIntoEvent(1f, eventPtr);
                    sense.buttonSouth.WriteValueIntoEvent(1f, eventPtr);
                    InputSystem.QueueEvent(eventPtr);
                }
                InputSystem.Update();
                controls.Poll();
                Require(controls.Read().Buttons == (FighterButtons.Jump | FighterButtons.RightGrip), "Cross jumps and R2 grips on a DualSense");
            }
            finally
            {
                foreach (InputDevice device in new InputDevice[] { sense, xbox, pro, plain })
                    if (device.added)
                        InputSystem.RemoveDevice(device);
            }
        }

        // Gamepad.all closes up when a pad drops out. Commands stay with their own pad, not with a place in that list.
        private static void StaysWithItsPad()
        {
            var first = InputSystem.AddDevice<Gamepad>();
            var second = InputSystem.AddDevice<Gamepad>();
            try
            {
                var controls = new GamepadCommands(second);
                InputSystem.RemoveDevice(first);
                InputSystem.QueueStateEvent(second, new GamepadState().WithButton(GamepadButton.West));
                InputSystem.Update();
                controls.Poll();
                Require(Gamepad.all.Count >= 1 && controls.Device == second && controls.Read().Buttons == FighterButtons.Kick,
                    "a pad keeps its fighter when another pad drops out");
                // Another pad can take over a seat; what it holds waits for a release.
                var spare = InputSystem.AddDevice<Gamepad>();
                InputSystem.QueueStateEvent(spare, new GamepadState().WithButton(GamepadButton.South));
                InputSystem.Update();
                controls.Rebind(spare);
                controls.Poll();
                Require(controls.Device == spare && controls.Read().Buttons == 0, "a pad that takes over starts with its buttons released");
                InputSystem.RemoveDevice(spare);
            }
            finally
            {
                foreach (InputDevice device in new InputDevice[] { first, second })
                    if (device.added)
                        InputSystem.RemoveDevice(device);
            }
        }

        // A full stick at `degrees` clockwise from up.
        private static Vector2 Angle(float degrees) =>
            new(Mathf.Sin(degrees * Mathf.Deg2Rad), Mathf.Cos(degrees * Mathf.Deg2Rad));

        private static bool Same(FighterCommand command, int x, int z) => command.X == x && command.Z == z;

        private static void Require(bool value, string description)
        {
            if (!value)
                throw new InvalidOperationException("Controller check failed: " + description);
        }
    }
}
