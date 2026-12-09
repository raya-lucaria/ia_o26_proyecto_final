using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.DualShock;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.InputSystem.Switch;
using UnityEngine.InputSystem.Utilities;
using UnityEngine.InputSystem.XInput;

namespace GangFight
{
    public static class Pads
    {
        public static PadFamily FamilyOf(Gamepad pad)
        {
            switch (pad)
            {
                case null:
                    return PadFamily.Generic;
                // DualSense, DualShock 4 and DualShock 3, over USB or Bluetooth.
                case DualShockGamepad:
                    return PadFamily.PlayStation;
                // Every Xbox layout: XInput on Windows, the macOS driver over USB and Bluetooth.
                case XInputController:
                    return PadFamily.Xbox;
                case SwitchProControllerHID:
                    return PadFamily.Nintendo;
            }
            string text = $"{pad.description.manufacturer} {pad.description.product} {pad.layout}".ToLowerInvariant();
            if (text.Contains("sony") || text.Contains("playstation") || text.Contains("dualsense") || text.Contains("dualshock"))
                return PadFamily.PlayStation;
            if (text.Contains("xbox") || text.Contains("microsoft") || text.Contains("xinput"))
                return PadFamily.Xbox;
            if (text.Contains("nintendo") || text.Contains("switch"))
                return PadFamily.Nintendo;
            return PadFamily.Generic;
        }

        public static string NameOf(Gamepad pad) => pad switch
        {
            null => "Mando",
            DualSenseGamepadHID => "DualSense",
            DualShock4GamepadHID => "DualShock 4",
            DualShockGamepad => "PlayStation",
            SwitchProControllerHID => "Switch Pro",
            _ => FamilyOf(pad) == PadFamily.Generic ? "Mando" : PadLabels.FamilyName(FamilyOf(pad))
        };

        // A light bar can only glow, so fighters get their glow color at full brightness.
        internal static Color LightOf(int look)
        {
            Color glow = Palette.All[Mathf.Clamp(look, 0, Palette.All.Length - 1)].Glow;
            Color.RGBToHSV(glow, out float h, out float s, out _);
            return Color.HSVToRGB(h, Mathf.Clamp01(s * 1.05f), 1);
        }
    }

    // What the on-screen prompts draw: a keyboard layout or a pad family.
    internal readonly struct Scheme : IEquatable<Scheme>
    {
        public readonly bool Pad;
        public readonly PadFamily Family;
        public readonly KeyboardLayout Keys;

        private Scheme(bool pad, PadFamily family, KeyboardLayout keys)
        {
            Pad = pad;
            Family = family;
            Keys = keys;
        }

        public static Scheme Keyboard(KeyboardLayout keys = KeyboardLayout.Full) => new(false, PadFamily.Xbox, keys);
        public static Scheme Gamepad(PadFamily family) => new(true, family, KeyboardLayout.Full);

        public bool Equals(Scheme other) => Pad == other.Pad && Family == other.Family && Keys == other.Keys;
        public override bool Equals(object obj) => obj is Scheme other && Equals(other);
        public override int GetHashCode() => (Pad ? 1 : 0) | (int)Family << 1 | (int)Keys << 4;
    }

    // Rumble, light bar and player lights for one pad, sent only when they change. Unity drives these over USB. Over
    // Bluetooth a DualSense ignores Unity's USB-format report (the package marks its Bluetooth report as not working),
    // so this sends the Bluetooth report itself. Xbox pads on macOS rumble only through their Bluetooth HID report.
    internal sealed class PadFeedback
    {
        private enum Route { None, Unity, DualSenseUsb, DualSenseBluetooth, XboxBluetooth }

        private static readonly Dictionary<Gamepad, PadFeedback> All = new();
        private static readonly List<Gamepad> Gone = new();
        // Virtual pads (the scripted checks) have no hardware: log the reports they would get instead.
        internal static bool LogVirtual;

        private readonly Gamepad pad;
        private readonly Route route;
        private readonly int usbLength;
        private readonly RumbleMix mix = new();
        private Color32 light = new(255, 255, 255, 255);
        private int player;
        private float sentLow = -1, sentHigh = -1;
        private Color32 sentLight;
        private int sentPlayer = -1;
        private int sequence, failures;
        private bool handedOver;

        private PadFeedback(Gamepad pad)
        {
            this.pad = pad;
            route = RouteOf(pad, out usbLength);
        }

        public static PadFeedback For(Gamepad pad)
        {
            if (!All.TryGetValue(pad, out PadFeedback feedback))
                All[pad] = feedback = new PadFeedback(pad);
            return feedback;
        }

        internal string RouteName => route.ToString();

        public void Rumble(float low, float high, float seconds) => mix.Add(low, high, Time.unscaledTime + seconds);

        // The light bar color and how many player lights to show (0 turns them off).
        public void Show(Color color, int seat)
        {
            light = color;
            player = seat;
        }

        public static void TickAll()
        {
            float now = Time.unscaledTime;
            foreach (KeyValuePair<Gamepad, PadFeedback> entry in All)
            {
                if (entry.Key.added)
                    entry.Value.Tick(now);
                else if (!InputSystem.disconnectedDevices.ContainsReference<InputDevice>(entry.Key))
                    Gone.Add(entry.Key);
                else
                    // A pad that comes back must get its state again.
                    entry.Value.Forget();
            }
            foreach (Gamepad pad in Gone)
                All.Remove(pad);
            Gone.Clear();
        }

        // Stops every rumble now, e.g. on pause or when the window loses focus.
        public static void SilenceAll()
        {
            foreach (PadFeedback feedback in All.Values)
            {
                feedback.mix.Clear();
                if (feedback.pad.added)
                    feedback.Tick(Time.unscaledTime);
            }
        }

        // On quit: no rumble and the PlayStation blue the pads show elsewhere.
        public static void Release()
        {
            foreach (PadFeedback feedback in All.Values)
            {
                feedback.mix.Clear();
                feedback.Show(new Color(0, .1f, .45f), 0);
                if (feedback.pad.added)
                    feedback.Tick(Time.unscaledTime);
            }
        }

        private void Forget()
        {
            sentLow = sentHigh = -1;
            sentPlayer = -1;
            handedOver = false;
            failures = 0;
        }

        private void Tick(float now)
        {
            if (route == Route.None || failures >= 3)
                return;
            (float low, float high) = mix.At(now);
            bool rumble = Mathf.Abs(low - sentLow) > .004f || Mathf.Abs(high - sentHigh) > .004f;
            bool hasLights = route is Route.DualSenseBluetooth or Route.DualSenseUsb || route == Route.Unity && pad is DualShock4GamepadHID;
            bool lights = hasLights && (light.r != sentLight.r || light.g != sentLight.g || light.b != sentLight.b || player != sentPlayer);
            if (!rumble && !lights)
                return;
            if (route == Route.DualSenseBluetooth && !handedOver)
            {
                // One report per frame: a second command in the same frame can fail while the first is in flight.
                handedOver = Send(PadReports.DualSenseBluetoothLightSetup(sequence++), "light-setup");
                return;
            }
            bool ok = route switch
            {
                Route.DualSenseBluetooth => Send(PadReports.DualSenseBluetooth(sequence++, low, high, light.r, light.g, light.b,
                    PadReports.PlayerLights(player)), "dualsense-bt"),
                Route.DualSenseUsb => Send(PadReports.DualSenseUsb(low, high, light.r, light.g, light.b,
                    PadReports.PlayerLights(player), usbLength), "dualsense-usb"),
                Route.XboxBluetooth => Send(PadReports.XboxBluetoothRumble(low, high), "xbox-bt"),
                _ => UnityHaptics(low, high)
            };
            if (ok)
            {
                sentLow = low;
                sentHigh = high;
                sentLight = light;
                sentPlayer = player;
                failures = 0;
            }
            else if (++failures == 3)
                Debug.LogWarning($"GangFight: {Pads.NameOf(pad)} no acepta vibración ni luces ({route}); se deja de intentar.");
        }

        private bool UnityHaptics(float low, float high)
        {
            if (pad is DualShock4GamepadHID ds4)
                return ds4.SetMotorSpeedsAndLightBarColor(low, high, (Color)light);
            pad.SetMotorSpeeds(low, high);
            return true;
        }

        private bool Send(byte[] report, string kind)
        {
            if (!pad.native)
            {
                Debug.Log($"GANGFIGHT_PAD_OUTPUT pad={Pads.NameOf(pad)} kind={kind} bytes={report.Length} " +
                    $"report={BitConverter.ToString(report, 0, Math.Min(report.Length, 8))}");
                return true;
            }
            var command = HidOutput.Create(report);
            return pad.ExecuteCommand(ref command) >= 0;
        }

        private static Route RouteOf(Gamepad pad, out int usbLength)
        {
            usbLength = PadReports.DualSenseUsbLength;
            if (!pad.native)
                return !LogVirtual ? Route.None : pad is DualSenseGamepadHID ? Route.DualSenseBluetooth
                    : pad is XInputController ? Route.XboxBluetooth : Route.None;
            if (pad is DualSenseGamepadHID)
            {
                try
                {
                    // The full USB input report is 64 bytes; over Bluetooth the device reports 78.
                    var hid = UnityEngine.InputSystem.HID.HID.HIDDeviceDescriptor.FromJson(pad.description.capabilities);
                    if (hid.inputReportSize == 64)
                    {
                        usbLength = Mathf.Clamp(hid.outputReportSize, PadReports.DualSenseUsbLength, 64);
                        return Route.DualSenseUsb;
                    }
                    return Route.DualSenseBluetooth;
                }
                catch (Exception)
                {
                    return Route.Unity;
                }
            }
#if UNITY_STANDALONE_OSX || UNITY_EDITOR_OSX
            if (pad is XboxGamepadMacOSWireless or XboxOneGampadMacOSWireless)
                return Route.XboxBluetooth;
#endif
            // XInput on Windows, DualShock 4 over USB and other pads: Unity's own rumble (and light bar).
            return Route.Unity;
        }
    }

    // A raw HID output report for the native backend. The project does not allow unsafe code, so the bytes travel in
    // ten 64-bit words instead of a fixed buffer.
    [StructLayout(LayoutKind.Explicit, Size = InputDeviceCommand.BaseCommandSize + Capacity)]
    internal struct HidOutput : IInputDeviceCommandInfo
    {
        private const int Capacity = 80;
        public static FourCC Type => new('H', 'I', 'D', 'O');
        public FourCC typeStatic => Type;

        [FieldOffset(0)] public InputDeviceCommand baseCommand;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 0)] public ulong word0;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 8)] public ulong word1;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 16)] public ulong word2;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 24)] public ulong word3;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 32)] public ulong word4;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 40)] public ulong word5;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 48)] public ulong word6;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 56)] public ulong word7;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 64)] public ulong word8;
        [FieldOffset(InputDeviceCommand.BaseCommandSize + 72)] public ulong word9;

        public static HidOutput Create(byte[] report)
        {
            if (report.Length > Capacity)
                throw new ArgumentException("HID report too long", nameof(report));
            return new HidOutput
            {
                baseCommand = new InputDeviceCommand(Type, InputDeviceCommand.BaseCommandSize + report.Length),
                word0 = Word(report, 0), word1 = Word(report, 1), word2 = Word(report, 2), word3 = Word(report, 3),
                word4 = Word(report, 4), word5 = Word(report, 5), word6 = Word(report, 6), word7 = Word(report, 7),
                word8 = Word(report, 8), word9 = Word(report, 9)
            };
        }

        // Little-endian, like every platform the game ships on.
        private static ulong Word(byte[] report, int index)
        {
            ulong value = 0;
            for (int i = 7; i >= 0; i--)
            {
                int at = index * 8 + i;
                value = value << 8 | (at < report.Length ? report[at] : 0u);
            }
            return value;
        }
    }
}
