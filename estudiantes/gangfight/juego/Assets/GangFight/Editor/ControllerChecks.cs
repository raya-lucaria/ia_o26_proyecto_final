using System;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;

namespace GangFight.Editor
{
    // Uses a virtual device. A physical controller is still needed to check its OS connection.
    public static class ControllerChecks
    {
        [MenuItem("GangFight/Pruebas/Controles de mando")]
        public static void Run()
        {
            var pad = InputSystem.AddDevice<Gamepad>();
            try
            {
                int index = -1;
                for (int i = 0; i < Gamepad.all.Count; i++)
                    if (Gamepad.all[i] == pad)
                        index = i;
                var controls = new GamepadCommands(index);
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
                Debug.Log("GANGFIGHT_CONTROLLER_OK");
            }
            finally
            {
                if (pad.added)
                    InputSystem.RemoveDevice(pad);
            }
        }

        private static void Require(bool value, string description)
        {
            if (!value)
                throw new InvalidOperationException("Controller check failed: " + description);
        }
    }
}
