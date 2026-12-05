using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace GangFight
{
    // A sign painter's block shadow: copies of a graphic stepped down and to the right in one flat color, drawn under
    // it. Put it after an Outline so the block includes the outline.
    internal sealed class Extrude : BaseMeshEffect
    {
        public Color Color = Color.black;
        public Vector2 Step = new(1.2f, -1.6f);
        public int Steps = 8;
        private static readonly List<UIVertex> source = new(), output = new();

        public override void ModifyMesh(VertexHelper mesh)
        {
            if (!IsActive() || Steps <= 0)
                return;
            source.Clear();
            mesh.GetUIVertexStream(source);
            output.Clear();
            for (int s = Steps; s >= 1; s--)
            {
                Vector3 offset = Step * s;
                for (int i = 0; i < source.Count; i++)
                {
                    UIVertex vertex = source[i];
                    vertex.position += offset;
                    Color32 tint = Color;
                    tint.a = (byte)(tint.a * vertex.color.a / 255);
                    vertex.color = tint;
                    output.Add(vertex);
                }
            }
            output.AddRange(source);
            mesh.Clear();
            mesh.AddUIVertexTriangleStream(output);
        }
    }
}
