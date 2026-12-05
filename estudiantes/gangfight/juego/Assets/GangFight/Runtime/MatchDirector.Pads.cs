using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.InputSystem;

namespace GangFight
{
    // Which pad plays which seat, pads that drop out mid-match, and the light bars and rumble that go back to them.
    internal sealed partial class MatchDirector
    {
        private bool padDropped;

        // The pad a match slot plays with right now (null for CPUs, keyboards, or a seat that lost its pad).
        internal Gamepad PadOfSlot(int slot) =>
            humans != null && slot >= 0 && slot < humans.Length && humans[slot] is GamepadCommands pad ? pad.Device : null;

        // A human slot that plays with a pad that is not connected.
        internal bool PadMissing(int slot) =>
            humans != null && slot >= 0 && slot < humans.Length && humans[slot] is GamepadCommands { Connected: false };

        internal bool AnyPadMissing
        {
            get
            {
                for (int slot = 0; humans != null && slot < humans.Length; slot++)
                    if (PadMissing(slot))
                        return true;
                return false;
            }
        }

        // Whether a pad already plays: in a match, in the slots; in the menus, in the seats.
        internal bool PadSeated(Gamepad pad)
        {
            if (humans != null)
            {
                foreach (ICommandSource source in humans)
                    if (source is GamepadCommands commands && commands.Device == pad)
                        return true;
                return false;
            }
            foreach (Seat seat in Seats)
                if (seat.Kind == SeatKind.Gamepad && seat.Device == pad)
                    return true;
            return false;
        }

        // Pad seats that the connected pads cannot fill.
        internal int MissingPads
        {
            get
            {
                int seats = 0;
                foreach (Seat seat in Seats)
                    if (seat.Kind == SeatKind.Gamepad)
                        seats++;
                return Math.Max(0, seats - Gamepad.all.Count);
            }
        }

        // The seat a pad that presses A in the setup takes: one waiting for a pad, else the first empty seat, else the
        // first CPU seat; -1 when every seat is played by someone.
        internal int JoinSeat
        {
            get
            {
                int seat = Array.FindIndex(Seats, s => s.Kind == SeatKind.Gamepad && (s.Device == null || !s.Device.added));
                if (seat < 0)
                    seat = Array.FindIndex(Seats, s => s.Kind == SeatKind.Empty);
                if (seat < 0)
                    seat = Array.FindIndex(Seats, s => s.Kind == SeatKind.Cpu);
                return seat;
            }
        }

        // "Press A to join": the pad takes the JoinSeat.
        internal void JoinPad(Gamepad pad)
        {
            if (pad == null || PadSeated(pad))
                return;
            int seat = JoinSeat;
            if (seat < 0)
                return;
            Seats[seat] = new Seat { Kind = SeatKind.Gamepad, Device = pad, Level = 2, Look = Seats[seat].Look, Color = Seats[seat].Color, Skin = Seats[seat].Skin };
            KeepLookUnique(seat);
            sound.Play(sound.Grab, .6f, 1.2f, 0);
        }

        // "JUGAR" picked with a pad: that pad is player 1. It takes over the keyboard seat the game starts with, so
        // someone who only has a pad does not fight next to an idle keyboard fighter.
        internal void OpenSetupWith(Gamepad pad)
        {
            if (pad != null && !PadSeated(pad))
            {
                bool padSeats = Array.Exists(Seats, s => s.Kind == SeatKind.Gamepad);
                if (!padSeats && Seats[0].Kind == SeatKind.Keyboard)
                    Seats[0] = new Seat { Kind = SeatKind.Gamepad, Device = pad, Level = 2, Look = Seats[0].Look, Color = Seats[0].Color, Skin = Seats[0].Skin };
                else
                    JoinPad(pad);
            }
            OpenSetup();
        }

        // A seat cycled to "MANDO" in the setup takes a connected pad that no other seat has.
        private void BindFreePad(int seat)
        {
            if (Seats[seat].Kind != SeatKind.Gamepad || Seats[seat].Device != null)
                return;
            foreach (Gamepad pad in Gamepad.all)
                if (!PadSeated(pad))
                {
                    Seats[seat].Device = pad;
                    return;
                }
        }

        // The pad that joined this seat if it is still around and free; otherwise the first pad no seat has.
        private Gamepad PadForSeat(int seat, HashSet<Gamepad> claimed)
        {
            Gamepad own = Seats[seat].Device;
            if (own != null && own.added && !claimed.Contains(own))
                return own;
            foreach (Gamepad pad in Gamepad.all)
                if (!claimed.Contains(pad) && !Array.Exists(Seats, s => s.Kind == SeatKind.Gamepad && s.Device == pad))
                    return pad;
            // Its pad is gone for now; it may come back, and the seat waits for it.
            return own != null && !claimed.Contains(own) ? own : null;
        }

        // In the pause after a pad dropped out: another pad takes over the first slot left without one.
        internal bool ClaimPad(Gamepad pad)
        {
            if (pad == null || PadSeated(pad))
                return false;
            for (int slot = 0; humans != null && slot < humans.Length; slot++)
                if (humans[slot] is GamepadCommands commands && !commands.Connected)
                {
                    commands.Rebind(pad);
                    Seats[SeatOfSlot[slot]].Device = pad;
                    sound.Play(sound.Grab, .6f, 1.2f, 0);
                    Debug.Log($"GANGFIGHT_PAD_CLAIM slot={slot} pad={Pads.NameOf(pad)}");
                    return true;
                }
            return false;
        }

        // The buttons the first human in the match plays with, for the tips shown during the first round.
        internal Scheme TipScheme
        {
            get
            {
                for (int slot = 0; humans != null && slot < humans.Length; slot++)
                    switch (humans[slot])
                    {
                        case GamepadCommands pad:
                            return Scheme.Gamepad(Pads.FamilyOf(pad.Device ?? MenuInput.LastPad));
                        case KeyboardCommands keys:
                            return Scheme.Keyboard(keys.Layout);
                    }
                return MenuInput.Scheme;
            }
        }

        private float ViewYaw()
        {
            Vector3 forward = view.transform.forward;
            return forward.x * forward.x + forward.z * forward.z < 1e-4f ? 0 : Mathf.Atan2(forward.x, forward.z) * Mathf.Rad2Deg;
        }

        private void OnDeviceChange(InputDevice device, InputDeviceChange change)
        {
            if (device is not Gamepad pad || change is not (InputDeviceChange.Disconnected or InputDeviceChange.Removed))
                return;
            for (int slot = 0; humans != null && slot < humans.Length; slot++)
                if (humans[slot] is GamepadCommands commands && commands.Device == pad)
                {
                    padDropped = true;
                    Debug.Log($"GANGFIGHT_PAD_LOST slot={slot} pad={Pads.NameOf(pad)}");
                }
        }

        private void UpdatePads()
        {
            // A pad that drops out mid-fight pauses the game until it comes back or another pad takes its place. On a
            // joining computer the host owns the pause; that seat's fighter just lets go until a pad is back.
            if (padDropped)
            {
                padDropped = false;
                if (!Paused && !Mirroring && pendingAction == null && State is Phase.Countdown or Phase.Fight or Phase.RoundOver)
                    TogglePause();
            }
            // Light bars wear the fighter's color and the player lights count the seat (J1 one light, J4 four).
            foreach (Gamepad pad in Gamepad.all)
            {
                int seat = -1, look = 0;
                if (humans != null)
                {
                    for (int slot = 0; slot < humans.Length; slot++)
                        if (humans[slot] is GamepadCommands commands && commands.Device == pad)
                        {
                            seat = SeatOfSlot[slot];
                            look = Arena != null && slot < Arena.Count ? Arena.PaletteOf(slot) : Seats[seat].Look;
                        }
                }
                else
                    for (int i = 0; i < Seats.Length; i++)
                        if (Seats[i].Kind == SeatKind.Gamepad && Seats[i].Device == pad)
                        {
                            seat = i;
                            look = Seats[i].Look;
                        }
                PadFeedback.For(pad).Show(seat >= 0 ? Pads.LightOf(look) : new Color(.5f, .5f, .56f), seat + 1);
            }
            PadFeedback.TickAll();
        }

        // Rumble must not keep going while the game sits in the background or after it closes.
        private void OnApplicationFocus(bool focused)
        {
            if (!focused)
                PadFeedback.SilenceAll();
        }

        private void OnApplicationQuit() => PadFeedback.Release();

        // MatchDirector.Net.cs owns OnDestroy; OnEnable and OnDisable bracket the director's whole life as well.
        private void OnEnable() => InputSystem.onDeviceChange += OnDeviceChange;

        private void OnDisable() => InputSystem.onDeviceChange -= OnDeviceChange;

        // A capture on request, for scripted checks (needs --gf-capture).
        internal void Snapshot(string name)
        {
            if (capture != null)
                StartCoroutine(Capture(Path.Combine(capture, name + ".png")));
        }
    }
}
