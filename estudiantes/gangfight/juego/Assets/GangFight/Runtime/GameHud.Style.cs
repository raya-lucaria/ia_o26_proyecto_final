using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;

namespace GangFight
{
    // The interface's look: a printed fight poster. Cream paper and near-black ink with three flat inks (pink, yellow
    // and blue), hard offset shadows instead of glows, condensed poster type, and springy motion that matches the
    // gummy fighters. Every shape is drawn from a distance function at startup; nothing is imported.
    internal sealed partial class GameHud
    {
        // ---------- Inks ----------
        private static readonly Color Paper = Visuals.Hex("F6EDDC");
        private static readonly Color PaperDim = Visuals.Hex("D6C8B0");
        private static readonly Color Ink = Visuals.Hex("1D1527");
        private static readonly Color InkSoft = new(.114f, .082f, .153f, .72f);
        private static readonly Color Hot = Visuals.Hex("FF3D7F");
        private static readonly Color HotDeep = Visuals.Hex("D6145F");
        private static readonly Color Sun = Visuals.Hex("FFC93C");
        private static readonly Color Cobalt = Visuals.Hex("2D5BE3");
        private static readonly Color Scrim = new(.07f, .05f, .1f, .64f);
        // Light text over the stage or over ink, and its quieter version.
        private static readonly Color TextColor = Paper;
        private static readonly Color Muted = new(.84f, .8f, .87f);

        // Texts built once, so refreshing the screens every frame does not allocate.
        private static readonly string[] UpperNames = Palette.All.Select(p => p.Name.ToUpperInvariant()).ToArray();
        private static readonly string[] StageTitles = Stage.Ids.Select(id => Stage.TitleOf(id).ToUpperInvariant()).ToArray();
        private static readonly string[] Numbers = Enumerable.Range(0, 100).Select(n => n.ToString()).ToArray();

        private static string Number(int n) => n >= 0 && n < Numbers.Length ? Numbers[n] : n.ToString();

        // Ink or paper, whichever reads better on a fill.
        private static Color InkOn(Color fill) => .2126f * fill.r + .7152f * fill.g + .0722f * fill.b > .5f ? Ink : Paper;

        // ---------- Type ----------
        // `font` is the text face; `display` is condensed poster type for titles, names, numbers and buttons.
        private Font display;

        private static Font OsFont(params string[] names)
        {
            Font face = Font.CreateDynamicFontFromOSFont(names, 64);
            return face ? face : Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        }

        private void LoadFonts()
        {
            font = OsFont("Avenir Next Condensed Demi Bold", "Avenir Next Demi Bold", "Segoe UI Semibold", "Helvetica Neue", "Arial");
            display = OsFont("Futura Condensed ExtraBold", "Avenir Next Condensed Heavy", "Impact", "Arial Black", "Arial");
        }

        // ---------- Shapes ----------
        private static Sprite plain, soft, ticket, frame, burst, star, meter, chevron, rays, stripes, tape, bigDisc, minus;

        private static void BuildStyleSprites()
        {
            if (plain)
                return;
            plain = RoundedSprite(48, 7);
            soft = RoundedSprite(64, 15);
            // A ticket: a card with its corners bitten out.
            ticket = PixelSprite(64, 64, (x, y) =>
            {
                float box = Mathf.Max(Mathf.Abs(x - 32), Mathf.Abs(y - 32)) - 31;
                float bite = Mathf.Max(Mathf.Max(11 - Distance(x, y, 0, 0), 11 - Distance(x, y, 64, 0)),
                    Mathf.Max(11 - Distance(x, y, 0, 64), 11 - Distance(x, y, 64, 64)));
                return Edge(Mathf.Max(box, bite));
            }, 14);
            // The outline of a rubber stamp.
            frame = PixelSprite(48, 48, (x, y) => Edge(Mathf.Abs(RoundBox(x - 24, y - 24, 22, 22, 6)) - 2.5f), 12);
            burst = PixelSprite(128, 128, (x, y) =>
            {
                float dx = x - 64, dy = y - 64, r = Mathf.Sqrt(dx * dx + dy * dy);
                float spike = Mathf.Abs(Mathf.Repeat(Mathf.Atan2(dy, dx) * 16 / (2 * Mathf.PI), 1) - .5f) * 2;
                return Edge((r - Mathf.Lerp(47, 63, spike)) * .7f);
            });
            star = PixelSprite(64, 64, (x, y) => Edge(Star5(new Vector2(x - 32, y - 34), 30, .46f)));
            meter = PixelSprite(128, 128, (x, y) => Edge(Mathf.Abs(Distance(x, y, 64, 64) - 56) - 7));
            bigDisc = PixelSprite(256, 256, (x, y) => Edge(Distance(x, y, 128, 128) - 126));
            chevron = PixelSprite(64, 64, (x, y) => Edge(Triangle(new Vector2(x, y), new Vector2(20, 12), new Vector2(52, 32), new Vector2(20, 52)) - 3));
            // Sun rays that fade out toward the edge, for poster bursts behind a title or a champion.
            rays = PixelSprite(256, 256, (x, y) =>
            {
                float dx = x - 128, dy = y - 128, r = Mathf.Sqrt(dx * dx + dy * dy);
                float wedge = Mathf.Clamp01(.5f + Mathf.Sin(Mathf.Atan2(dy, dx) * 14) * r / 14);
                return wedge * Mathf.SmoothStep(1, 0, (r / 128 - .45f) / .55f);
            });
            stripes = PixelSprite(32, 32, (x, y) => Edge((Mathf.Abs(Mathf.Repeat(x + y, 16) - 8) - 4) * .707f), 0, true);
            // A strip of paper tape with torn ends.
            tape = PixelSprite(80, 28, (x, y) =>
            {
                float jag = Mathf.Abs(Mathf.Repeat(y / 5, 1) - .5f) * 5;
                return Edge(Mathf.Max(Mathf.Max(3 + jag - x, x - (77 - jag)), Mathf.Abs(y - 14) - 13));
            });
            minus = ShapeSprite(p => BoxDistance(p, new Vector2(.82f, .27f)) - .04f);
        }

        private static Sprite RoundedSprite(int size, int radius) =>
            PixelSprite(size, size, (x, y) => Edge(RoundBox(x - size / 2f, y - size / 2f, size / 2f - .5f, size / 2f - .5f, radius)),
                Mathf.Min(radius + 1, size / 2f - 1));

        // A white image from a function that returns each pixel's coverage; the image color tints it.
        private static Sprite PixelSprite(int width, int height, Func<float, float, float> coverage, float border = 0, bool repeat = false)
        {
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, false)
            {
                wrapMode = repeat ? TextureWrapMode.Repeat : TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear
            };
            var pixels = new Color32[width * height];
            for (int y = 0; y < height; y++)
                for (int x = 0; x < width; x++)
                    pixels[y * width + x] = new Color32(255, 255, 255, (byte)Mathf.RoundToInt(Mathf.Clamp01(coverage(x + .5f, y + .5f)) * 255));
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            return Sprite.Create(texture, new Rect(0, 0, width, height), new Vector2(.5f, .5f), 100, 0, SpriteMeshType.FullRect,
                new Vector4(border, border, border, border));
        }

        // Coverage of a pixel at a signed distance (negative inside), smoothed over one pixel.
        private static float Edge(float distance) => Mathf.Clamp01(.5f - distance);

        private static float Distance(float x, float y, float cx, float cy) => Mathf.Sqrt((x - cx) * (x - cx) + (y - cy) * (y - cy));

        private static float RoundBox(float x, float y, float halfX, float halfY, float radius)
        {
            float qx = Mathf.Abs(x) - halfX + radius, qy = Mathf.Abs(y) - halfY + radius;
            return new Vector2(Mathf.Max(qx, 0), Mathf.Max(qy, 0)).magnitude + Mathf.Min(Mathf.Max(qx, qy), 0) - radius;
        }

        // A counterclockwise triangle: the largest distance past any of its sides.
        private static float Triangle(Vector2 p, Vector2 a, Vector2 b, Vector2 c) => Mathf.Max(Mathf.Max(Side(p, a, b), Side(p, b, c)), Side(p, c, a));

        private static float Side(Vector2 p, Vector2 a, Vector2 b)
        {
            Vector2 along = (b - a).normalized;
            return Vector2.Dot(p - a, new Vector2(along.y, -along.x));
        }

        // A five-pointed star with outer radius r and inner ratio rf (Inigo Quilez's exact distance).
        private static float Star5(Vector2 p, float r, float rf)
        {
            var k1 = new Vector2(.809016994f, -.587785252f);
            var k2 = new Vector2(-k1.x, k1.y);
            p.x = Mathf.Abs(p.x);
            p -= 2 * Mathf.Max(Vector2.Dot(k1, p), 0) * k1;
            p -= 2 * Mathf.Max(Vector2.Dot(k2, p), 0) * k2;
            p.x = Mathf.Abs(p.x);
            p.y -= r;
            Vector2 ba = rf * new Vector2(-k1.y, k1.x) - new Vector2(0, 1);
            float h = Mathf.Clamp(Vector2.Dot(p, ba) / Vector2.Dot(ba, ba), 0, r);
            return (p - ba * h).magnitude * Mathf.Sign(p.y * ba.x - p.x * ba.y);
        }

        // ---------- Motion ----------
        // A soft spring that overshoots a little, like the fighters' jelly. Runs on unscaled time so it moves in the pause.
        private sealed class Spring
        {
            public float Value, Velocity;

            public Spring(float value) => Value = value;

            public float Step(float target, float stiffness = 260, float damping = 17)
            {
                float dt = Mathf.Min(Time.unscaledDeltaTime, 1 / 30f);
                Velocity += (stiffness * (target - Value) - damping * Velocity) * dt;
                Value += Velocity * dt;
                return Value;
            }
        }

        private static float EaseOutBack(float t)
        {
            const float c1 = 1.70158f, c3 = c1 + 1;
            float u = t - 1;
            return 1 + c3 * u * u * u + c1 * u * u;
        }

        private static float EaseInOut(float t) => t < .5f ? 4 * t * t * t : 1 - Mathf.Pow(-2 * t + 2, 3) / 2;

        // A sheet, ticket or sticker: a face with an ink edge and a hard shadow, and springs that lift, grow and tilt it
        // when it is picked. Content goes under Rect, above the face.
        private sealed class Piece
        {
            public RectTransform Rect;
            public Image Face;
            public Outline Edge;
            public Shadow Drop;
            public Text Label;
            public Vector2 Home;
            public float Rest;
            public readonly Spring Lift = new(0), Scale = new(1), Tilt = new(0);
        }

        private Piece Sheet(Transform parent, Vector2 anchor, Vector2 position, Vector2 size, Color color, Sprite sprite = null,
            float edge = 3, float drop = 9, float rest = 0, string name = "Hoja")
        {
            RectTransform rect = Node(name, parent, anchor, position, size);
            rect.localRotation = Quaternion.Euler(0, 0, rest);
            Image face = Stretch("Cara", rect).gameObject.AddComponent<Image>();
            face.sprite = sprite ? sprite : plain;
            face.type = Image.Type.Sliced;
            face.color = color;
            face.raycastTarget = false;
            var piece = new Piece { Rect = rect, Face = face, Home = position, Rest = rest };
            piece.Tilt.Value = rest;
            if (edge > 0)
            {
                piece.Edge = face.gameObject.AddComponent<Outline>();
                piece.Edge.effectColor = Ink;
                piece.Edge.effectDistance = new Vector2(edge, edge);
            }
            if (drop > 0)
            {
                piece.Drop = face.gameObject.AddComponent<Shadow>();
                piece.Drop.effectColor = Ink;
                piece.Drop.effectDistance = new Vector2(drop * .8f, -drop);
            }
            return piece;
        }

        private Piece Ticket(Transform parent, Vector2 anchor, Vector2 position, Vector2 size, string text, int fontSize, Action onClick,
            float rest = 0)
        {
            Piece piece = Sheet(parent, anchor, position, size, Paper, ticket, 3, 7, rest, "Botón");
            piece.Face.raycastTarget = true;
            var button = piece.Face.gameObject.AddComponent<UnityEngine.UI.Button>();
            button.targetGraphic = piece.Face;
            button.transition = Selectable.Transition.None;
            button.navigation = new Navigation { mode = Navigation.Mode.None };
            button.onClick.AddListener(() => onClick());
            piece.Label = Label(piece.Rect, new Vector2(.5f, .5f), new Vector2(0, 1), size - new Vector2(28, 4), text, fontSize, Ink,
                TextAnchor.MiddleCenter, 0, display);
            piece.Label.resizeTextForBestFit = true;
            piece.Label.resizeTextMinSize = Mathf.Max(12, fontSize / 2);
            piece.Label.resizeTextMaxSize = fontSize;
            return piece;
        }

        // Springs a piece toward its picked or resting pose.
        private static void Settle(Piece piece, bool picked, float lift = 6, float grow = 1.06f, float tilt = -2.2f)
        {
            float scale = piece.Scale.Step(picked ? grow : 1);
            piece.Rect.localScale = new Vector3(scale, scale, 1);
            piece.Rect.localRotation = Quaternion.Euler(0, 0, piece.Tilt.Step(picked ? tilt : piece.Rest));
            piece.Rect.anchoredPosition = piece.Home + new Vector2(0, piece.Lift.Step(picked ? lift : 0));
        }

        // A picked ticket turns pink with paper letters; the others are paper with ink letters.
        private static void Style(Piece ticket, bool picked) => Style(ticket, picked, Paper, Ink);

        private static void Style(Piece ticket, bool picked, Color idle, Color idleInk)
        {
            Tint(ticket.Face, picked ? Hot : idle);
            Tint(ticket.Label, picked ? Paper : idleInk);
            Settle(ticket, picked);
        }

        // A picked panel wears a thicker pink edge and a pink shadow.
        private static void Mark(Piece piece, bool picked)
        {
            Color color = picked ? Hot : Ink;
            if (piece.Edge != null && piece.Edge.effectColor != color)
            {
                piece.Edge.effectColor = color;
                piece.Edge.effectDistance = picked ? new Vector2(5, 5) : new Vector2(3, 3);
            }
            if (piece.Drop != null && piece.Drop.effectColor != color)
                piece.Drop.effectColor = color;
        }

        // A squash on press; the spring bounces it back.
        private static void Punch(Piece piece, float amount = .16f) => piece.Scale.Value -= amount;

        // Color changes rebuild a graphic's mesh, so only set them when they change.
        private static void Tint(Graphic graphic, Color color)
        {
            if (graphic.color != color)
                graphic.color = color;
        }

        private static void Write(Text label, string text)
        {
            if (label.text != text)
                label.text = text;
        }

        // ---------- Lettering ----------
        // A hard ink edge and an offset ink shadow, so letters read over any stage.
        private static void Inked(Graphic graphic, float edge, Vector2 drop)
        {
            if (edge > 0)
            {
                var outline = graphic.gameObject.AddComponent<Outline>();
                outline.effectColor = Ink;
                outline.effectDistance = new Vector2(edge, -edge);
            }
            if (drop != Vector2.zero)
            {
                var shadow = graphic.gameObject.AddComponent<Shadow>();
                shadow.effectColor = Ink;
                shadow.effectDistance = drop;
            }
        }

        // Poster lettering: condensed type with an ink edge and a sign painter's block shadow `depth` pixels deep, in ink
        // unless `block` names another color.
        private Text Heading(Transform parent, Vector2 anchor, Vector2 position, Vector2 size, string text, int fontSize, Color color,
            float depth, TextAnchor alignment = TextAnchor.MiddleCenter, Color? block = null)
        {
            Text label = Label(parent, anchor, position, size, text, fontSize, color, alignment, 0, display);
            var outline = label.gameObject.AddComponent<Outline>();
            outline.effectColor = Ink;
            float edge = Mathf.Clamp(fontSize / 30f, 1.5f, 5);
            outline.effectDistance = new Vector2(edge, -edge);
            if (depth > 0)
            {
                var extrude = label.gameObject.AddComponent<Extrude>();
                extrude.Color = block ?? Ink;
                extrude.Steps = Mathf.CeilToInt(depth / 1.4f);
                extrude.Step = new Vector2(.6f, -.8f) * (depth / extrude.Steps);
            }
            return label;
        }

        // A small image from a shape sprite, kept square.
        private static Image Icon(Transform parent, Vector2 anchor, Vector2 position, float size, Sprite sprite, Color color, string name = "Icono")
        {
            var image = Node(name, parent, anchor, position, new Vector2(size, size)).gameObject.AddComponent<Image>();
            image.sprite = sprite;
            image.color = color;
            image.raycastTarget = false;
            return image;
        }

        // A round ink button with a paper symbol: arrows, minus and plus.
        private Image RoundButton(Transform parent, Vector2 anchor, Vector2 position, float size, Sprite symbol, float angle, Action onClick,
            string name = "Flecha")
        {
            Image back = Icon(parent, anchor, position, size, bigDisc, Ink, name);
            back.raycastTarget = true;
            var shadow = back.gameObject.AddComponent<Shadow>();
            shadow.effectColor = new Color(Ink.r, Ink.g, Ink.b, .5f);
            shadow.effectDistance = new Vector2(3, -4);
            var button = back.gameObject.AddComponent<UnityEngine.UI.Button>();
            button.targetGraphic = back;
            button.transition = Selectable.Transition.None;
            button.navigation = new Navigation { mode = Navigation.Mode.None };
            button.onClick.AddListener(() => onClick());
            Image mark = Icon(back.transform, new Vector2(.5f, .5f), symbol == chevron ? new Vector2(size * .04f, 0) : Vector2.zero,
                size * (symbol == chevron ? .56f : .5f), symbol, Paper, "Símbolo");
            mark.rectTransform.localRotation = Quaternion.Euler(0, 0, angle);
            return back;
        }

        // A round portrait: an ink rim with a hard shadow, a colored disc that masks the face, and the face.
        private RawImage Medallion(Transform parent, Vector2 anchor, Vector2 position, float size, out Image disc, float rim = 5, float drop = 6)
        {
            Image ring = Icon(parent, anchor, position, size + rim * 2, bigDisc, Ink, "Medalla");
            if (drop > 0)
            {
                var shadow = ring.gameObject.AddComponent<Shadow>();
                shadow.effectColor = Ink;
                shadow.effectDistance = new Vector2(drop * .8f, -drop);
            }
            disc = Icon(ring.transform, new Vector2(.5f, .5f), Vector2.zero, size, bigDisc, Paper, "Fondo");
            disc.gameObject.AddComponent<Mask>().showMaskGraphic = true;
            var face = Node("Retrato", disc.transform, new Vector2(.5f, .5f), new Vector2(0, -size * .02f), new Vector2(size * 1.06f, size * 1.06f))
                .gameObject.AddComponent<RawImage>();
            face.raycastTarget = false;
            return face;
        }

        // A rubber stamp across a card: an inked frame and a word.
        private RectTransform Stamp(Transform parent, Vector2 position, Vector2 size, string text, int fontSize, Color color, float angle)
        {
            RectTransform rect = Node("Sello", parent, new Vector2(.5f, .5f), position, size);
            rect.localRotation = Quaternion.Euler(0, 0, angle);
            Image border = Stretch("Marco", rect).gameObject.AddComponent<Image>();
            border.sprite = frame;
            border.type = Image.Type.Sliced;
            border.color = color;
            border.raycastTarget = false;
            Label(rect, new Vector2(.5f, .5f), new Vector2(0, 1), size, text, fontSize, color, TextAnchor.MiddleCenter, 0, display);
            return rect;
        }

        // A strip of paper tape at a corner of a sheet.
        private static void Tape(Transform parent, Vector2 anchor, Vector2 position, float angle)
        {
            Image strip = Node("Cinta", parent, anchor, position, new Vector2(118, 38)).gameObject.AddComponent<Image>();
            strip.sprite = tape;
            strip.color = new Color(.96f, .9f, .74f, .88f);
            strip.raycastTarget = false;
            strip.rectTransform.localRotation = Quaternion.Euler(0, 0, angle);
        }

        // Diagonal stripes over a panel: empty seats, blocked buttons and banners.
        private static Image Stripes(Transform parent, Color color)
        {
            Image image = Stretch("Rayas", parent).gameObject.AddComponent<Image>();
            image.sprite = stripes;
            image.type = Image.Type.Tiled;
            image.color = color;
            image.raycastTarget = false;
            return image;
        }

        // ---------- Screens that slide in ----------
        private sealed class Entrance
        {
            public RectTransform Rect;
            public GameObject Screen;
            public Vector2 Home, From;
            public float Delay, Since = -1;
            public bool Done;
        }

        private readonly List<Entrance> entrances = new();
        private readonly Dictionary<GameObject, float> shownAt = new();

        // Each time `screen` opens, `rect` slides in from `from` (an offset) `delay` seconds later, with a little overshoot.
        private void Enter(RectTransform rect, GameObject screen, Vector2 from, float delay) =>
            entrances.Add(new Entrance { Rect = rect, Screen = screen, Home = rect.anchoredPosition, From = from, Delay = delay });

        // How far along a slide-in is, eased with overshoot: 0 before `delay` seconds after `screen` opened, 1 when done.
        private float Arrival(GameObject screen, float delay)
        {
            if (!shownAt.TryGetValue(screen, out float since))
                return 1;
            float t = (Time.unscaledTime - since - delay) / .42f;
            return t <= 0 ? 0 : t >= 1 ? 1 : EaseOutBack(t);
        }

        private void AnimateEntrances()
        {
            float now = Time.unscaledTime;
            foreach (Entrance entrance in entrances)
            {
                if (!entrance.Screen.activeInHierarchy || !shownAt.TryGetValue(entrance.Screen, out float since))
                    continue;
                if (entrance.Since != since)
                {
                    entrance.Since = since;
                    entrance.Done = false;
                }
                if (entrance.Done)
                    continue;
                float t = (now - since - entrance.Delay) / .42f;
                if (t >= 1)
                {
                    entrance.Rect.anchoredPosition = entrance.Home;
                    entrance.Done = true;
                    continue;
                }
                entrance.Rect.anchoredPosition = entrance.Home + entrance.From * (1 - (t <= 0 ? 0 : EaseOutBack(t)));
            }
        }

        // ---------- Curtain ----------
        // Scene changes hide behind bands of colored paper that drop across the screen and fall away, instead of a fade
        // to black. It follows the director's fade: closing while the fade grows, opening while it shrinks.
        private const int CurtainBands = 7;
        private const float CurtainSize = 2800;
        private RectTransform curtain;
        private RectTransform[] curtainBands;
        private float curtainFade;
        private bool curtainClosing;

        private void BuildCurtain()
        {
            curtain = Node("Cortina", root, new Vector2(.5f, .5f), Vector2.zero, new Vector2(CurtainSize, CurtainSize));
            curtain.localRotation = Quaternion.Euler(0, 0, -14);
            Color[] inks = { Hot, Sun, Cobalt, Paper, Hot, Sun, Cobalt };
            curtainBands = new RectTransform[CurtainBands];
            float width = CurtainSize / CurtainBands;
            for (int i = 0; i < CurtainBands; i++)
            {
                Image band = Box(curtain, new Vector2(.5f, .5f), new Vector2(-CurtainSize / 2 + width * (i + .5f), CurtainSize),
                    new Vector2(width + 6, CurtainSize), inks[i], plain, "Franja");
                // An ink edge leads each band in.
                Box(band.transform, new Vector2(.5f, 0), new Vector2(0, 9), new Vector2(width + 6, 18), Ink, plain, "Filo");
                curtainBands[i] = band.rectTransform;
            }
            curtain.gameObject.SetActive(false);
        }

        private void UpdateCurtain()
        {
            float fade = director.Fade;
            if (fade > curtainFade + 1e-4f)
                curtainClosing = true;
            else if (fade < curtainFade - 1e-4f)
                curtainClosing = false;
            curtainFade = fade;
            bool shown = fade > .001f;
            if (curtain.gameObject.activeSelf != shown)
                curtain.gameObject.SetActive(shown);
            if (!shown)
                return;
            // Over everything, except while a menu swaps the stage behind itself.
            int index = director.InMenu && director.BackdropTransition ? 0 : root.childCount - 1;
            if (curtain.GetSiblingIndex() != index)
                curtain.SetSiblingIndex(index);
            for (int i = 0; i < CurtainBands; i++)
            {
                float lag = .5f * i / (CurtainBands - 1);
                float t = EaseInOut(Mathf.Clamp01((curtainClosing ? fade : 1 - fade) * 1.5f - lag));
                float y = curtainClosing ? (1 - t) * CurtainSize : -t * CurtainSize;
                curtainBands[i].anchoredPosition = new Vector2(curtainBands[i].anchoredPosition.x, y);
            }
        }
    }
}
