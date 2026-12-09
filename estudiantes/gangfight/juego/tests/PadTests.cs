using System;
using GangFight;

// Pad logic that does not need Unity: the stick's eight directions, rumble mixing and the HID reports sent to
// DualSense and Xbox pads. The expected CRC bytes come from zlib, an independent implementation.
internal static class PadTests
{
    public static void Run()
    {
        Compass();
        Rumble();
        Reports();
        Labels();
        Console.WriteLine("GANGFIGHT_PADS_MATH_OK");
    }

    private static void Check(bool condition, string name)
    {
        if (!condition)
            throw new InvalidOperationException(name);
    }

    private static (float x, float y) At(float degrees, float magnitude = 1) =>
        (MathF.Sin(degrees * MathF.PI / 180) * magnitude, MathF.Cos(degrees * MathF.PI / 180) * magnitude);

    private static void Compass()
    {
        var compass = new StickCompass();
        for (int sector = 0; sector < 8; sector++)
        {
            compass.Reset();
            var (x, y) = At(sector * 45);
            Check(compass.Read(x, y, 0) == StickCompass.Directions[sector], $"Sector {sector} points its way.");
        }
        Check(StickCompass.Directions[0] == (0, 1) && StickCompass.Directions[2] == (1, 0), "Up is +Z and right is +X.");

        compass.Reset();
        var (dx, dy) = At(0, .25f);
        Check(compass.Read(dx, dy, 0) == (0, 0), "A light touch inside the engage zone does not walk.");
        (dx, dy) = At(0, .5f);
        Check(compass.Read(dx, dy, 0) == (0, 1), "Past the engage zone it walks.");
        (dx, dy) = At(0, .25f);
        Check(compass.Read(dx, dy, 0) == (0, 1), "Easing back keeps walking until the release zone.");
        (dx, dy) = At(0, .15f);
        Check(compass.Read(dx, dy, 0) == (0, 0), "Below the release zone it stops.");

        compass.Reset();
        (dx, dy) = At(30);
        Check(compass.Read(dx, dy, 0) == (1, 1), "30° rounds to the diagonal.");
        (dx, dy) = At(15);
        Check(compass.Read(dx, dy, 0) == (1, 1), "Hysteresis holds the diagonal near the boundary.");
        Check(compass.Read(dx, dy, 0, sticky: false) == (0, 1), "Without hysteresis 15° is straight up.");
        (dx, dy) = At(200);
        Check(compass.Read(dx, dy, 0) == (0, -1), "A big turn switches at once.");

        // A camera turned -10° (looking a bit left of +Z): 30° on the stick is 20° in the arena.
        compass.Reset();
        (dx, dy) = At(30);
        Check(compass.Read(dx, dy, -10) == (0, 1), "The camera heading turns the stick.");
        compass.Reset();
        (dx, dy) = At(350);
        Check(compass.Read(dx, dy, 10) == (0, 1), "Angles wrap around north.");
    }

    private static void Rumble()
    {
        var mix = new RumbleMix();
        mix.Add(.2f, .3f, 1f);
        mix.Add(.9f, .1f, .5f);
        Check(mix.At(.25f) == (.9f, .3f), "Each motor runs at the strongest request.");
        Check(mix.At(.75f) == (.2f, .3f), "A finished request stops counting.");
        Check(mix.At(1.5f) == (0f, 0f), "All quiet after the last one.");
        mix.Add(2, -1, 3);
        Check(mix.At(2) == (1f, 0f), "Speeds are clamped.");
        for (int i = 0; i < 20; i++)
            mix.Add(.1f, .1f, 10 + i);
        Check(mix.At(5) == (.1f, .1f), "Many requests reuse the voices that end first.");
        mix.Clear();
        Check(mix.At(5) == (0f, 0f), "Clear stops everything.");
    }

    private static void Reports()
    {
        byte[] check = System.Text.Encoding.ASCII.GetBytes("123456789");
        Check(~PadReports.Crc32(0xFFFFFFFF, check, 0, check.Length) == 0xCBF43926, "CRC-32 matches the standard check value.");

        byte[] bt = PadReports.DualSenseBluetooth(1, .5f, .25f, 255, 74, 46, PadReports.PlayerLights(1));
        Check(bt.Length == 78 && bt[0] == 0x31 && bt[1] == 0x10 && bt[2] == 0x10, "DualSense Bluetooth header: id, sequence, tag.");
        Check(bt[3] == 0x03 && bt[4] == 0x14, "Rumble, light bar and player lights are enabled.");
        Check(bt[5] == 64 && bt[6] == 128, "The light motor is on the right, the heavy one on the left.");
        Check(bt[3 + 43] == 0x04 && bt[3 + 44] == 255 && bt[3 + 45] == 74 && bt[3 + 46] == 46, "Player lights and color.");
        // zlib.crc32(b'\xa2' + report[:74]) == 0xCB57273F for this report.
        Check(bt[74] == 0x3F && bt[75] == 0x27 && bt[76] == 0x57 && bt[77] == 0xCB, "CRC over the 0xA2 header, stored little-endian.");
        byte[] header = { 0xA2 };
        uint residue = ~PadReports.Crc32(PadReports.Crc32(0xFFFFFFFF, header, 0, 1), bt, 0, bt.Length);
        Check(residue == 0x2144DF1C, "The sealed report leaves the CRC-32 residue.");
        Check(PadReports.DualSenseBluetooth(17, 0, 0, 0, 0, 0, 0)[1] == 0x10, "The sequence is four bits.");

        byte[] setup = PadReports.DualSenseBluetoothLightSetup(0);
        Check(setup[3 + 38] == 0x02 && setup[3 + 41] == 0x02 && setup[3] == 0 && setup[4] == 0, "The light setup report only hands over the light bar.");
        Check(setup[74] == 0x43 && setup[75] == 0xE6 && setup[76] == 0x31 && setup[77] == 0x36, "Light setup CRC (zlib 0x3631E643).");

        byte[] usb = PadReports.DualSenseUsb(1, 0, 10, 20, 30, PadReports.PlayerLights(2));
        Check(usb.Length == 48 && usb[0] == 0x02 && usb[1] == 0x03 && usb[2] == 0x14 && usb[3] == 0 && usb[4] == 255, "DualSense USB report.");
        Check(usb[1 + 43] == 0x0A && usb[1 + 44] == 10 && usb[1 + 46] == 30, "USB lights and color.");
        Check(PadReports.DualSenseUsb(0, 0, 0, 0, 0, 0, 63).Length == 63, "USB reports pad to the device's report size.");

        Check(PadReports.PlayerLights(1) == 0x04 && PadReports.PlayerLights(2) == 0x0A && PadReports.PlayerLights(3) == 0x15 &&
            PadReports.PlayerLights(4) == 0x1B && PadReports.PlayerLights(0) == 0, "Player light patterns count the player.");

        byte[] xbox = PadReports.XboxBluetoothRumble(.5f, .25f);
        Check(xbox.Length == 9 && xbox[0] == 3 && xbox[1] == 0x0F && xbox[2] == 0 && xbox[3] == 0 && xbox[4] == 50 && xbox[5] == 25 &&
            xbox[6] == 0xFF && xbox[7] == 0 && xbox[8] == 0xEB, "Xbox Bluetooth rumble report.");
        Check(PadReports.XboxBluetoothRumble(2, -1)[4] == 100 && PadReports.XboxBluetoothRumble(2, -1)[5] == 0, "Xbox magnitudes run 0 to 100.");
    }

    private static void Labels()
    {
        Check(PadLabels.Of(PadFamily.PlayStation, PadControl.South) == "Cruz" && PadLabels.Of(PadFamily.Xbox, PadControl.South) == "A" &&
            PadLabels.Of(PadFamily.Nintendo, PadControl.South) == "B", "South is named per family.");
        Check(PadLabels.Of(PadFamily.PlayStation, PadControl.LeftTrigger) == "L2" && PadLabels.Of(PadFamily.Xbox, PadControl.RightShoulder) == "RB",
            "Shoulders and triggers are named per family.");
        Check(PadLabels.Of(PadFamily.Generic, PadControl.North) == "Y" && PadLabels.FamilyName(PadFamily.Generic) == "Mando",
            "Unknown pads use the Xbox names.");
    }
}
