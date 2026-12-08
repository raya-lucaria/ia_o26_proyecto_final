using System;
using System.Runtime.InteropServices;
using System.Text;
using UnityEngine;

namespace GangFight
{
    // Network play over a local network (same Wi-Fi or a phone hotspot). One computer hosts: it runs the real
    // match and physics. The other joins: it sends its controls and shows the host's match. Every datagram
    // starts with "GF", the protocol version and a message type.
    internal static class NetProtocol
    {
        public const int Port = 47777;
        // Raise it whenever a message layout changes: older builds then refuse to connect instead of misreading.
        // 2: seats carry their costume (color and dough tone).
        public const byte Version = 2;
        public const byte Discover = 1, Offer = 2, Hello = 3, Welcome = 4, Input = 5, Lobby = 6, Snapshot = 7, Bye = 8;
        // Physics steps per second on the host.
        public const float TickRate = 50;
        // Silence after which the other computer counts as gone. Building a stage can freeze a slow computer for
        // a few seconds, so this is generous; a computer that quits says goodbye and is dropped at once.
        public const float Timeout = 10;
        // A frame longer than this means this computer itself was frozen: that time is not the other's silence.
        public const float Stall = .5f;
    }

    // Reinterprets a float's bits as an int and back.
    [StructLayout(LayoutKind.Explicit)]
    internal struct Bits
    {
        [FieldOffset(0)] public float Single;
        [FieldOffset(0)] public int Integer;
    }

    // Little-endian writer over a reusable buffer.
    internal sealed class NetWriter
    {
        public readonly byte[] Buffer = new byte[16384];
        public int Length;

        public NetWriter Start(byte type)
        {
            Length = 0;
            Byte((byte)'G');
            Byte((byte)'F');
            Byte(NetProtocol.Version);
            Byte(type);
            return this;
        }

        public void Byte(byte value)
        {
            if (Length < Buffer.Length)
                Buffer[Length++] = value;
        }

        public void SByte(int value) => Byte(unchecked((byte)(sbyte)Mathf.Clamp(value, sbyte.MinValue, sbyte.MaxValue)));
        public void Bool(bool value) => Byte(value ? (byte)1 : (byte)0);

        public void Short(int value)
        {
            short v = (short)Mathf.Clamp(value, short.MinValue, short.MaxValue);
            Byte(unchecked((byte)v));
            Byte(unchecked((byte)(v >> 8)));
        }

        public void UShort(int value)
        {
            Byte(unchecked((byte)value));
            Byte(unchecked((byte)(value >> 8)));
        }

        public void Int(int value)
        {
            Byte(unchecked((byte)value));
            Byte(unchecked((byte)(value >> 8)));
            Byte(unchecked((byte)(value >> 16)));
            Byte(unchecked((byte)(value >> 24)));
        }

        public void UInt(uint value) => Int(unchecked((int)value));
        public void Float(float value) => Int(new Bits { Single = value }.Integer);

        public void Vector(Vector3 value)
        {
            Float(value.x);
            Float(value.y);
            Float(value.z);
        }

        // Unit quaternions fit in four shorts with about 1e-4 of error.
        public void Rotation(Quaternion value)
        {
            float length = Mathf.Sqrt(value.x * value.x + value.y * value.y + value.z * value.z + value.w * value.w);
            if (!(length > 1e-6f))
                value = Quaternion.identity;
            else if (Mathf.Abs(length - 1) > 1e-4f)
                value = new Quaternion(value.x / length, value.y / length, value.z / length, value.w / length);
            Short(Mathf.RoundToInt(value.x * 32767));
            Short(Mathf.RoundToInt(value.y * 32767));
            Short(Mathf.RoundToInt(value.z * 32767));
            Short(Mathf.RoundToInt(value.w * 32767));
        }

        public void String(string value)
        {
            byte[] bytes = Encoding.UTF8.GetBytes(value ?? "");
            int count = Math.Min(255, bytes.Length);
            Byte((byte)count);
            for (int i = 0; i < count; i++)
                Byte(bytes[i]);
        }
    }

    // Reads what NetWriter wrote. A short or malformed datagram turns Ok false and every later read returns zero.
    internal sealed class NetReader
    {
        private byte[] data;
        private int offset, end;
        public bool Ok { get; private set; }
        public int Remaining => end - offset;

        // Checks the header and returns the message type, or 0 for anything that is not a GangFight datagram.
        public byte Begin(ArraySegment<byte> datagram)
        {
            data = datagram.Array;
            offset = datagram.Offset;
            end = datagram.Offset + datagram.Count;
            Ok = true;
            if (Remaining < 4 || data[offset] != 'G' || data[offset + 1] != 'F')
            {
                Ok = false;
                return 0;
            }
            byte version = data[offset + 2], type = data[offset + 3];
            offset += 4;
            // Discovery and greetings still go through with another version, so the screen can say why it fails.
            if (version != NetProtocol.Version && type is not (NetProtocol.Discover or NetProtocol.Offer or NetProtocol.Hello or NetProtocol.Welcome))
            {
                Ok = false;
                return 0;
            }
            VersionMatches = version == NetProtocol.Version;
            return type;
        }

        public bool VersionMatches { get; private set; }

        public byte Byte()
        {
            if (offset >= end)
            {
                Ok = false;
                return 0;
            }
            return data[offset++];
        }

        public int SByte() => unchecked((sbyte)Byte());
        public bool Bool() => Byte() != 0;
        public int Short() => unchecked((short)(Byte() | Byte() << 8));
        public int UShort() => Byte() | Byte() << 8;
        public int Int() => Byte() | Byte() << 8 | Byte() << 16 | Byte() << 24;
        public uint UInt() => unchecked((uint)Int());
        public float Float() => new Bits { Integer = Int() }.Single;
        public Vector3 Vector() => new(Float(), Float(), Float());

        public Quaternion Rotation()
        {
            var q = new Quaternion(Short() / 32767f, Short() / 32767f, Short() / 32767f, Short() / 32767f);
            float length = Mathf.Sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);
            return length > 1e-4f ? new Quaternion(q.x / length, q.y / length, q.z / length, q.w / length) : Quaternion.identity;
        }

        public string String()
        {
            int count = Byte();
            if (count > Remaining)
            {
                Ok = false;
                return "";
            }
            string value = Encoding.UTF8.GetString(data, offset, count);
            offset += count;
            return value;
        }

        // A float that must be a real number; anything else marks the datagram as malformed.
        public float Finite()
        {
            float value = Float();
            if (!float.IsFinite(value))
                Ok = false;
            return Ok ? value : 0;
        }
    }
}
