using UnityEngine;

namespace GangFight
{
    internal readonly struct Palette
    {
        public readonly string Name;
        // Suit is the fighter's signature color (interface tiles and labels), Trim its second color, and Glow lights the
        // controller's light bar.
        public readonly Color Suit, Trim, Glow;
        public readonly Outfit Outfit;

        public Palette(string name, string suit, string trim, string glow, Outfit outfit)
        {
            Name = name;
            Suit = Visuals.Hex(suit);
            Trim = Visuals.Hex(trim);
            Glow = Visuals.Hex(glow);
            Outfit = outfit;
        }

        public static readonly Palette[] All =
        {
            new("Chile", "E8452C", "FFC93C", "FF4A2E", Outfits.All[0]),
            new("Marea", "13B5B8", "F1F3F8", "2EE6E0", Outfits.All[1]),
            new("Elote", "F6B93B", "3E9B4F", "FFC21A", Outfits.All[2]),
            new("Jacaranda", "9B6CF2", "FF7EB6", "B07CFF", Outfits.All[3]),
            new("Nopal", "2E9E4F", "F4F4F0", "47D964", Outfits.All[4]),
            new("Pitaya", "FF4F8B", "1EC8A5", "FF3D7A", Outfits.All[5]),
            new("Obsidiana", "3A3A4E", "C9CED8", "FF5A2C", Outfits.All[6]),
            new("Cempasúchil", "FF8C1A", "7A2E8E", "FF9A14", Outfits.All[7])
        };
    }

    // A fighter as chosen in the lobby: which luchador (outfit, name and interface colors), a recolor of the outfit's main
    // garment and a dough tone. Choice 0 keeps the original look.
    internal readonly struct Costume : System.IEquatable<Costume>
    {
        public const int Colors = 6, Skins = 6;
        public readonly int Fighter, Color, Skin;

        public Costume(int fighter, int color = 0, int skin = 0)
        {
            int count = Palette.All.Length;
            Fighter = (fighter % count + count) % count;
            Color = (color % Colors + Colors) % Colors;
            Skin = (skin % Skins + Skins) % Skins;
        }

        public Outfit Outfit => Palette.All[Fighter].Outfit;
        internal int Key => (Fighter * Colors + Color) * Skins + Skin;
        // Swatches for the lobby.
        public static UnityEngine.Color Swatch(int fighter, int color) => new Costume(fighter, color).Outfit.Swatch(new Costume(fighter, color).Color);
        public static UnityEngine.Color SkinSwatch(int fighter, int skin) => new Costume(fighter, 0, skin).Outfit.ToneSwatch(new Costume(fighter, 0, skin).Skin);
        internal System.Collections.Generic.Dictionary<Paint, Paint> Recolor() => Color == 0 && Skin == 0 ? null : Outfit.Recolor(Color, Skin);

        public bool Equals(Costume other) => Key == other.Key;
        public override bool Equals(object obj) => obj is Costume other && Equals(other);
        public override int GetHashCode() => Key;
    }

    // The visible fighter: a dough figure in its outfit (see DoughFigure) that follows the physical bodies through
    // Smoothing. This class reads the fighter's state: the face changes with the fight, hits flash and squash the dough,
    // the arms straighten while reaching or punching, and knocked-out fighters see stars.
    internal sealed class FighterLook
    {
        private readonly Arena arena;
        private readonly Fighter fighter;
        private readonly int slot;
        private readonly Costume costume;
        private readonly DoughFigure figure;
        private readonly Transform trunk, head, stars;
        private readonly Transform[] arms, legs;
        private float pop;
        private float blinkTimer, blinkLeft, flash, lastHitFlash, starsAngle, dustTimer, lastVertical;
        private bool wasGrounded = true;
        private Vector3 lastPosition;
        private readonly System.Random random;

        public Palette Palette { get; }
        public Texture Portrait => Portraits.Of(costume, Expression.Normal);

        // Renders the interface portraits a few per frame so the menus never hitch.
        public static System.Collections.IEnumerator Prewarm()
        {
            // Clothes are cut on worker threads from the start; the first match rarely has to wait for them.
            foreach (Palette palette in Palette.All)
                Wardrobe.Cut(palette.Outfit);
            return Portraits.Prewarm();
        }

        public FighterLook(Arena arena, Fighter fighter, int slot, Costume costume)
        {
            this.arena = arena;
            this.fighter = fighter;
            this.slot = slot;
            this.costume = costume;
            random = new System.Random(slot * 31 + 7);
            Palette = Palette.All[costume.Fighter];

            // Stable body order: trunk, head, left arm, left leg, right arm, right leg.
            Transform container = arena.VisualRoot;
            trunk = Smoothing.Follow(fighter.BodyAt(0), container, $"Cuerpo {slot + 1}");
            head = Smoothing.Follow(fighter.BodyAt(1), container, $"Cabeza {slot + 1}");
            arms = new[]
            {
                Smoothing.Follow(fighter.BodyAt(2), container, $"Brazo {slot + 1}.0"),
                Smoothing.Follow(fighter.BodyAt(4), container, $"Brazo {slot + 1}.1")
            };
            legs = new[]
            {
                Smoothing.Follow(fighter.BodyAt(3), container, $"Pierna {slot + 1}.0"),
                Smoothing.Follow(fighter.BodyAt(5), container, $"Pierna {slot + 1}.1")
            };
            figure = new DoughFigure(Palette.Outfit, DoughFigure.Rig.For(arena.Brawl), container, trunk, head, arms, legs, $"{slot + 1}",
                costume.Recolor());
            lastPosition = trunk.position;

            stars = new GameObject("Estrellas KO").transform;
            stars.SetParent(head, false);
            Material starGlow = Visuals.Glow(Visuals.Hex("FFE066"), 3.2f);
            for (int i = 0; i < 3; i++)
            {
                float angle = i * Mathf.PI * 2 / 3;
                Visuals.Mesh("Estrella", MeshKit.Star(5, .45f, .35f), stars, new Vector3(Mathf.Sin(angle) * .34f, 0, Mathf.Cos(angle) * .34f),
                    Quaternion.identity, Vector3.one * .075f, starGlow, false);
            }
            stars.gameObject.SetActive(false);
            blinkTimer = 1.5f + (float)random.NextDouble() * 2.5f;
        }

        // Takes the figure off, to put another costume on the same fighter.
        public void Remove()
        {
            figure.Destroy();
            Object.Destroy(trunk.gameObject);
            Object.Destroy(head.gameObject);
            for (int side = 0; side < 2; side++)
            {
                Object.Destroy(arms[side].gameObject);
                Object.Destroy(legs[side].gameObject);
            }
        }

        // A springy hop in place: something about this fighter just changed.
        public void Pop() => pop = 1.1f;

        public void Update(float dt)
        {
            // Smoothing hides the bodies' visuals while the fighter is out; the limbs between them go with them.
            figure.SetVisible(trunk.gameObject.activeSelf);
            if (fighter.Eliminated)
                return;
            // A round reset teleports the bodies: the springs must not wobble across the arena.
            Vector3 position = trunk.position;
            if ((position - lastPosition).sqrMagnitude > 2.25f)
                figure.Settle();
            lastPosition = position;

            blinkTimer -= dt;
            if (blinkTimer <= 0)
            {
                blinkLeft = .11f;
                blinkTimer = 1.8f + (float)random.NextDouble() * 3.2f;
            }
            blinkLeft = Mathf.Max(0, blinkLeft - dt);

            Expression expression;
            if (fighter.KoTime > 0)
                expression = Expression.Knockout;
            else if (arena.Finished && arena.Winner == slot)
                expression = Expression.Happy;
            else if (fighter.HitFlashTime > .28f)
                expression = Expression.Hurt;
            else if (fighter.Hanging || fighter.Stagger > .7f)
                expression = Expression.Scared;
            else if (fighter.Attacking || fighter.Gripping)
                expression = Expression.Angry;
            else
                expression = blinkLeft > 0 ? Expression.Blink : Expression.Normal;
            figure.SetExpression(expression);

            // Hits flash the dough white and squash it; hard landings squash it, jumps stretch it.
            float squash = pop;
            pop = 0;
            if (fighter.HitFlashTime > lastHitFlash + .01f)
            {
                flash = .11f;
                squash += .8f;
            }
            lastHitFlash = fighter.HitFlashTime;
            flash = Mathf.Max(0, flash - dt);
            figure.SetFlash(flash / .11f * .24f);
            bool grounded = fighter.Grounded;
            float vertical = fighter.Velocity.y;
            if (grounded && !wasGrounded && lastVertical < -2.5f)
                squash += Mathf.Min(1, -lastVertical * .12f);
            if (!grounded && wasGrounded && vertical > 2.5f)
                squash -= .6f;
            wasGrounded = grounded;
            lastVertical = vertical;

            figure.Animate(dt, new DoughFigure.Stance
            {
                Grounded = grounded,
                Limp = fighter.KoTime > 0,
                ExtendLeft = Extended(0),
                ExtendRight = Extended(1),
                FistLeft = fighter.Reaching(0) || fighter.LeftGrip,
                FistRight = fighter.Reaching(1) || fighter.RightGrip,
                Squash = squash
            });

            bool dazed = fighter.KoTime > 0;
            if (stars.gameObject.activeSelf != dazed)
                stars.gameObject.SetActive(dazed);
            if (dazed)
            {
                starsAngle += dt * 260;
                stars.rotation = Quaternion.Euler(0, starsAngle, 0);
                stars.position = head.position + Vector3.up * .62f;
                for (int i = 0; i < stars.childCount; i++)
                    stars.GetChild(i).localRotation = Quaternion.Euler(0, -starsAngle * 2, 0);
            }

            // Dust kicks up behind running feet.
            Vector3 planar = Vector3.ProjectOnPlane(fighter.Velocity, Vector3.up);
            dustTimer -= dt;
            if (grounded && planar.magnitude > 3.6f && dustTimer <= 0 && Effects.Current != null)
            {
                dustTimer = .16f;
                Effects.Current.Dust(fighter.Position + Vector3.down * .72f - planar.normalized * .2f, .05f);
            }
        }

        // Hands reach all the way out while holding, reaching, punching or hanging.
        private bool Extended(int side) => fighter.Reaching(side) || fighter.Punching(side) || fighter.Hanging ||
            (side == 0 ? fighter.LeftGrip : fighter.RightGrip);
    }
}
