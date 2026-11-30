using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace GangFight
{
    // Material factory and mesh placement for the procedural scene. Everything is skipped without a
    // graphics device, so training and headless tests never build visuals.
    internal static class Visuals
    {
        static readonly Color[] Suits = { Hex("E8452C"), Hex("13B5B8"), Hex("F6B93B"), Hex("9B6CF2") };
        private static readonly bool device = SystemInfo.graphicsDeviceType != GraphicsDeviceType.Null;
        // Tools that rebuild arenas in hidden physics scenes switch the visuals off.
        internal static bool Suppressed;
        public static bool Enabled => !Suppressed && device;
        private static Material lit, emissive, transparent, unlit, particleAdditive, particleAlpha;
        private static readonly Dictionary<string, Material> shared = new();
        private static Material ink;
        public static Material Ink => ink ? ink : ink = Paint(new Color(.042f, .055f, .092f), .2f);
        public static Color ColorFor(int slot) => Suits[slot % Suits.Length];

        private static Material Template(ref Material field, string name)
        {
            if (!field)
                field = Resources.Load<Material>("Materials/" + name);
            return field;
        }

        private static Material Shared(string key, System.Func<Material> build)
        {
            if (shared.TryGetValue(key, out Material material) && material)
                return material;
            material = build();
            material.name = key;
            shared[key] = material;
            return material;
        }

        public static Material Paint(Color color) => Paint(color, .32f);

        public static Material Paint(Color color, float smoothness, float metallic = 0, bool unique = false)
        {
            if (!Enabled)
                return null;
            Material Build()
            {
                var material = new Material(Template(ref lit, "Lit"));
                material.SetColor("_BaseColor", color);
                material.SetFloat("_Smoothness", smoothness);
                material.SetFloat("_Metallic", metallic);
                return material;
            }
            return unique ? Build() : Shared($"lit-{color}-{smoothness:F2}-{metallic:F2}", Build);
        }

        public static Material Textured(Texture texture, Color tint, float smoothness = .3f, float metallic = 0,
            Vector2? tiling = null, Texture emission = null, Color? emissionColor = null, bool unique = false)
        {
            if (!Enabled)
                return null;
            Vector2 scale = tiling ?? Vector2.one;
            Material Build()
            {
                var material = new Material(emission != null ? Template(ref emissive, "LitEmissive") : Template(ref lit, "Lit"));
                material.SetTexture("_BaseMap", texture);
                material.SetTextureScale("_BaseMap", scale);
                material.SetColor("_BaseColor", tint);
                material.SetFloat("_Smoothness", smoothness);
                material.SetFloat("_Metallic", metallic);
                if (emission != null)
                {
                    material.SetTexture("_EmissionMap", emission);
                    material.SetColor("_EmissionColor", emissionColor ?? Color.white);
                }
                else if (material.HasProperty("_EmissionColor"))
                    material.SetColor("_EmissionColor", Color.black);
                return material;
            }
            return unique ? Build() : Shared($"tex-{texture.GetInstanceID()}-{tint}-{smoothness:F2}-{metallic:F2}-{scale}-" +
                $"{(emission ? emission.GetInstanceID() : 0)}-{emissionColor}", Build);
        }

        private static Material gummy, gummyMapped;

        // Gummy candy (GangFight/Gummy) for the luchadores: physically based lighting plus light scattered through
        // the jelly. scatter tints that inner light; translucency is the glow when lit from behind, wrap how far
        // light reaches past the terminator, rim the fresnel sheen and inner the ambient glow from inside. With a
        // map, smoothness comes from its alpha and normals add relief. Each call makes a new material, so a
        // fighter can flash on its own. sparkle adds a tight wet glint where the surface is glossy.
        public static Material Gummy(Color color, float smoothness, Color scatter, float translucency = .8f, float wrap = .5f,
            float rim = .35f, float inner = .15f, Texture map = null, Texture normals = null, float sparkle = .8f)
        {
            if (!Enabled)
                return null;
            bool mapped = map || normals;
            var material = new Material(mapped ? Template(ref gummyMapped, "GummyMapped") : Template(ref gummy, "Gummy"));
            material.SetColor("_BaseColor", color);
            if (map)
                material.SetTexture("_BaseMap", map);
            if (normals)
                material.SetTexture("_BumpMap", normals);
            material.SetFloat("_Smoothness", smoothness);
            material.SetColor("_Scatter", scatter);
            material.SetFloat("_Translucency", translucency);
            material.SetFloat("_Wrap", wrap);
            material.SetFloat("_Rim", rim);
            material.SetFloat("_Inner", inner);
            material.SetFloat("_Sparkle", sparkle);
            material.SetColor("_EmissionColor", Color.black);
            return material;
        }

        // Emissive surface: HDR intensity above 1 blooms.
        public static Material Glow(Color color, float intensity = 2.5f, Color? surface = null, bool unique = false)
        {
            if (!Enabled)
                return null;
            Material Build()
            {
                var material = new Material(Template(ref emissive, "LitEmissive"));
                material.SetColor("_BaseColor", surface ?? Color.Lerp(color, Color.black, .4f));
                material.SetColor("_EmissionColor", color * intensity);
                material.SetTexture("_EmissionMap", Texture2D.whiteTexture);
                return material;
            }
            return unique ? Build() : Shared($"glow-{color}-{intensity:F2}-{surface}", Build);
        }

        public static Material Glass(Color color, float smoothness = .9f)
        {
            if (!Enabled)
                return null;
            return Shared($"glass-{color}-{smoothness:F2}", () =>
            {
                var material = new Material(Template(ref transparent, "LitTransparent"));
                material.SetColor("_BaseColor", color);
                material.SetFloat("_Smoothness", smoothness);
                return material;
            });
        }

        public static Material Flat(Color color, Texture texture = null)
        {
            if (!Enabled)
                return null;
            return Shared($"flat-{color}-{(texture ? texture.GetInstanceID() : 0)}", () =>
            {
                var material = new Material(Template(ref unlit, "Unlit"));
                material.SetColor("_BaseColor", color);
                if (texture)
                    material.SetTexture("_BaseMap", texture);
                return material;
            });
        }

        public static Material Particles(Texture texture, bool additive, Color? tint = null)
        {
            if (!Enabled)
                return null;
            return Shared($"particles-{texture.GetInstanceID()}-{additive}-{tint}", () =>
            {
                var material = new Material(additive ? Template(ref particleAdditive, "ParticleAdditive")
                    : Template(ref particleAlpha, "ParticleAlpha"));
                material.SetTexture("_BaseMap", texture);
                material.SetColor("_BaseColor", tint ?? Color.white);
                return material;
            });
        }

        public static Material Custom(string shaderName, string key = null)
        {
            if (!Enabled)
                return null;
            Shader shader = Resources.Load<Shader>("Shaders/" + shaderName);
            return key == null ? new Material(shader) : Shared($"custom-{shaderName}-{key}", () => new Material(shader));
        }

        // Layers for presentation: scenery is what the reflection probe sees; water stays out of mirrors.
        public const int SceneryLayer = 9, WaterLayer = 4, InterfaceLayer = 5;
        private static readonly Dictionary<string, Material> templates = new();

        private static Material TemplateNamed(string name)
        {
            if (!templates.TryGetValue(name, out Material template) || !template)
                templates[name] = template = Resources.Load<Material>("Materials/" + name);
            return template;
        }

        // A procedural PBR surface: tiling counts repeats of the texture across the mesh UVs.
        public static Material Surface(Surface surface, Vector2? tiling = null, Color? tint = null, float smoothness = 1,
            float bump = 1, Color? glow = null, bool unique = false)
        {
            if (!Enabled)
                return null;
            Vector2 scale = tiling ?? Vector2.one;
            Color color = (tint ?? Color.white) * surface.Tint;
            color.a = 1;
            Material Build()
            {
                string name = surface.Metal ? "LitSurfaceMetal" : surface.Glows ? "LitSurfaceEmissive" : "LitSurface";
                var material = new Material(TemplateNamed(name));
                material.SetTexture("_BaseMap", surface.Albedo);
                material.SetTextureScale("_BaseMap", scale);
                material.SetColor("_BaseColor", color);
                material.SetTexture("_BumpMap", surface.Normal);
                material.SetFloat("_BumpScale", bump);
                material.SetFloat("_Smoothness", smoothness);
                if (surface.Metal)
                {
                    material.SetTexture("_MetallicGlossMap", surface.Mask);
                    material.SetFloat("_Metallic", 1);
                }
                if (surface.Glows)
                {
                    material.SetTexture("_EmissionMap", surface.Emission);
                    material.SetColor("_EmissionColor", glow ?? Color.white);
                }
                return material;
            }
            return unique ? Build() : Shared($"surface-{surface.Albedo.GetInstanceID()}-{scale}-{color}-{smoothness:F2}-{bump:F2}-{glow}", Build);
        }

        // Alpha-tested, double-sided leaves.
        public static Material Foliage(Texture2D atlas, Color tint, float cutoff = .45f)
        {
            if (!Enabled)
                return null;
            return Shared($"foliage-{atlas.GetInstanceID()}-{tint}-{cutoff:F2}", () =>
            {
                var material = new Material(TemplateNamed("LitFoliage"));
                material.SetTexture("_BaseMap", atlas);
                material.SetColor("_BaseColor", tint);
                material.SetFloat("_Cutoff", cutoff);
                return material;
            });
        }

        // Flat colors for merged meshes whose UVs point at palette cells.
        public static Material Palette(Texture2D palette, float smoothness = .3f, Texture glow = null, float glowIntensity = 0)
        {
            if (!Enabled)
                return null;
            return Shared($"palette-{palette.GetInstanceID()}-{smoothness:F2}-{(glow ? glow.GetInstanceID() : 0)}-{glowIntensity:F2}", () =>
            {
                var material = new Material(glow ? Template(ref emissive, "LitEmissive") : Template(ref lit, "Lit"));
                material.SetTexture("_BaseMap", palette);
                material.SetColor("_BaseColor", Color.white);
                material.SetFloat("_Smoothness", smoothness);
                material.SetFloat("_Metallic", 0);
                if (glow)
                {
                    material.SetTexture("_EmissionMap", glow);
                    material.SetColor("_EmissionColor", Color.white * glowIntensity);
                }
                return material;
            });
        }

        // Legacy helper used by the training arena layout: primitive meshes without colliders.
        public static GameObject Part(string name, PrimitiveType shape, Transform parent,
            Vector3 localPosition, Vector3 localScale, Material paint)
        {
            GameObject part = Enabled ? GameObject.CreatePrimitive(shape) : new GameObject();
            part.name = name;
            part.transform.SetParent(parent, false);
            part.transform.localPosition = localPosition;
            part.transform.localScale = localScale;
            if (Enabled)
            {
                Collider collider = part.GetComponent<Collider>();
                collider.enabled = false;
                if (Application.isPlaying) Object.Destroy(collider);
                else Object.DestroyImmediate(collider);
                part.GetComponent<MeshRenderer>().sharedMaterial = paint;
            }
            return part;
        }

        public static MeshRenderer Mesh(string name, Mesh mesh, Transform parent, Vector3 localPosition,
            Quaternion localRotation, Vector3 localScale, Material material, bool shadows = true)
        {
            var part = new GameObject(name);
            part.transform.SetParent(parent, false);
            part.transform.SetLocalPositionAndRotation(localPosition, localRotation);
            part.transform.localScale = localScale;
            part.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = part.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = shadows ? ShadowCastingMode.On : ShadowCastingMode.Off;
            renderer.receiveShadows = true;
            return renderer;
        }

        public static MeshRenderer Mesh(string name, Mesh mesh, Transform parent, Vector3 localPosition,
            Vector3 localScale, Material material, bool shadows = true) =>
            Mesh(name, mesh, parent, localPosition, Quaternion.identity, localScale, material, shadows);

        // Rounded box with an optional matching box collider on the given layer.
        public static GameObject Block(string name, Transform parent, Vector3 center, Vector3 size, Material material,
            float radius = .06f, bool collider = true, int layer = Arena.FloorLayer, Quaternion? rotation = null)
        {
            var block = new GameObject(name);
            block.transform.SetParent(parent, false);
            block.transform.SetLocalPositionAndRotation(center, rotation ?? Quaternion.identity);
            if (collider)
            {
                block.layer = layer;
                block.AddComponent<BoxCollider>().size = size;
            }
            if (Enabled)
                Mesh("Malla", MeshKit.RoundedBox(size, radius), block.transform, Vector3.zero, Vector3.one, material);
            return block;
        }

        public static Color Hex(string hex)
        {
            ColorUtility.TryParseHtmlString(hex.StartsWith("#") ? hex : "#" + hex, out Color color);
            return color;
        }
    }
}
