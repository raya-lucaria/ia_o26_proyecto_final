using System;
using System.Collections;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.DualShock;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.InputSystem.XInput;

namespace GangFight
{
    // --gf-pad-script: the pad flow played by virtual pads, so it can be checked without hardware. A DualSense looks at
    // CONTROLES, opens the menu (JUGAR) and becomes J1, an Xbox pad joins, the DualSense walks, pauses and resumes without
    // jumping, the Xbox pad drops out (the match pauses) and a second Xbox pad takes its place. Prints GANGFIGHT_PADS_OK,
    // or GANGFIGHT_PADS_FAIL with the step that failed. With --gf-capture DIR --gf-capture-at 9999 it also saves a
    // screenshot of each screen.
    internal sealed class PadScript : MonoBehaviour
    {
        private MatchDirector director;
        private bool jumped;

        public void Run(MatchDirector owner)
        {
            director = owner;
            StartCoroutine(Guarded());
        }

        private IEnumerator Guarded()
        {
            IEnumerator script = Script();
            string failure = null;
            while (failure == null)
            {
                object step = null;
                try
                {
                    if (!script.MoveNext())
                        break;
                    step = script.Current;
                }
                catch (Exception error)
                {
                    failure = error.Message;
                }
                if (failure == null)
                    yield return step;
            }
            Debug.Log(failure == null ? "GANGFIGHT_PADS_OK" : $"GANGFIGHT_PADS_FAIL {failure}");
            yield return new WaitForSecondsRealtime(.5f);
            Application.Quit(failure == null ? 0 : 1);
        }

        private IEnumerator Script()
        {
            // Batch runs have no window focus, and the virtual pads must still be read.
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            PadFeedback.LogVirtual = true;
            yield return Seconds(2.5f);
            var sense = InputSystem.AddDevice<DualSenseGamepadHID>("DualSense de prueba");
            var xbox = InputSystem.AddDevice<XInputController>("Xbox de prueba");
            // A real DualSense reports centered sticks at once; a virtual one starts at byte 0, hard up and left.
            Send(sense, e =>
            {
                sense.leftStick.WriteValueIntoEvent(Vector2.zero, e);
                sense.rightStick.WriteValueIntoEvent(Vector2.zero, e);
            });
            yield return Frames(3);
            Check(Pads.FamilyOf(sense) == PadFamily.PlayStation && Pads.NameOf(sense) == "DualSense", "a DualSense is a PlayStation pad");
            Check(Pads.FamilyOf(xbox) == PadFamily.Xbox && Pads.NameOf(xbox) == "Xbox", "an XInput pad is an Xbox pad");
            Check(Gamepad.all.Count == 2 && sense.leftStick.ReadValue() == Vector2.zero, "both pads are idle");

            // Touching the DualSense (Create does nothing in the menus) turns the prompts into PlayStation symbols.
            yield return Tap(sense, sense.selectButton);
            Check(MenuInput.Scheme.Pad && MenuInput.Scheme.Family == PadFamily.PlayStation, "prompts follow the DualSense");
            yield return Seconds(.3f);
            director.Snapshot("01-titulo-dualsense");
            yield return Seconds(.3f);

            // CONTROLES (after JUGAR and EN RED) with the stick, Cross to open, Circle to come back.
            yield return Push(sense, Vector2.down);
            yield return Push(sense, Vector2.down);
            yield return Tap(sense, sense.buttonSouth);
            Check(director.State == MatchDirector.Phase.Controls, "Cross opens CONTROLES");
            yield return Seconds(.3f);
            director.Snapshot("02-controles");
            yield return Seconds(.3f);
            yield return Tap(sense, sense.buttonEast);
            Check(director.State == MatchDirector.Phase.Title, "Circle goes back to the title");

            // JUGAR with Cross: the DualSense takes J1 from the keyboard seat the game starts with. The Xbox pad moves the
            // cursor up: the Input System cannot write a negative value into a virtual DualSense's normalized stick
            // bytes (it writes the center), while real pads send raw HID reports.
            yield return Push(xbox, Vector2.up);
            yield return Push(xbox, Vector2.up);
            yield return Tap(sense, sense.buttonSouth);
            Check(director.State == MatchDirector.Phase.Setup, "Cross on JUGAR opens the setup");
            Check(director.Seats[0].Kind == MatchDirector.SeatKind.Gamepad && director.Seats[0].Device == sense,
                "the DualSense that opened the menu plays J1");
            yield return Tap(xbox, xbox.buttonSouth);
            int xboxSeat = Array.FindIndex(director.Seats, s => s.Kind == MatchDirector.SeatKind.Gamepad && s.Device == xbox);
            Check(xboxSeat > 0, "A on the Xbox pad joins a seat");
            Check(director.SetupProblem == null, "the setup is ready: " + director.SetupProblem);
            yield return Seconds(.3f);
            director.Snapshot("03-preparacion");
            yield return Seconds(.3f);
            yield return Tap(sense, sense.buttonSouth); // to ¡A PELEAR!
            yield return Tap(sense, sense.buttonSouth); // fight
            float started = Time.realtimeSinceStartup;
            while (director.State != MatchDirector.Phase.Fight)
            {
                if (Time.realtimeSinceStartup - started > 20)
                    Check(false, "the match starts");
                yield return null;
            }
            Check(true, "the match starts");
            int xboxSlot = Array.IndexOf(director.SeatOfSlot, xboxSeat);
            Check(director.PadOfSlot(0) == sense && director.PadOfSlot(xboxSlot) == xbox, "each pad drives its own fighter");
            director.Arena.CommandObserver += Watch;

            // The stick walks: right on screen is +X on the platform even with its camera turned 10°.
            Vector3 from = director.Arena.Get(0).Position;
            Send(sense, e => sense.leftStick.WriteValueIntoEvent(new Vector2(1, 0), e));
            yield return Seconds(1f);
            Send(sense, e => sense.leftStick.WriteValueIntoEvent(Vector2.zero, e));
            Vector3 moved = director.Arena.Get(0).Position - from;
            Check(moved.x > .25f && Mathf.Abs(moved.z) < moved.x, $"the DualSense stick walks right (moved {moved})");
            Debug.Log($"GANGFIGHT_PADS_WALK moved={moved}");
            // The first round shows tips with the buttons of J1's pad.
            yield return Seconds(.5f);
            director.Snapshot("04-pelea");
            yield return Seconds(.3f);

            // Options pauses; Circle resumes without the fighter spinning.
            yield return Tap(sense, sense.startButton);
            Check(director.Paused, "Options pauses");
            yield return Seconds(.3f);
            director.Snapshot("05-pausa");
            yield return Seconds(.3f);
            yield return Tap(sense, sense.buttonEast);
            Check(!director.Paused, "Circle resumes");
            // Options again, then Cross on CONTINUAR held down: it must not make the fighter jump.
            yield return Tap(sense, sense.startButton);
            Check(director.Paused, "Options pauses again");
            jumped = false;
            Send(sense, e => sense.buttonSouth.WriteValueIntoEvent(1f, e));
            yield return Frames(2);
            Check(!director.Paused, "Cross on CONTINUAR resumes");
            yield return Seconds(.4f);
            Check(!jumped, "the Cross that resumed does not jump");
            Send(sense, e => sense.buttonSouth.WriteValueIntoEvent(0f, e));
            yield return Seconds(.2f);

            // The Xbox pad drops out: the match pauses and waits for a pad.
            InputSystem.RemoveDevice(xbox);
            yield return Frames(3);
            Check(director.Paused && director.PadMissing(xboxSlot), "a pad that drops out pauses the match");
            yield return Seconds(.3f);
            director.Snapshot("06-mando-desconectado");
            yield return Seconds(.3f);
            // Another Xbox pad takes over with A, and the pause stays until someone resumes.
            var spare = InputSystem.AddDevice<XInputController>("Otro Xbox");
            yield return Frames(3);
            yield return Tap(spare, spare.buttonSouth);
            Check(director.PadOfSlot(xboxSlot) == spare && !director.PadMissing(xboxSlot), "A on another pad takes over the fighter");
            Check(director.Paused, "taking over does not leave the pause");
            yield return Tap(spare, spare.startButton);
            Check(!director.Paused, "Start resumes");
            yield return Seconds(.5f);
            director.Arena.CommandObserver -= Watch;
        }

        private void Watch(int slot, FighterCommand command)
        {
            if (slot == 0 && command.Has(FighterButtons.Jump))
                jumped = true;
        }

        private static void Check(bool condition, string step)
        {
            if (!condition)
                throw new InvalidOperationException(step);
            Debug.Log($"GANGFIGHT_PADS_STEP {step}");
        }

        // One state event per device and frame: an event copies the device's current state, so a second event in the
        // same frame would undo the first one's change.
        private static void Send(InputDevice device, Action<InputEventPtr> write)
        {
            using (StateEvent.From(device, out InputEventPtr eventPtr))
            {
                write(eventPtr);
                InputSystem.QueueEvent(eventPtr);
            }
        }

        private static IEnumerator Tap(Gamepad pad, UnityEngine.InputSystem.Controls.ButtonControl button)
        {
            Send(pad, e => button.WriteValueIntoEvent(1f, e));
            yield return Frames(2);
            Send(pad, e => button.WriteValueIntoEvent(0f, e));
            yield return Frames(2);
        }

        private static IEnumerator Push(Gamepad pad, Vector2 direction)
        {
            Send(pad, e => pad.leftStick.WriteValueIntoEvent(direction, e));
            yield return Frames(2);
            Send(pad, e => pad.leftStick.WriteValueIntoEvent(Vector2.zero, e));
            yield return Frames(2);
        }

        private static IEnumerator Frames(int count)
        {
            for (int i = 0; i < count; i++)
                yield return null;
        }

        private static WaitForSecondsRealtime Seconds(float seconds) => new(seconds);
    }
}
