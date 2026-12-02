using System;

namespace GangFight
{
    // Controller families the interface draws buttons for. Pads Unity cannot name use the Xbox names, the usual
    // convention for PC games.
    public enum PadFamily { Xbox, PlayStation, Nintendo, Generic }

    // Controls by position, as the Input System names them: South is A on Xbox, Cross on PlayStation and B on Switch.
    public enum PadControl { South, East, West, North, LeftShoulder, RightShoulder, LeftTrigger, RightTrigger, Start, LeftStick, Dpad }

    public static class PadLabels
    {
        // The name printed on the controller. PlayStation face buttons carry symbols, so those get their names.
        public static string Of(PadFamily family, PadControl control) => family switch
        {
            PadFamily.PlayStation => control switch
            {
                PadControl.South => "Cruz",
                PadControl.East => "Círculo",
                PadControl.West => "Cuadrado",
                PadControl.North => "Triángulo",
                PadControl.LeftShoulder => "L1",
                PadControl.RightShoulder => "R1",
                PadControl.LeftTrigger => "L2",
                PadControl.RightTrigger => "R2",
                PadControl.Start => "OPTIONS",
                PadControl.LeftStick => "L",
                _ => "Cruceta"
            },
            PadFamily.Nintendo => control switch
            {
                PadControl.South => "B",
                PadControl.East => "A",
                PadControl.West => "Y",
                PadControl.North => "X",
                PadControl.LeftShoulder => "L",
                PadControl.RightShoulder => "R",
                PadControl.LeftTrigger => "ZL",
                PadControl.RightTrigger => "ZR",
                PadControl.Start => "+",
                PadControl.LeftStick => "L",
                _ => "Cruceta"
            },
            _ => control switch
            {
                PadControl.South => "A",
                PadControl.East => "B",
                PadControl.West => "X",
                PadControl.North => "Y",
                PadControl.LeftShoulder => "LB",
                PadControl.RightShoulder => "RB",
                PadControl.LeftTrigger => "LT",
                PadControl.RightTrigger => "RT",
                PadControl.Start => family == PadFamily.Xbox ? "Menú" : "START",
                PadControl.LeftStick => "L",
                _ => "Cruceta"
            }
        };

        public static string FamilyName(PadFamily family) => family switch
        {
            PadFamily.Xbox => "Xbox",
            PadFamily.PlayStation => "PlayStation",
            PadFamily.Nintendo => "Switch",
            _ => "Mando"
        };
    }

    // Turns a stick into one of the eight directions an agent can emit, in 45° sectors around the camera's view so
    // that up on the stick walks up the screen. A stick held on the line between two sectors does not flicker: leaving
    // a sector takes a few degrees more than entering it.
    public sealed class StickCompass
    {
        // Measured after the Input System's own radial dead zone (.125 to .925) has rescaled the stick.
        public const float Engage = .32f, Release = .22f, Hysteresis = 9f;

        // Clockwise from straight ahead (+Z), the same convention as the fighter's yaw, atan2(x, z).
        public static readonly (int x, int z)[] Directions =
        {
            (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1)
        };

        private int sector = -1;

        public int Sector => sector;

        // x and y are the stick (right and up); viewYaw is the camera's heading in degrees, clockwise from +Z.
        public (int x, int z) Read(float x, float y, float viewYaw, bool sticky = true)
        {
            float magnitude = MathF.Sqrt(x * x + y * y);
            if (magnitude < (sector < 0 ? Engage : Release))
            {
                sector = -1;
                return (0, 0);
            }
            float angle = Wrap(MathF.Atan2(x, y) * (180 / MathF.PI) + viewYaw);
            int nearest = (int)MathF.Round(angle / 45) % 8;
            if (sector < 0 || !sticky || Distance(angle, sector * 45) > 22.5f + Hysteresis)
                sector = nearest;
            return Directions[sector];
        }

        public void Reset() => sector = -1;

        private static float Wrap(float degrees) => (degrees % 360 + 360) % 360;

        private static float Distance(float a, float b)
        {
            float d = Wrap(a - b);
            return d > 180 ? 360 - d : d;
        }
    }

    // Overlapping rumbles: each motor runs at the strongest request still playing, so a light tap that lands during a
    // knockout rumble neither weakens it nor cuts it short.
    public sealed class RumbleMix
    {
        private readonly (float low, float high, float until)[] voices = new (float, float, float)[6];

        public void Add(float low, float high, float until)
        {
            // Take the voice that ends first; expired voices end before any live one.
            int slot = 0;
            for (int i = 1; i < voices.Length; i++)
                if (voices[i].until < voices[slot].until)
                    slot = i;
            voices[slot] = (Math.Clamp(low, 0, 1), Math.Clamp(high, 0, 1), until);
        }

        public (float low, float high) At(float now)
        {
            float low = 0, high = 0;
            foreach (var voice in voices)
                if (voice.until > now)
                {
                    low = Math.Max(low, voice.low);
                    high = Math.Max(high, voice.high);
                }
            return (low, high);
        }

        public void Clear() => Array.Clear(voices, 0, voices.Length);
    }

    // HID output reports the Input System does not send by itself. The layouts follow the Linux hid-playstation driver
    // and SDL's HIDAPI drivers.
    public static class PadReports
    {
        public const int DualSenseUsbLength = 48, DualSenseBluetoothLength = 78;
        // Sony's Bluetooth reports include the HID transaction header (DATA | OUTPUT) in their CRC.
        private const byte BluetoothHeader = 0xA2;
        // The 47-byte block that USB and Bluetooth share, and where each field sits in it.
        private const int FlagsA = 0, FlagsB = 1, MotorRight = 2, MotorLeft = 3, FlagsC = 38, LightSetup = 41,
            LightsAt = 43, Red = 44, Green = 45, Blue = 46;
        private static uint[] table;

        // Standard CRC-32 (zlib, IEEE 802.3) without the final inversion: start from 0xFFFFFFFF and invert at the end.
        public static uint Crc32(uint crc, byte[] data, int offset, int count)
        {
            table ??= BuildTable();
            for (int i = offset; i < offset + count; i++)
                crc = table[(crc ^ data[i]) & 0xFF] ^ (crc >> 8);
            return crc;
        }

        private static uint[] BuildTable()
        {
            var result = new uint[256];
            for (uint n = 0; n < 256; n++)
            {
                uint c = n;
                for (int k = 0; k < 8; k++)
                    c = (c & 1) != 0 ? 0xEDB88320 ^ (c >> 1) : c >> 1;
                result[n] = c;
            }
            return result;
        }

        // The player lights under the touchpad: J1 lights the middle one, J4 four of the five (Linux and SDL tables).
        public static int PlayerLights(int player) => player switch
        {
            1 => 0x04,
            2 => 0x0A,
            3 => 0x15,
            4 => 0x1B,
            _ => 0
        };

        // USB report 0x02. Classic rumble (the DualShock 4 compatible mode), light bar and player lights.
        public static byte[] DualSenseUsb(float low, float high, byte red, byte green, byte blue, int playerLights, int length = DualSenseUsbLength)
        {
            var report = new byte[Math.Max(length, DualSenseUsbLength)];
            report[0] = 0x02;
            Effects(report, 1, low, high, red, green, blue, playerLights);
            return report;
        }

        // Bluetooth report 0x31: a sequence number in the high nibble of byte 1, the 0x10 tag, the shared block from
        // byte 3, and a CRC-32 over the header byte plus the first 74 bytes, stored little-endian in the last four.
        // The DualSense ignores a Bluetooth report whose CRC does not match.
        public static byte[] DualSenseBluetooth(int sequence, float low, float high, byte red, byte green, byte blue, int playerLights)
        {
            byte[] report = BluetoothFrame(sequence);
            Effects(report, 3, low, high, red, green, blue, playerLights);
            Seal(report);
            return report;
        }

        // Fades out the blue light a DualSense pulses after connecting so the game can set the light bar. Linux sends
        // this on its own, before the first color.
        public static byte[] DualSenseBluetoothLightSetup(int sequence)
        {
            byte[] report = BluetoothFrame(sequence);
            report[3 + FlagsC] = 0x02; // light bar setup control
            report[3 + LightSetup] = 0x02; // light out
            Seal(report);
            return report;
        }

        private static byte[] BluetoothFrame(int sequence)
        {
            var report = new byte[DualSenseBluetoothLength];
            report[0] = 0x31;
            report[1] = (byte)((sequence & 0xF) << 4);
            report[2] = 0x10;
            return report;
        }

        private static void Effects(byte[] report, int at, float low, float high, byte red, byte green, byte blue, int playerLights)
        {
            report[at + FlagsA] = 0x01 | 0x02; // compatible vibration, haptics select
            report[at + FlagsB] = 0x04 | 0x10; // light bar, player lights
            report[at + MotorRight] = Byte(high); // the light, high-frequency motor
            report[at + MotorLeft] = Byte(low); // the heavy, low-frequency motor
            report[at + LightsAt] = (byte)(playerLights & 0x1F);
            report[at + Red] = red;
            report[at + Green] = green;
            report[at + Blue] = blue;
        }

        public static void Seal(byte[] report)
        {
            uint crc = Crc32(0xFFFFFFFF, new[] { BluetoothHeader }, 0, 1);
            crc = ~Crc32(crc, report, 0, report.Length - 4);
            int end = report.Length - 4;
            report[end] = (byte)crc;
            report[end + 1] = (byte)(crc >> 8);
            report[end + 2] = (byte)(crc >> 16);
            report[end + 3] = (byte)(crc >> 24);
        }

        // Xbox One and Series pads over Bluetooth: output report 3 (the PID "set effect" report). Magnitudes run from
        // 0 to 100: triggers, then the heavy left motor and the light right one. 2.55 s per loop with 235 loops keeps it
        // going until the next report.
        public static byte[] XboxBluetoothRumble(float low, float high) =>
            new byte[] { 0x03, 0x0F, 0, 0, Percent(low), Percent(high), 0xFF, 0x00, 0xEB };

        private static byte Byte(float value) => (byte)Math.Round(Math.Clamp(value, 0, 1) * 255);
        private static byte Percent(float value) => (byte)Math.Round(Math.Clamp(value, 0, 1) * 100);
    }
}
