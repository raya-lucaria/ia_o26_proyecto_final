using System;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

namespace GangFight
{
    // Button prompts: rows of text with the buttons drawn as the controller shows them (A B X Y in Xbox colors, the
    // PlayStation symbols, shoulder and trigger plates, keyboard keys). The prompts follow the last device used.
    internal sealed partial class GameHud
    {
        private static readonly Color GlyphBase = Visuals.Hex("1D1527");
        private static readonly Color GlyphRim = Visuals.Hex("F6EDDC");
        private static readonly Color GlyphInk = Visuals.Hex("1D1527");
        private static Sprite disc, ring, cross, square, triangle, menu, plus, stick;
        private HintBar titleHints, setupHints, controlsHints, pauseHints, matchHints, tipHints, missingHints;
        private HintBar[] seatHints;
        // Cached so polling for joining pads does not allocate a delegate every frame.
        private Func<Gamepad, bool> seated;
        private Text[] controlsHeaders;
        private Image[] controlsTabs;
        private Text padsLine;
        private GameObject missingLayer;
        private Text missingTitle;

        // A prompt row, written as a spec: "{South} elegir   [Esc] volver". {Control} draws that pad button for the
        // row's family, {Control@Family} for a fixed family, and [Key] draws a keyboard key. Rows over the stage sit on
        // an ink plate; rows on paper do not need one.
        private sealed class HintBar
        {
            public RectTransform Rect;
            public Image Plate;
            public CanvasGroup Group;
            public int FontSize;
            public Color Color;
            public string Built;
            public PadFamily BuiltFamily;
        }

        private HintBar Hints(Transform parent, Vector2 anchor, Vector2 position, int fontSize, Color color, float align = .5f, bool plate = false)
        {
            RectTransform rect = Node("Ayuda", parent, anchor, position, new Vector2(10, fontSize * 1.6f));
            rect.pivot = new Vector2(align, .5f);
            var bar = new HintBar { Rect = rect, FontSize = fontSize, Color = color };
            if (plate)
            {
                // The plate stretches with the row, a little wider than its contents.
                bar.Plate = Stretch("Placa", rect).gameObject.AddComponent<Image>();
                bar.Plate.rectTransform.offsetMin = new Vector2(-fontSize * .8f, -fontSize * .3f);
                bar.Plate.rectTransform.offsetMax = new Vector2(fontSize * .8f, fontSize * .3f);
                bar.Plate.sprite = pill;
                bar.Plate.type = Image.Type.Sliced;
                bar.Plate.color = new Color(GlyphBase.r, GlyphBase.g, GlyphBase.b, .84f);
                bar.Plate.raycastTarget = false;
            }
            return bar;
        }

        private void SetHints(HintBar bar, string spec, PadFamily family)
        {
            if (bar.Built == spec && bar.BuiltFamily == family)
                return;
            bar.Built = spec;
            bar.BuiltFamily = family;
            for (int i = bar.Rect.childCount - 1; i >= (bar.Plate ? 1 : 0); i--)
            {
                GameObject old = bar.Rect.GetChild(i).gameObject;
                old.SetActive(false);
                Destroy(old);
            }
            float height = Mathf.Round(bar.FontSize * 1.5f), x = 0;
            int at = 0;
            while (at < spec.Length)
            {
                char open = spec[at];
                int close = open is '{' or '[' ? spec.IndexOf(open == '{' ? '}' : ']', at) : -1;
                RectTransform piece;
                if (close > at)
                {
                    string token = spec.Substring(at + 1, close - at - 1);
                    piece = open == '{' ? PadGlyph(bar.Rect, token, family, height) : KeyCap(bar.Rect, token, bar.FontSize, height);
                    at = close + 1;
                    x += 3;
                }
                else
                {
                    int next = spec.IndexOfAny(new[] { '{', '[' }, at + 1);
                    if (next < 0)
                        next = spec.Length;
                    Text label = Label(bar.Rect, Vector2.zero, Vector2.zero, Vector2.zero, spec.Substring(at, next - at), bar.FontSize, bar.Color,
                        TextAnchor.MiddleLeft);
                    label.horizontalOverflow = HorizontalWrapMode.Overflow;
                    piece = label.rectTransform;
                    piece.sizeDelta = new Vector2(Mathf.Ceil(label.preferredWidth), height);
                    at = next;
                }
                piece.anchorMin = piece.anchorMax = new Vector2(0, .5f);
                piece.pivot = new Vector2(0, .5f);
                piece.anchoredPosition = new Vector2(x, 0);
                x += piece.sizeDelta.x + (close > 0 ? 3 : 0);
            }
            bar.Rect.sizeDelta = new Vector2(x, height);
        }

        private RectTransform PadGlyph(Transform parent, string token, PadFamily family, float size)
        {
            int split = token.IndexOf('@');
            if (split >= 0)
            {
                Enum.TryParse(token.Substring(split + 1), out family);
                token = token.Substring(0, split);
            }
            if (!Enum.TryParse(token, out PadControl control))
                return KeyCap(parent, token, Mathf.RoundToInt(size * .6f), size);
            switch (control)
            {
                case PadControl.South:
                case PadControl.East:
                case PadControl.West:
                case PadControl.North:
                    return FaceButton(parent, family, control, size);
                case PadControl.Start when family == PadFamily.Xbox:
                    return Badge(parent, size, menu, Color.white);
                case PadControl.Start when family == PadFamily.Nintendo:
                    return Lettered(parent, size, GlyphBase, "+", Color.white);
                case PadControl.LeftStick:
                    return Badge(parent, size, stick, GlyphRim);
                case PadControl.Dpad:
                    return Badge(parent, size, plus, GlyphRim);
                default:
                    // Shoulders, triggers and the PlayStation OPTIONS button are plates with their printed name.
                    return Plate(parent, PadLabels.Of(family, control), size, control == PadControl.Start);
            }
        }

        private RectTransform FaceButton(Transform parent, PadFamily family, PadControl control, float size)
        {
            if (family == PadFamily.PlayStation)
            {
                (Sprite shape, Color tint) = control switch
                {
                    PadControl.South => (cross, Visuals.Hex("8DB8FF")),
                    PadControl.East => (ring, Visuals.Hex("FF6B7A")),
                    PadControl.West => (square, Visuals.Hex("F592DA")),
                    _ => (triangle, Visuals.Hex("3FDCAD"))
                };
                return Badge(parent, size, shape, tint);
            }
            string letter = PadLabels.Of(family, control);
            if (family == PadFamily.Nintendo)
                return Lettered(parent, size, GlyphBase, letter, Color.white);
            // Xbox colors: A green, B red, X blue, Y yellow (dark letter for contrast).
            Color fill = control switch
            {
                PadControl.South => Visuals.Hex("52B83E"),
                PadControl.East => Visuals.Hex("E5483D"),
                PadControl.West => Visuals.Hex("2F80E4"),
                _ => Visuals.Hex("F5C22B")
            };
            return Lettered(parent, size, fill, letter, control == PadControl.North ? GlyphInk : Color.white);
        }

        // A dark disc with a light rim and a symbol. An ink ring keeps the light rim visible on paper.
        private RectTransform Badge(Transform parent, float size, Sprite symbol, Color tint)
        {
            RectTransform rim = Shape(parent, disc, size, GlyphRim, "Botón");
            Inked(rim.GetComponent<Image>(), 1.2f, Vector2.zero);
            Shape(rim, disc, size - 4, GlyphBase, "Fondo");
            Shape(rim, symbol, size * .62f, tint, "Símbolo");
            return rim;
        }

        private RectTransform Lettered(Transform parent, float size, Color fill, string letter, Color ink)
        {
            RectTransform rim = Shape(parent, disc, size, GlyphRim, "Botón");
            Inked(rim.GetComponent<Image>(), 1.2f, Vector2.zero);
            Shape(rim, disc, size - 4, fill, "Fondo");
            Text label = Label(rim, new Vector2(.5f, .5f), new Vector2(0, -1), new Vector2(size, size), letter, Mathf.RoundToInt(size * .62f), ink,
                TextAnchor.MiddleCenter, 0, display);
            label.horizontalOverflow = HorizontalWrapMode.Overflow;
            return rim;
        }

        // Shoulder, trigger and OPTIONS plates: the printed name on a light rounded plate with an ink edge.
        private RectTransform Plate(Transform parent, string text, float size, bool small)
        {
            int fontSize = Mathf.RoundToInt(size * (small ? .44f : .56f));
            float height = Mathf.Round(size * .8f);
            Image back = Box(parent, new Vector2(0, .5f), Vector2.zero, new Vector2(10, height), GlyphRim, soft, "Placa");
            Inked(back, 1.5f, new Vector2(0, -2.5f));
            Text label = Label(back.transform, new Vector2(.5f, .5f), new Vector2(0, -1), new Vector2(10, height), text, fontSize, GlyphInk,
                TextAnchor.MiddleCenter, 0, display);
            label.horizontalOverflow = HorizontalWrapMode.Overflow;
            float width = Mathf.Max(height * 1.25f, Mathf.Ceil(label.preferredWidth) + height * .55f);
            back.rectTransform.sizeDelta = new Vector2(width, height);
            label.rectTransform.sizeDelta = new Vector2(width, height);
            return back.rectTransform;
        }

        private RectTransform KeyCap(Transform parent, string text, int fontSize, float size)
        {
            float height = Mathf.Round(size * .86f);
            Image back = Box(parent, new Vector2(0, .5f), Vector2.zero, new Vector2(10, height), GlyphRim, soft, "Tecla");
            Inked(back, 1.5f, new Vector2(0, -3));
            Text label = Label(back.transform, new Vector2(.5f, .5f), new Vector2(0, 0), new Vector2(10, height), text,
                fontSize, GlyphInk, TextAnchor.MiddleCenter, 0, display);
            label.horizontalOverflow = HorizontalWrapMode.Overflow;
            float width = Mathf.Max(height, Mathf.Ceil(label.preferredWidth) + height * .6f);
            back.rectTransform.sizeDelta = new Vector2(width, height);
            label.rectTransform.sizeDelta = new Vector2(width, height);
            return back.rectTransform;
        }

        private static RectTransform Shape(Transform parent, Sprite sprite, float size, Color color, string name)
        {
            var image = Node(name, parent, new Vector2(.5f, .5f), Vector2.zero, new Vector2(size, size)).gameObject.AddComponent<Image>();
            image.sprite = sprite;
            image.color = color;
            image.raycastTarget = false;
            image.preserveAspect = true;
            return image.rectTransform;
        }

        // ---------- Prompt texts ----------
        private static string KeyOrPad(Scheme scheme, string key, string pad) => scheme.Pad ? pad : key;

        private string TitleSpec(Scheme s) => KeyOrPad(s, "[Enter] elegir      [Flechas] moverte", "{South} elegir      {Dpad} moverte");

        private string SetupSpec(Scheme s)
        {
            string spec = KeyOrPad(s, "[Flechas] elegir y cambiar      [Enter] aceptar      [Esc] volver",
                "{Dpad} elegir y cambiar      {South} aceptar      {East} volver");
            Gamepad free = FreePad();
            if (free != null)
                return spec + $"      ·      {{South@{Pads.FamilyOf(free)}}} en otro mando: unirse";
            return Gamepad.all.Count == 0 ? spec + "      ·      Conecta un mando para jugar con él" : spec;
        }

        private static string ControlsSpec(Scheme s) =>
            KeyOrPad(s, "[Esc] volver      [M] música      [Alt] + [Enter] pantalla completa", "{East} volver");

        private static string PauseSpec(Scheme s) => KeyOrPad(s, "[Enter] elegir      [Esc] continuar", "{South} elegir      {East} continuar");

        // A joining computer opens its own small menu instead of pausing the host's match.
        private static string MatchSpec(Scheme s, bool mirroring) => mirroring
            ? KeyOrPad(s, "[Esc] menú", "{Start} menú")
            : KeyOrPad(s, "[Esc] pausa", "{Start} pausa");

        // The tips shown during the first round, for pads and for each keyboard layout (Full, Left, Right).
        private static readonly string[] PadTips =
        {
            "Toca {LeftShoulder} o {RightShoulder} para golpear · mantenlos para agarrar",
            "Agarra con {LeftShoulder} {RightShoulder} y alza los brazos con {North} para levantar",
            "Suelta con los brazos arriba para lanzar lejos · gira con {LeftStick}",
            "¿Te avientan? Mantén las manos: te cuelgas del borde",
            "Colgado: mantén {North} para trepar o {South} para impulsarte"
        };

        private static readonly string[][] KeyTips = { KeyboardTips("J", "L", "I", "Espacio"), KeyboardTips("Q", "E", "R", "Espacio"),
            KeyboardTips("J", "L", "I", "Shift") };

        private static string[] KeyboardTips(string left, string right, string arms, string jump) => new[]
        {
            $"Toca [{left}] o [{right}] para golpear · mantenlas para agarrar",
            $"Agarra con las dos manos y alza los brazos con [{arms}] para levantar",
            "Suelta con los brazos arriba para lanzar lejos",
            "¿Te avientan? Mantén las manos: te cuelgas del borde",
            $"Colgado: mantén [{arms}] para trepar o [{jump}] para impulsarte"
        };

        private static string TipSpec(int index, Scheme s) => s.Pad ? PadTips[index] : KeyTips[(int)s.Keys][index];

        // The hint under a setup seat: whose pad it is and whether it is there.
        private string SeatSpec(MatchDirector.Seat seat, bool selected, Scheme s)
        {
            if (selected && seat.Kind != MatchDirector.SeatKind.Empty)
                return KeyOrPad(s, "[Enter] vestir al luchador", "{South} vestir al luchador");
            if (seat.Kind != MatchDirector.SeatKind.Gamepad)
                return null;
            if (seat.Device != null && seat.Device.added)
            {
                PadFamily family = Pads.FamilyOf(seat.Device);
                return $"{{LeftShoulder@{family}}} {{RightShoulder@{family}}} manos  {{South@{family}}} salto";
            }
            if (seat.Device != null)
                return "Desconectado: reconéctalo";
            Gamepad free = FreePad();
            return free != null ? $"Pulsa {{South@{Pads.FamilyOf(free)}}} en tu mando" : "Conecta un mando";
        }

        private Gamepad FreePad()
        {
            foreach (Gamepad pad in Gamepad.all)
                if (!director.PadSeated(pad))
                    return pad;
            return null;
        }

        // "J2 · MANDO DESCONECTADO" on the pause screen, and how to get back in.
        private void RefreshMissingPads(Scheme scheme)
        {
            int count = 0;
            string seats = "";
            PadFamily family = scheme.Family;
            Arena arena = director.Arena;
            for (int slot = 0; arena != null && slot < arena.Count; slot++)
                if (director.PadMissing(slot))
                {
                    seats += (count++ > 0 ? " Y " : "") + $"J{director.SeatOfSlot[slot] + 1}";
                    if (director.Seats[director.SeatOfSlot[slot]].Device is { } lost)
                        family = Pads.FamilyOf(lost);
                }
            bool missing = count > 0;
            Show(missingLayer, missing);
            if (!missing)
                return;
            Gamepad free = FreePad();
            if (free != null)
                family = Pads.FamilyOf(free);
            missingTitle.text = count == 1 ? $"{seats} · MANDO DESCONECTADO" : $"{seats} · MANDOS DESCONECTADOS";
            SetHints(missingHints, free != null ? "Pulsa {South} en el mando libre para tomar su lugar, o reconecta el suyo"
                : "Reconecta el mando, o conecta otro y pulsa {South}", family);
        }

        // ---------- Glyph sprites ----------
        private static void BuildGlyphSprites()
        {
            if (disc)
                return;
            const float w = .085f;
            disc = ShapeSprite(p => p.magnitude - .97f);
            ring = ShapeSprite(p => Mathf.Abs(p.magnitude - .58f) - w * 1.15f);
            cross = ShapeSprite(p => Mathf.Min(Segment(p, new Vector2(-.56f, -.56f), new Vector2(.56f, .56f)),
                Segment(p, new Vector2(-.56f, .56f), new Vector2(.56f, -.56f))) - w * 1.25f);
            square = ShapeSprite(p => Mathf.Min(Mathf.Min(Segment(p, new Vector2(-.55f, -.55f), new Vector2(.55f, -.55f)),
                Segment(p, new Vector2(.55f, -.55f), new Vector2(.55f, .55f))), Mathf.Min(Segment(p, new Vector2(.55f, .55f), new Vector2(-.55f, .55f)),
                Segment(p, new Vector2(-.55f, .55f), new Vector2(-.55f, -.55f)))) - w * 1.1f);
            Vector2 top = new(0, .62f), left = new(-.64f, -.5f), right = new(.64f, -.5f);
            triangle = ShapeSprite(p => Mathf.Min(Mathf.Min(Segment(p, top, left), Segment(p, left, right)), Segment(p, right, top)) - w * 1.1f);
            menu = ShapeSprite(p => Mathf.Min(Mathf.Min(Segment(p, new Vector2(-.6f, .42f), new Vector2(.6f, .42f)),
                Segment(p, new Vector2(-.6f, 0), new Vector2(.6f, 0))), Segment(p, new Vector2(-.6f, -.42f), new Vector2(.6f, -.42f))) - w * 1.1f);
            plus = ShapeSprite(p => Mathf.Min(BoxDistance(p, new Vector2(.27f, .82f)), BoxDistance(p, new Vector2(.82f, .27f))) - .04f);
            stick = ShapeSprite(p => Mathf.Min(Mathf.Abs(p.magnitude - .74f) - w, p.magnitude - .4f));
        }

        private static float Segment(Vector2 p, Vector2 a, Vector2 b)
        {
            Vector2 ab = b - a;
            float h = Mathf.Clamp01(Vector2.Dot(p - a, ab) / ab.sqrMagnitude);
            return (p - a - ab * h).magnitude;
        }

        private static float BoxDistance(Vector2 p, Vector2 half)
        {
            var q = new Vector2(Mathf.Abs(p.x) - half.x, Mathf.Abs(p.y) - half.y);
            return Vector2.Max(q, Vector2.zero).magnitude + Mathf.Min(Mathf.Max(q.x, q.y), 0);
        }

        // A white shape with soft edges from a distance function over [-1, 1]²; the image color tints it.
        private static Sprite ShapeSprite(Func<Vector2, float> distance, int size = 128)
        {
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false)
            {
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear
            };
            var pixels = new Color32[size * size];
            float half = size / 2f;
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    var p = new Vector2((x + .5f) / half - 1, (y + .5f) / half - 1);
                    float d = distance(p) * half;
                    pixels[y * size + x] = new Color32(255, 255, 255, (byte)Mathf.RoundToInt(Mathf.Clamp01(.5f - d) * 255));
                }
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            return Sprite.Create(texture, new Rect(0, 0, size, size), new Vector2(.5f, .5f), 100);
        }
    }
}
