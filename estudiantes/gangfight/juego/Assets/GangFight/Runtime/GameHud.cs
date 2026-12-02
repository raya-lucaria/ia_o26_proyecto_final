using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.UI;
using UnityEngine.UI;

namespace GangFight
{
    // Game interface built with uGUI: title, fight setup, controls, player cards, name tags, banners,
    // pause and results. Keyboard and gamepad navigation run in Update; buttons also take the mouse.
    internal sealed partial class GameHud : MonoBehaviour
    {
        private static readonly Color Panel = new(.07f, .06f, .12f, .84f);
        private static readonly Color PanelSoft = new(1, 1, 1, .1f);
        private static readonly Color TextColor = new(.99f, .97f, .94f);
        private static readonly Color Muted = new(.82f, .8f, .9f);
        private static readonly Color Gold = Visuals.Hex("FFC93C");
        private static readonly Color Pink = Visuals.Hex("FF5A8A");
        private static readonly Color Ink = new(.06f, .03f, .12f, .9f);
        private static readonly Rect FaceArea = new(.385f, .29f, .23f, .48f);
        private static readonly string[] TitleItems = { "JUGAR", "EN RED", "CONTROLES", "SALIR" };
        private static readonly string[] PauseItems = { "CONTINUAR", "REINICIAR RONDA", "MÚSICA: SÍ", "PANTALLA COMPLETA", "MENÚ DE PELEA", "SALIR DEL JUEGO" };
        private static readonly string[] ResultItems = { "REVANCHA", "MENÚ DE PELEA" };

        private sealed class SeatCard
        {
            public Image Back, Underline, Bar, Frame;
            public Text Kind, Number, Name;
            public RawImage Face;
        }

        private sealed class PlayerCard
        {
            public RectTransform Rect;
            public Image Back, Stagger, Badge;
            public RawImage Face;
            public Text Name, Controller, Status;
            public Image[] Pips;
        }

        private sealed class NameTag
        {
            public RectTransform Rect;
            public Image Back, Arrow;
            public Text Label;
        }

        private MatchDirector director;
        private Font font;
        private Sprite rounded, pill, dot;
        private Canvas canvas;
        private RectTransform root;
        private GameObject titleScreen, setupScreen, controlsScreen, matchScreen, pauseLayer, resultsLayer;
        private Text[] logo;
        private (Image back, Text label)[] titleButtons, pauseButtons, resultButtons;
        private Image stageCard, stageMark, roundsCard;
        private Text stageName, stageBlurb, roundsValue;
        private (Image back, Text label) startButton;
        private SeatCard[] seats;
        private Text stageLabel, roundLabel, banner;
        private const int TipCount = 5;
        private Image bannerBack;
        private PlayerCard[] cards;
        private NameTag[] tags;
        private RawImage championFace;
        private Text championName, scoreLine, statsLine;
        private int titleChoice, setupRow, pauseChoice, resultChoice;
        private int builtCards = -1;
        private Image fade;
        // Texts that only change with the arena or the round are rebuilt only then, to keep frames allocation-free.
        private Arena textArena;
        private int textRound = -1;
        private string[] names = new string[4], controllers = new string[4], tagTexts = new string[4], padless = new string[4];
        private readonly int[] koTenths = new int[4];
        // The pad each card was labeled with, so a pad that takes over a seat relabels it.
        private readonly Gamepad[] cardPads = new Gamepad[4];

        public void Connect(MatchDirector owner, Camera captureCamera)
        {
            director = owner;
            seated = director.PadSeated;
            Build(captureCamera);
        }

        // ---------- Input ----------
        private void Update()
        {
            if (director == null)
                return;
            Vector2Int nav = MenuInput.Direction();
            switch (director.State)
            {
                case MatchDirector.Phase.Title:
                    if (nav.y != 0)
                        titleChoice = (titleChoice - nav.y + TitleItems.Length) % TitleItems.Length;
                    if (MenuInput.Confirm())
                        // The pad that picks "JUGAR" plays as J1.
                        ActivateTitle(MenuInput.Pressing());
                    break;
                case MatchDirector.Phase.Setup:
                {
                    // A on a pad that has no seat yet joins instead of acting on the menu.
                    Gamepad joining = MenuInput.Joining(seated);
                    if (joining != null)
                    {
                        director.JoinPad(joining);
                        break;
                    }
                    if (nav.y != 0)
                        setupRow = Mathf.Clamp(setupRow - nav.y, 0, 6);
                    if (nav.x != 0)
                    {
                        if (setupRow == 0) director.ChangeStage(nav.x);
                        else if (setupRow <= 4) director.ChangeSeat(setupRow - 1, nav.x);
                        else if (setupRow == 5) director.ChangeRounds(nav.x);
                    }
                    if (MenuInput.Back())
                        director.ToTitle();
                    else if (MenuInput.Confirm())
                    {
                        if (setupRow == 6)
                            BeginFight();
                        else if (setupRow >= 1 && setupRow <= 4 && director.Seats[setupRow - 1].Kind != MatchDirector.SeatKind.Empty)
                            director.ChangeLook(setupRow - 1);
                        else
                            setupRow = 6;
                    }
                    break;
                }
                case MatchDirector.Phase.Controls:
                    if (MenuInput.Back() || MenuInput.Confirm())
                        director.ToTitle();
                    break;
                case MatchDirector.Phase.Network:
                    NetworkInput(nav);
                    break;
                case MatchDirector.Phase.Results:
                    // On a joining computer the host decides between a rematch and the menu.
                    if (director.Mirroring)
                    {
                        ClientMenuInput(nav);
                        break;
                    }
                    if (nav.x != 0 || nav.y != 0)
                        resultChoice = (resultChoice + 1) % ResultItems.Length;
                    if (director.Timer > 1.2f && MenuInput.Confirm())
                        ActivateResult();
                    break;
                default:
                {
                    if (director.Mirroring)
                    {
                        ClientMenuInput(nav);
                        break;
                    }
                    if (!director.Paused)
                        break;
                    // After a pad dropped out, A on a free pad takes over its fighter (and does nothing else).
                    if (director.AnyPadMissing && director.ClaimPad(MenuInput.Joining(seated)))
                        break;
                    if (nav.y != 0)
                        pauseChoice = (pauseChoice - nav.y + PauseItems.Length) % PauseItems.Length;
                    // B/Circle leaves the pause like CONTINUAR. Esc and Start toggle it in the director.
                    if (MenuInput.Back(escape: false))
                    {
                        pauseChoice = 0;
                        director.TogglePause();
                    }
                    else if (MenuInput.Confirm(start: false))
                        ActivatePause();
                    break;
                }
            }
        }

        private void BeginFight()
        {
            if (director.SetupProblem != null)
                return;
            director.Confirm();
            director.Transition(director.StartMatch);
        }

        private void ActivateTitle(Gamepad pad = null)
        {
            if (titleChoice == 0) director.OpenSetupWith(pad);
            else if (titleChoice == 1) director.OpenNetwork();
            else if (titleChoice == 2) director.OpenControls();
            else director.Quit();
        }

        private void ActivatePause()
        {
            int choice = pauseChoice;
            pauseChoice = 0;
            switch (choice)
            {
                case 0: director.TogglePause(); break;
                case 1: director.RestartRound(); break;
                case 2:
                    director.ToggleMusic();
                    pauseChoice = 2;
                    break;
                case 3:
                    director.ToggleFullscreen();
                    pauseChoice = 3;
                    break;
                case 4: director.Transition(director.ToMenu); break;
                default: director.Quit(); break;
            }
        }

        private void ActivateResult()
        {
            director.Confirm();
            if (resultChoice == 0)
                director.Transition(director.StartMatch);
            else
                director.Transition(director.ToMenu);
        }

        // ---------- Construction ----------
        private void Build(Camera captureCamera)
        {
            font = Font.CreateDynamicFontFromOSFont(new[] { "Arial Rounded MT Bold", "Avenir Next Heavy", "Avenir Next", "Helvetica Neue", "Arial" }, 64);
            if (!font)
                font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            rounded = RoundedSprite(64, 22);
            pill = RoundedSprite(32, 10);
            dot = RoundedSprite(32, 16);
            BuildGlyphSprites();

            var host = new GameObject("Interfaz");
            host.transform.SetParent(transform, false);
            canvas = host.AddComponent<Canvas>();
            if (captureCamera)
            {
                // Captures render the interface through the camera so it lands in the render texture.
                canvas.renderMode = RenderMode.ScreenSpaceCamera;
                canvas.worldCamera = captureCamera;
                canvas.planeDistance = .5f;
            }
            else
                canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 10;
            var scaler = host.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920, 1080);
            scaler.matchWidthOrHeight = 1;
            host.AddComponent<GraphicRaycaster>();
            root = (RectTransform)host.transform;
            if (!FindFirstObjectByType<EventSystem>())
            {
                var events = new GameObject("Eventos");
                events.transform.SetParent(transform, false);
                events.AddComponent<EventSystem>();
                events.AddComponent<InputSystemUIInputModule>();
            }

            BuildTitle();
            BuildSetup();
            BuildControls();
            BuildMatch();
            BuildNetwork();
            BuildNetworkExtras();
            fade = Stretch("Fundido", root).gameObject.AddComponent<Image>();
            fade.color = new Color(0, 0, 0, 0);
            fade.raycastTarget = false;
        }

        private static Sprite RoundedSprite(int size, int radius)
        {
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            var pixels = new Color[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float dx = Mathf.Max(0, Mathf.Max(radius - x - .5f, x + .5f - (size - radius)));
                    float dy = Mathf.Max(0, Mathf.Max(radius - y - .5f, y + .5f - (size - radius)));
                    float d = Mathf.Sqrt(dx * dx + dy * dy) - radius;
                    pixels[y * size + x] = new Color(1, 1, 1, Mathf.Clamp01(.5f - d));
                }
            texture.SetPixels(pixels);
            texture.Apply();
            float border = Mathf.Min(radius + 1, size / 2f - 1);
            return Sprite.Create(texture, new Rect(0, 0, size, size), new Vector2(.5f, .5f), 100, 0, SpriteMeshType.FullRect,
                new Vector4(border, border, border, border));
        }

        // Positions are in reference pixels from the anchor; y grows upward, so top anchors use negative y.
        private static RectTransform Node(string name, Transform parent, Vector2 anchor, Vector2 position, Vector2 size)
        {
            var node = new GameObject(name, typeof(RectTransform));
            var rect = (RectTransform)node.transform;
            rect.SetParent(parent, false);
            rect.anchorMin = rect.anchorMax = anchor;
            rect.pivot = new Vector2(.5f, .5f);
            rect.anchoredPosition = position;
            rect.sizeDelta = size;
            return rect;
        }

        private static RectTransform Stretch(string name, Transform parent)
        {
            var node = new GameObject(name, typeof(RectTransform));
            var rect = (RectTransform)node.transform;
            rect.SetParent(parent, false);
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = rect.offsetMax = Vector2.zero;
            return rect;
        }

        private Image Box(Transform parent, Vector2 anchor, Vector2 position, Vector2 size, Color color, Sprite sprite = null, string name = "Panel")
        {
            var image = Node(name, parent, anchor, position, size).gameObject.AddComponent<Image>();
            image.sprite = sprite ? sprite : rounded;
            image.type = Image.Type.Sliced;
            image.color = color;
            image.raycastTarget = false;
            return image;
        }

        private Text Label(Transform parent, Vector2 anchor, Vector2 position, Vector2 size, string text, int fontSize, Color color,
            TextAnchor alignment = TextAnchor.MiddleCenter, float outline = 2.5f)
        {
            var label = Node("Texto", parent, anchor, position, size).gameObject.AddComponent<Text>();
            label.font = font;
            label.fontSize = fontSize;
            label.text = text;
            label.color = color;
            label.alignment = alignment;
            label.horizontalOverflow = HorizontalWrapMode.Wrap;
            label.verticalOverflow = VerticalWrapMode.Overflow;
            label.raycastTarget = false;
            if (outline > 0)
            {
                var edge = label.gameObject.AddComponent<Outline>();
                edge.effectColor = Ink;
                edge.effectDistance = new Vector2(outline, -outline);
                var shadow = label.gameObject.AddComponent<Shadow>();
                shadow.effectColor = new Color(0, 0, 0, .35f);
                shadow.effectDistance = new Vector2(outline * .6f, -outline * 1.6f);
            }
            return label;
        }

        private (Image back, Text label) Button(Transform parent, Vector2 anchor, Vector2 position, Vector2 size, string text, int fontSize, Action onClick)
        {
            Image back = Box(parent, anchor, position, size, Panel, name: "Botón");
            back.raycastTarget = true;
            var button = back.gameObject.AddComponent<UnityEngine.UI.Button>();
            button.targetGraphic = back;
            button.transition = Selectable.Transition.None;
            button.navigation = new Navigation { mode = Navigation.Mode.None };
            button.onClick.AddListener(() => onClick());
            Text label = Label(back.transform, new Vector2(.5f, .5f), Vector2.zero, size, text, fontSize, TextColor);
            return (back, label);
        }

        private RawImage Face(Transform parent, Vector2 anchor, Vector2 position, float size, Color ring)
        {
            Image frame = Box(parent, anchor, position, new Vector2(size + 10, size + 10), ring, rounded, "Marco");
            var face = Node("Retrato", frame.transform, new Vector2(.5f, .5f), Vector2.zero, new Vector2(size, size)).gameObject.AddComponent<RawImage>();
            face.uvRect = FaceArea;
            face.raycastTarget = false;
            return face;
        }

        private void BuildTitle()
        {
            titleScreen = Stretch("Título", root).gameObject;
            Transform t = titleScreen.transform;
            Box(t, new Vector2(.5f, 1), new Vector2(0, -305), new Vector2(1240, 330), new Color(.05f, .03f, .1f, .38f));
            const string word = "GANGFIGHT";
            logo = new Text[word.Length];
            float[] widths = new float[word.Length];
            float total = 0;
            for (int i = 0; i < word.Length; i++)
            {
                Color color = Color.Lerp(Visuals.ColorFor(i % 4), Color.white, .12f);
                logo[i] = Label(t, new Vector2(.5f, 1), Vector2.zero, new Vector2(170, 190), word[i].ToString(), 150, color, TextAnchor.MiddleCenter, 7);
                widths[i] = logo[i].preferredWidth + 8;
                total += widths[i];
            }
            // Lay the letters out by their real widths so narrow letters do not leave gaps.
            float x = -total / 2;
            for (int i = 0; i < word.Length; i++)
            {
                logo[i].rectTransform.anchoredPosition = new Vector2(x + widths[i] / 2, -270);
                x += widths[i];
            }
            Label(t, new Vector2(.5f, 1), new Vector2(0, -400), new Vector2(1200, 60), "LUCHA LIBRE DE GOMITA", 40, Gold);
            titleButtons = new (Image, Text)[TitleItems.Length];
            for (int i = 0; i < TitleItems.Length; i++)
            {
                int index = i;
                titleButtons[i] = Button(t, new Vector2(.5f, 1), new Vector2(0, -600 - i * 98), new Vector2(400, 80), TitleItems[i], 38, () =>
                {
                    titleChoice = index;
                    ActivateTitle();
                });
            }
            titleHints = Hints(t, new Vector2(.5f, 0), new Vector2(0, 50), 24, Muted);
        }

        private void BuildSetup()
        {
            setupScreen = Stretch("Preparación", root).gameObject;
            Transform t = setupScreen.transform;
            Label(t, new Vector2(.5f, 1), new Vector2(0, -80), new Vector2(1600, 90), "PREPARA LA PELEA", 66, TextColor, TextAnchor.MiddleCenter, 4);

            stageCard = Box(t, new Vector2(.5f, 1), new Vector2(0, -225), new Vector2(1120, 170), Panel);
            stageMark = Box(stageCard.transform, new Vector2(0, .5f), new Vector2(6, 0), new Vector2(10, 150), Gold, pill);
            Label(stageCard.transform, new Vector2(0, 1), new Vector2(330, -32), new Vector2(580, 40), "ESCENARIO", 24, Gold, TextAnchor.MiddleLeft, 1.5f);
            stageName = Label(stageCard.transform, new Vector2(0, 1), new Vector2(480, -82), new Vector2(880, 66), "", 52, TextColor, TextAnchor.MiddleLeft, 3);
            stageBlurb = Label(stageCard.transform, new Vector2(0, 1), new Vector2(480, -132), new Vector2(880, 52), "", 22, Muted, TextAnchor.MiddleLeft, 1.2f);
            Button(stageCard.transform, new Vector2(1, .5f), new Vector2(-150, 0), new Vector2(70, 70), "<", 42, () => director.ChangeStage(-1));
            Button(stageCard.transform, new Vector2(1, .5f), new Vector2(-65, 0), new Vector2(70, 70), ">", 42, () => director.ChangeStage(1));

            seats = new SeatCard[4];
            seatHints = new HintBar[4];
            float cardWidth = 260, gap = 26;
            for (int i = 0; i < 4; i++)
            {
                int seat = i;
                float x = (i - 1.5f) * (cardWidth + gap);
                var card = new SeatCard();
                card.Back = Box(t, new Vector2(.5f, 1), new Vector2(x, -530), new Vector2(cardWidth, 380), Panel);
                Transform c = card.Back.transform;
                card.Bar = Box(c, new Vector2(.5f, 1), new Vector2(0, -6), new Vector2(cardWidth - 16, 10), Color.white, pill);
                card.Number = Label(c, new Vector2(0, 1), new Vector2(60, -42), new Vector2(100, 40), $"J{i + 1}", 32, TextColor, TextAnchor.MiddleLeft);
                card.Name = Label(c, new Vector2(1, 1), new Vector2(-88, -42), new Vector2(160, 40), "", 20, Color.white, TextAnchor.MiddleRight, 1.5f);
                card.Name.resizeTextForBestFit = true;
                card.Name.resizeTextMinSize = 14;
                card.Name.resizeTextMaxSize = 20;
                card.Face = Face(c, new Vector2(.5f, 1), new Vector2(0, -160), 160, Color.white);
                card.Frame = card.Face.transform.parent.GetComponent<Image>();
                // Clicking the portrait cycles the luchador.
                card.Frame.raycastTarget = true;
                var pick = card.Frame.gameObject.AddComponent<UnityEngine.UI.Button>();
                pick.transition = Selectable.Transition.None;
                pick.navigation = new Navigation { mode = Navigation.Mode.None };
                pick.onClick.AddListener(() => director.ChangeLook(seat));
                card.Kind = Label(c, new Vector2(.5f, 1), new Vector2(0, -282), new Vector2(cardWidth - 12, 44), "", 30, TextColor);
                // Long kinds such as EN RED · TECLADO IZQ. shrink to fit on one line.
                card.Kind.verticalOverflow = VerticalWrapMode.Truncate;
                card.Kind.resizeTextForBestFit = true;
                card.Kind.resizeTextMinSize = 16;
                card.Kind.resizeTextMaxSize = 30;
                seatHints[i] = Hints(c, new Vector2(.5f, 1), new Vector2(0, -318), 19, Muted);
                Button(c, new Vector2(0, 0), new Vector2(50, 30), new Vector2(60, 40), "<", 28, () => director.ChangeSeat(seat, -1));
                Button(c, new Vector2(1, 0), new Vector2(-50, 30), new Vector2(60, 40), ">", 28, () => director.ChangeSeat(seat, 1));
                card.Underline = Box(t, new Vector2(.5f, 1), new Vector2(x, -730), new Vector2(cardWidth + 8, 8), Gold, pill);
                seats[i] = card;
            }

            roundsCard = Box(t, new Vector2(.5f, 1), new Vector2(-290, -805), new Vector2(540, 90), Panel);
            Label(roundsCard.transform, new Vector2(0, .5f), new Vector2(190, 0), new Vector2(330, 60), "RONDAS PARA GANAR", 26, Gold, TextAnchor.MiddleLeft, 1.5f);
            roundsValue = Label(roundsCard.transform, new Vector2(1, .5f), new Vector2(-170, 0), new Vector2(80, 70), "3", 52, TextColor);
            Button(roundsCard.transform, new Vector2(1, .5f), new Vector2(-88, 0), new Vector2(44, 52), "-", 34, () => director.ChangeRounds(-1));
            Button(roundsCard.transform, new Vector2(1, .5f), new Vector2(-38, 0), new Vector2(44, 52), "+", 34, () => director.ChangeRounds(1));
            startButton = Button(t, new Vector2(.5f, 1), new Vector2(290, -805), new Vector2(540, 90), "¡A PELEAR!", 44, BeginFight);
            setupHints = Hints(t, new Vector2(.5f, 0), new Vector2(0, 50), 24, Muted);
        }

        private void BuildControls()
        {
            controlsScreen = Stretch("Controles", root).gameObject;
            Transform t = controlsScreen.transform;
            Label(t, new Vector2(.5f, 1), new Vector2(0, -80), new Vector2(1600, 90), "CONTROLES", 66, TextColor, TextAnchor.MiddleCenter, 4);
            string[] actions = { "Moverse", "Saltar", "Mano izquierda", "Mano derecha", "Alzar brazos · trepar", "Cabezazo", "Patada", "Girar (mantener)" };
            string[][] keyboards =
            {
                new[] { "TECLADO", "W A S D", "Espacio", "J", "L", "I", "K", ", (coma)", "E" },
                new[] { "TECLADO IZQ.", "W A S D", "Espacio", "Q", "E", "R", "F", "C", "X" },
                new[] { "TECLADO DER.", "Flechas", "Shift der.", "J", "L", "I", "K", ", (coma)", ". (punto)" }
            };
            // Both pads by position: the same thumb does the same thing on Xbox and PlayStation.
            string[] pad = { "{LeftStick} {Dpad}", "{South}", "{LeftTrigger}", "{RightTrigger}", "{North}", "{RightShoulder} {LeftShoulder}", "{West}", "{East}" };
            (string title, PadFamily family)[] pads = { ("XBOX", PadFamily.Xbox), ("PLAYSTATION", PadFamily.PlayStation) };
            Image table = Box(t, new Vector2(.5f, 1), new Vector2(0, -440), new Vector2(1760, 600), Panel);
            for (int row = 0; row < actions.Length; row++)
                Label(table.transform, new Vector2(0, 1), new Vector2(220, -130 - row * 60), new Vector2(360, 56), actions[row], 28, TextColor, TextAnchor.MiddleLeft, 1.5f);
            controlsHeaders = new Text[keyboards.Length + pads.Length];
            for (int c = 0; c < controlsHeaders.Length; c++)
            {
                float x = 545 + c * 252;
                bool isPad = c >= keyboards.Length;
                string header = isPad ? pads[c - keyboards.Length].title : keyboards[c][0];
                controlsHeaders[c] = Label(table.transform, new Vector2(0, 1), new Vector2(x, -55), new Vector2(240, 60), header, 24, Muted);
                for (int row = 0; row < actions.Length; row++)
                {
                    Image cell = Box(table.transform, new Vector2(0, 1), new Vector2(x, -130 - row * 60), new Vector2(228, 50), PanelSoft, pill);
                    if (!isPad)
                        Label(cell.transform, new Vector2(.5f, .5f), Vector2.zero, new Vector2(228, 50), keyboards[c][row + 1], 24, TextColor, TextAnchor.MiddleCenter, 1.2f);
                    else
                        SetHints(Hints(cell.transform, new Vector2(.5f, .5f), Vector2.zero, 26, TextColor), pad[row], pads[c - keyboards.Length].family);
                }
            }
            padsLine = Label(t, new Vector2(.5f, 1), new Vector2(0, -775), new Vector2(1600, 40), "", 24, Gold, TextAnchor.MiddleCenter, 1.4f);
            string[] tips =
            {
                "Toca una mano para golpear. Mantenla para agarrar a un rival, un objeto o el escenario.",
                "Agarra con las dos manos para levantar. Con los brazos arriba o girando, suelta para lanzar lejos.",
                "Si te avientan, mantén las manos para colgarte del borde: alza los brazos para trepar o salta para impulsarte.",
                "Los golpes acumulan aturdimiento. Al llenarse quedas KO unos segundos y te pueden sacar."
            };
            for (int i = 0; i < tips.Length; i++)
                Label(t, new Vector2(.5f, 1), new Vector2(0, -830 - i * 48), new Vector2(1600, 44), "•  " + tips[i], 24, i % 2 == 0 ? TextColor : Muted,
                    TextAnchor.MiddleLeft, 1.4f);
            controlsHints = Hints(t, new Vector2(.5f, 0), new Vector2(0, 40), 24, Muted);
        }

        private void BuildMatch()
        {
            matchScreen = Stretch("Partida", root).gameObject;
            Transform t = matchScreen.transform;
            stageLabel = Label(t, new Vector2(0, 1), new Vector2(330, -40), new Vector2(600, 40), "", 24, Muted, TextAnchor.MiddleLeft, 1.5f);
            roundLabel = Label(t, new Vector2(0, 1), new Vector2(330, -76), new Vector2(600, 44), "", 32, TextColor, TextAnchor.MiddleLeft, 2);
            matchHints = Hints(t, new Vector2(1, 0), new Vector2(-24, 36), 20, Muted, 1);
            tipHints = Hints(t, new Vector2(.5f, 1), new Vector2(0, -46), 26, Gold);
            tipHints.Group = tipHints.Rect.gameObject.AddComponent<CanvasGroup>();
            tags = new NameTag[4];
            for (int i = 0; i < 4; i++)
            {
                var tag = new NameTag();
                tag.Rect = Node("Etiqueta", t, new Vector2(.5f, .5f), Vector2.zero, new Vector2(92, 34));
                tag.Back = tag.Rect.gameObject.AddComponent<Image>();
                tag.Back.sprite = pill;
                tag.Back.type = Image.Type.Sliced;
                tag.Back.raycastTarget = false;
                tag.Arrow = Box(tag.Rect, new Vector2(.5f, 0), new Vector2(0, -6), new Vector2(14, 12), Color.white, dot, "Punta");
                tag.Label = Label(tag.Rect, new Vector2(.5f, .5f), Vector2.zero, new Vector2(92, 34), "", 21, Color.white, TextAnchor.MiddleCenter, 1.2f);
                tags[i] = tag;
            }
            bannerBack = Box(t, new Vector2(.5f, 1), new Vector2(0, -400), new Vector2(1440, 170), new Color(.05f, .03f, .1f, .55f));
            banner = Label(t, new Vector2(.5f, 1), new Vector2(0, -400), new Vector2(1800, 240), "", 92, TextColor, TextAnchor.MiddleCenter, 6);

            pauseLayer = Stretch("Pausa", t).gameObject;
            var dim = pauseLayer.AddComponent<Image>();
            dim.color = new Color(.03f, .02f, .06f, .6f);
            // Laid out to leave room above the player cards for the pad prompts and the disconnected-pad notice.
            Label(pauseLayer.transform, new Vector2(.5f, 1), new Vector2(0, -150), new Vector2(1200, 120), "PAUSA", 100, TextColor, TextAnchor.MiddleCenter, 5);
            pauseButtons = new (Image, Text)[PauseItems.Length];
            for (int i = 0; i < PauseItems.Length; i++)
            {
                int index = i;
                pauseButtons[i] = Button(pauseLayer.transform, new Vector2(.5f, 1), new Vector2(0, -280 - i * 80), new Vector2(460, 66), PauseItems[i], 30, () =>
                {
                    pauseChoice = index;
                    ActivatePause();
                });
            }
            pauseHints = Hints(pauseLayer.transform, new Vector2(.5f, 0), new Vector2(0, 182), 24, Muted);
            // Shown while a fighter's pad is disconnected.
            Image missing = Box(pauseLayer.transform, new Vector2(.5f, 1), new Vector2(0, -798), new Vector2(1180, 108), new Color(.32f, .06f, .14f, .92f));
            missingLayer = missing.gameObject;
            missingTitle = Label(missing.transform, new Vector2(.5f, 1), new Vector2(0, -31), new Vector2(1160, 44), "", 32, Pink, TextAnchor.MiddleCenter, 2);
            missingHints = Hints(missing.transform, new Vector2(.5f, 1), new Vector2(0, -76), 22, TextColor);
            missingLayer.SetActive(false);

            resultsLayer = Stretch("Resultados", t).gameObject;
            Box(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -485), new Vector2(1280, 680), new Color(.05f, .03f, .1f, .8f));
            Label(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -210), new Vector2(1200, 80), "¡CAMPEÓN!", 66, Gold, TextAnchor.MiddleCenter, 4);
            championFace = Face(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -375), 220, Gold);
            championName = Label(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -545), new Vector2(1200, 100), "", 82, TextColor, TextAnchor.MiddleCenter, 5);
            championName.resizeTextForBestFit = true;
            championName.resizeTextMinSize = 48;
            championName.resizeTextMaxSize = 82;
            scoreLine = Label(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -615), new Vector2(1240, 50), "", 30, TextColor, TextAnchor.MiddleCenter, 2);
            statsLine = Label(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(0, -668), new Vector2(1240, 70), "", 22, Muted, TextAnchor.MiddleCenter, 1.4f);
            resultButtons = new (Image, Text)[ResultItems.Length];
            for (int i = 0; i < ResultItems.Length; i++)
            {
                int index = i;
                resultButtons[i] = Button(resultsLayer.transform, new Vector2(.5f, 1), new Vector2(-250 + i * 500, -765), new Vector2(440, 76), ResultItems[i], 32, () =>
                {
                    resultChoice = index;
                    ActivateResult();
                });
            }
        }

        private void BuildCards(int count)
        {
            if (cards != null)
                foreach (PlayerCard card in cards)
                    Destroy(card.Rect.gameObject);
            builtCards = count;
            cards = new PlayerCard[count];
            float width = 330, gap = 22;
            for (int slot = 0; slot < count; slot++)
            {
                var card = new PlayerCard();
                float x = (slot - (count - 1) / 2f) * (width + gap);
                card.Back = Box(matchScreen.transform, new Vector2(.5f, 0), new Vector2(x, 89), new Vector2(width, 122), Panel);
                card.Rect = card.Back.rectTransform;
                card.Back.transform.SetSiblingIndex(0);
                Transform c = card.Back.transform;
                Color tint = director.ColorOf(slot);
                Box(c, new Vector2(0, .5f), new Vector2(5, 0), new Vector2(10, 106), tint, pill);
                card.Face = Face(c, new Vector2(0, .5f), new Vector2(67, 0), 82, tint);
                card.Name = Label(c, new Vector2(0, 1), new Vector2(222, -30), new Vector2(196, 40), "", 28, TextColor, TextAnchor.MiddleLeft, 2);
                // Long names like CEMPASÚCHIL shrink to fit instead of being cut.
                card.Name.resizeTextForBestFit = true;
                card.Name.resizeTextMinSize = 18;
                card.Name.resizeTextMaxSize = 28;
                card.Name.horizontalOverflow = HorizontalWrapMode.Wrap;
                card.Controller = Label(c, new Vector2(0, 1), new Vector2(222, -60), new Vector2(196, 30), "", 19, director.AccentOf(slot), TextAnchor.MiddleLeft, 1.2f);
                // Status badge sits on the card's top edge so it never covers the name.
                card.Badge = Box(c, new Vector2(1, 1), new Vector2(-72, 2), new Vector2(132, 34), new Color(.12f, .08f, .2f, .95f), pill, "Estado");
                card.Status = Label(card.Badge.transform, new Vector2(.5f, .5f), Vector2.zero, new Vector2(132, 34), "", 21, Gold, TextAnchor.MiddleCenter, 1.5f);
                Box(c, new Vector2(0, 0), new Vector2(217, 34), new Vector2(186, 12), new Color(1, 1, 1, .12f), pill, "Barra");
                card.Stagger = Box(c, new Vector2(0, 0), new Vector2(124, 34), new Vector2(0, 12), Gold, pill, "Aturdimiento");
                card.Stagger.rectTransform.pivot = new Vector2(0, .5f);
                card.Pips = new Image[9];
                for (int w = 0; w < card.Pips.Length; w++)
                    card.Pips[w] = Box(c, new Vector2(0, 0), new Vector2(132 + w * 24, 14), new Vector2(16, 16), Gold, dot, "Victoria");
                cards[slot] = card;
            }
        }

        // ---------- Refresh ----------
        private void LateUpdate()
        {
            if (director == null)
                return;
            MatchDirector.Phase phase = director.State;
            fade.color = new Color(.02f, .01f, .04f, director.Fade);
            fade.enabled = director.Fade > .001f;
            bool inMatch = !director.InMenu;
            Show(titleScreen, phase == MatchDirector.Phase.Title);
            Show(setupScreen, phase == MatchDirector.Phase.Setup);
            Show(controlsScreen, phase == MatchDirector.Phase.Controls);
            Show(networkScreen, phase == MatchDirector.Phase.Network);
            Show(matchScreen, inMatch);
            if (phase != MatchDirector.Phase.Network)
                director.TypingAddress = false;
            Scheme scheme = MenuInput.Scheme;
            if (phase == MatchDirector.Phase.Title)
            {
                RefreshTitle();
                SetHints(titleHints, TitleSpec(scheme), scheme.Family);
            }
            else if (phase == MatchDirector.Phase.Setup)
            {
                RefreshSetup(scheme);
                SetHints(setupHints, SetupSpec(scheme), scheme.Family);
            }
            else if (phase == MatchDirector.Phase.Controls)
                RefreshControls(scheme);
            else if (phase == MatchDirector.Phase.Network)
                RefreshNetwork();
            else if (inMatch)
                RefreshMatch(scheme);
        }

        private int padsShown = -1;

        private void RefreshControls(Scheme scheme)
        {
            SetHints(controlsHints, ControlsSpec(scheme), scheme.Family);
            // The column for the device in use stands out: the keyboard, or the pad family that was touched last.
            int active = !scheme.Pad ? 0 : scheme.Family == PadFamily.PlayStation ? 4 : scheme.Family == PadFamily.Nintendo ? -1 : 3;
            for (int c = 0; c < controlsHeaders.Length; c++)
                controlsHeaders[c].color = c == active ? Gold : c >= 3 ? TextColor : Muted;
            // Which pads the game sees, so a pad that does not show up here is a connection problem, not a game one.
            if (padsShown != Gamepad.all.Count)
            {
                padsShown = Gamepad.all.Count;
                string list = "";
                foreach (Gamepad pad in Gamepad.all)
                    list += (list.Length > 0 ? ", " : "") + Pads.NameOf(pad);
                padsLine.text = padsShown == 0 ? "Ningún mando conectado · conecta uno por USB o Bluetooth"
                    : $"Mandos conectados: {list}";
            }
        }

        private static void Show(GameObject target, bool visible)
        {
            if (target.activeSelf != visible)
                target.SetActive(visible);
        }

        private static Color Highlight(bool selected) =>
            selected ? Color.Lerp(Pink, Gold, (.5f + .5f * Mathf.Sin(Time.unscaledTime * 6)) * .35f) : Panel;

        private void RefreshTitle()
        {
            for (int i = 0; i < logo.Length; i++)
            {
                RectTransform rect = logo[i].rectTransform;
                rect.anchoredPosition = new Vector2(rect.anchoredPosition.x, -270 + Mathf.Sin(Time.unscaledTime * 3.2f + i * .55f) * 9);
                rect.localRotation = Quaternion.Euler(0, 0, Mathf.Sin(Time.unscaledTime * 2.1f + i) * 4);
            }
            for (int i = 0; i < titleButtons.Length; i++)
                titleButtons[i].back.color = Highlight(i == titleChoice);
        }

        private void RefreshSetup(Scheme scheme)
        {
            stageCard.color = setupRow == 0 ? new Color(.2f, .11f, .33f, .92f) : Panel;
            stageMark.enabled = setupRow == 0;
            stageName.text = Stage.TitleOf(director.StageId).ToUpperInvariant();
            stageBlurb.text = Stage.BlurbOf(director.StageId);
            for (int i = 0; i < 4; i++)
            {
                MatchDirector.Seat seat = director.Seats[i];
                SeatCard card = seats[i];
                bool selected = setupRow == i + 1;
                bool empty = seat.Kind == MatchDirector.SeatKind.Empty;
                Palette look = Palette.All[seat.Look];
                card.Back.color = selected ? Color.Lerp(Panel, look.Suit, .35f) : Panel;
                card.Bar.color = look.Suit;
                card.Frame.color = empty ? new Color(1, 1, 1, .12f) : look.Suit;
                card.Name.text = look.Name.ToUpperInvariant();
                float luminance = .2126f * look.Suit.r + .7152f * look.Suit.g + .0722f * look.Suit.b;
                card.Name.color = empty ? Muted : luminance < .28f ? look.Trim : look.Suit;
                card.Underline.enabled = selected;
                card.Face.texture = FighterLook.Masks(seat.Look)[(int)(empty ? Expression.Blink : selected ? Expression.Happy : Expression.Normal)];
                card.Face.color = empty ? new Color(1, 1, 1, .3f) : Color.white;
                card.Number.color = empty ? Muted : TextColor;
                card.Kind.text = KindText(seat);
                bool padGone = seat.Kind == MatchDirector.SeatKind.Gamepad && (seat.Device == null || !seat.Device.added);
                card.Kind.color = empty ? Muted : padGone ? Pink : TextColor;
                string spec = SeatSpec(seat, selected, scheme) ?? seat.Kind switch
                {
                    // With two people on one keyboard a full-keyboard seat plays with the half left to it.
                    MatchDirector.SeatKind.Keyboard => director.LayoutOf(i) switch
                    {
                        KeyboardLayout.Left => "WASD · Q E R F C X · Espacio",
                        KeyboardLayout.Right => "Flechas · J L I K , . · Shift",
                        _ => "WASD · J L I K , E · Espacio"
                    },
                    MatchDirector.SeatKind.KeyboardLeft => "WASD · Q E R F C X · Espacio",
                    MatchDirector.SeatKind.KeyboardRight => "Flechas · J L I K , . · Shift",
                    MatchDirector.SeatKind.Remote => RemoteHint(seat),
                    MatchDirector.SeatKind.Cpu when seat.Role != null && seat.Role.StartsWith("model:") => seat.Role == FighterAgent.LstmRole ? "Red recurrente de validación" : "Red densa del equipo",
                    MatchDirector.SeatKind.Cpu when MatchDirector.MiniZeroName(seat.Role) != null => "Duelo 1 vs 1 en la plataforma",
                    MatchDirector.SeatKind.Cpu when MatchDirector.GeneticHint(seat.Role) is { } genetic => genetic,
                    MatchDirector.SeatKind.Cpu => "Controlado por la máquina",
                    _ => "Nadie en este lugar"
                };
                SetHints(seatHints[i], spec, scheme.Family);
            }
            roundsCard.color = setupRow == 5 ? new Color(.2f, .11f, .33f, .92f) : Panel;
            roundsValue.text = director.RoundsToWin.ToString();
            startButton.label.text = director.SetupProblem ?? "¡A PELEAR!";
            startButton.back.color = Highlight(setupRow == 6);
            RefreshSetupNetwork();
        }

        private void RefreshMatch(Scheme scheme)
        {
            Arena arena = director.Arena;
            if (arena == null)
                return;
            if (textArena != arena)
            {
                // A new arena may have a different cast: rebuild the cards in its colors.
                BuildCards(arena.Count);
                textArena = arena;
                stageLabel.text = Stage.TitleOf(director.StageId).ToUpperInvariant();
                for (int slot = 0; slot < arena.Count; slot++)
                {
                    names[slot] = director.NameOf(slot).ToUpperInvariant();
                    controllers[slot] = director.ControllerOf(slot);
                    tagTexts[slot] = controllers[slot].StartsWith("CPU", StringComparison.Ordinal) ? "CPU" : controllers[slot].Split(' ')[0];
                    padless[slot] = $"{tagTexts[slot]} · SIN MANDO";
                    cardPads[slot] = director.PadOfSlot(slot);
                    koTenths[slot] = -1;
                }
            }
            if (textRound != director.MatchRound)
            {
                textRound = director.MatchRound;
                roundLabel.text = $"RONDA {director.MatchRound}";
            }
            bool showHint = !director.Paused && director.State != MatchDirector.Phase.Results;
            Show(matchHints.Rect.gameObject, showHint);
            if (showHint)
                SetHints(matchHints, MatchSpec(scheme, director.Mirroring), scheme.Family);
            // A rotating tip during the first round of a match, with the buttons of the first human player.
            bool showTip = director.MatchRound == 1 && director.State == MatchDirector.Phase.Fight && director.Timer > 1 && director.Timer < 26 &&
                !director.Paused;
            Show(tipHints.Rect.gameObject, showTip);
            if (showTip)
            {
                int index = Mathf.FloorToInt((director.Timer - 1) / 5) % TipCount;
                float phase = Mathf.Repeat(director.Timer - 1, 5);
                Scheme tipScheme = director.TipScheme;
                SetHints(tipHints, TipSpec(index, tipScheme), tipScheme.Family);
                tipHints.Group.alpha = Mathf.Clamp01(Mathf.Min(phase * 3, (5 - phase) * 3));
            }

            for (int slot = 0; slot < arena.Count; slot++)
            {
                Fighter fighter = arena.Get(slot);
                PlayerCard card = cards[slot];
                bool out_ = fighter.Eliminated;
                card.Back.color = out_ ? new Color(.05f, .04f, .08f, .55f) : Panel;
                Expression face = out_ ? Expression.Blink : fighter.KoTime > 0 ? Expression.Knockout :
                    fighter.HitFlashTime > .25f ? Expression.Hurt : arena.Finished && arena.Winner == slot ? Expression.Happy : Expression.Normal;
                card.Face.texture = FighterLook.Masks(arena.PaletteOf(slot))[(int)face];
                card.Face.color = out_ ? new Color(1, 1, 1, .45f) : Color.white;
                card.Name.text = names[slot];
                card.Name.color = out_ ? Muted : TextColor;
                Gamepad pad = director.PadOfSlot(slot);
                if (pad != cardPads[slot])
                {
                    // Another pad took over this fighter: relabel the card with its name.
                    cardPads[slot] = pad;
                    controllers[slot] = director.ControllerOf(slot);
                }
                bool noPad = director.PadMissing(slot);
                card.Controller.text = noPad ? padless[slot] : controllers[slot];
                card.Controller.color = noPad ? Pink : director.AccentOf(slot);
                bool won = arena.Finished && arena.Winner == slot;
                string status;
                if (won) status = "¡GANÓ!";
                else if (out_) status = "FUERA";
                else if (fighter.KoTime > 0)
                {
                    int tenths = Mathf.CeilToInt(fighter.KoTime * 10);
                    status = tenths == koTenths[slot] ? card.Status.text : $"KO {tenths / 10f:F1}";
                    koTenths[slot] = tenths;
                }
                else status = fighter.Hanging ? "¡COLGADO!" : "";
                card.Status.text = status;
                card.Status.color = out_ && !won ? Muted : Gold;
                card.Badge.enabled = card.Status.text.Length > 0;
                float fill = out_ ? 0 : fighter.KoTime > 0 ? 1 : fighter.Stagger;
                card.Stagger.rectTransform.sizeDelta = new Vector2(186 * fill, 12);
                card.Stagger.enabled = fill > .02f;
                card.Stagger.color = fighter.KoTime > 0 ? Gold : Color.Lerp(director.ColorOf(slot), Pink, fill);
                int wins = director.Scores.Length > slot ? director.Scores[slot] : 0;
                for (int w = 0; w < card.Pips.Length; w++)
                {
                    card.Pips[w].enabled = w < director.RoundsToWin;
                    card.Pips[w].color = w < wins ? Gold : new Color(1, 1, 1, .18f);
                }
            }
            NameTags(arena);
            Banner();
            Show(pauseLayer, director.Paused);
            if (director.Paused)
            {
                pauseButtons[2].label.text = director.MusicOn ? "MÚSICA: SÍ" : "MÚSICA: NO";
                pauseButtons[3].label.text = UnityEngine.Screen.fullScreen ? "VENTANA" : "PANTALLA COMPLETA";
                for (int i = 0; i < pauseButtons.Length; i++)
                    pauseButtons[i].back.color = Highlight(i == pauseChoice);
                SetHints(pauseHints, PauseSpec(scheme), scheme.Family);
                RefreshMissingPads(scheme);
            }
            Show(resultsLayer, director.State == MatchDirector.Phase.Results);
            if (director.State == MatchDirector.Phase.Results)
                RefreshResults(arena);
            RefreshMatchNetwork();
        }

        private void NameTags(Arena arena)
        {
            Camera view = director.View;
            for (int slot = 0; slot < tags.Length; slot++)
            {
                NameTag tag = tags[slot];
                bool visible = view && slot < arena.Count && !arena.Get(slot).Eliminated && director.State != MatchDirector.Phase.Results &&
                    !director.Paused;
                if (visible)
                {
                    Vector3 point = view.WorldToScreenPoint(arena.Get(slot).BodyAt(1).position + Vector3.up * .68f);
                    visible = point.z > 0 && RectTransformUtility.ScreenPointToLocalPointInRectangle(root, point,
                        canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : view, out Vector2 local);
                    if (visible)
                    {
                        RectTransformUtility.ScreenPointToLocalPointInRectangle(root, point,
                            canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : view, out local);
                        tag.Rect.anchoredPosition = local + new Vector2(0, 22);
                    }
                }
                if (tag.Rect.gameObject.activeSelf != visible)
                    tag.Rect.gameObject.SetActive(visible);
                if (!visible)
                    continue;
                tag.Label.text = tagTexts[slot];
                Color tint = director.ColorOf(slot);
                var dark = new Color(tint.r * .6f, tint.g * .6f, tint.b * .6f, .88f);
                tag.Back.color = dark;
                tag.Arrow.color = dark;
            }
        }

        private void Banner()
        {
            string text = "";
            Color color = TextColor;
            float scale = 1, alpha = 1;
            bool back = false;
            switch (director.State)
            {
                case MatchDirector.Phase.Countdown:
                {
                    int number = Mathf.Clamp(3 - Mathf.FloorToInt(director.Timer / .8f), 1, 3);
                    float local = Mathf.Repeat(director.Timer, .8f) / .8f;
                    scale = 1.7f + (1 - local) * .6f;
                    text = number.ToString();
                    color = Visuals.ColorFor(3 - number);
                    break;
                }
                case MatchDirector.Phase.Fight when director.Timer >= MatchDirector.SuddenDeathAt && director.Timer < MatchDirector.SuddenDeathAt + 2.2f:
                {
                    float t = (director.Timer - MatchDirector.SuddenDeathAt) / 2.2f;
                    scale = 1.1f + (1 - t) * .2f;
                    alpha = 1 - Mathf.Pow(t, 4);
                    text = "¡MUERTE SÚBITA!";
                    color = Pink;
                    back = true;
                    break;
                }
                case MatchDirector.Phase.Fight when director.Timer < .9f:
                {
                    float t = director.Timer / .9f;
                    scale = 1.6f + (1 - t) * .5f;
                    alpha = 1 - Mathf.Pow(t, 3);
                    text = "¡PELEA!";
                    color = Gold;
                    break;
                }
                case MatchDirector.Phase.RoundOver:
                {
                    int winner = director.RoundWinner;
                    text = winner < 0 ? "¡EMPATE!" : $"¡{director.NameOf(winner).ToUpperInvariant()} GANA LA RONDA!";
                    color = winner < 0 ? TextColor : Color.Lerp(director.AccentOf(winner), Color.white, .15f);
                    alpha = Mathf.Clamp01(director.Timer / .3f);
                    back = true;
                    break;
                }
            }
            banner.text = text;
            banner.color = new Color(color.r, color.g, color.b, alpha);
            banner.rectTransform.localScale = Vector3.one * scale;
            bannerBack.enabled = back && text.Length > 0;
            bannerBack.color = new Color(.05f, .03f, .1f, .55f * alpha);
        }

        private void RefreshResults(Arena arena)
        {
            int champion = director.Champion;
            if (champion >= 0)
            {
                championFace.texture = FighterLook.Masks(arena.PaletteOf(champion))[(int)Expression.Happy];
                championName.text = director.NameOf(champion).ToUpperInvariant();
                championName.color = Color.Lerp(director.AccentOf(champion), Color.white, .1f);
            }
            string score = "";
            for (int slot = 0; slot < arena.Count; slot++)
                score += (slot > 0 ? "   ·   " : "") + $"{director.NameOf(slot)} {director.Scores[slot]}";
            scoreLine.text = score;
            string knockouts = "KO dados: ", ejections = "Rivales sacados: ";
            for (int slot = 0; slot < arena.Count; slot++)
            {
                string separator = slot > 0 ? "  ·  " : "";
                knockouts += $"{separator}{director.NameOf(slot)} {director.Knockouts[slot]}";
                ejections += $"{separator}{director.NameOf(slot)} {director.Ejections[slot]}";
            }
            statsLine.text = knockouts + "\n" + ejections;
            for (int i = 0; i < resultButtons.Length; i++)
                resultButtons[i].back.color = Highlight(i == resultChoice);
        }
    }
}
