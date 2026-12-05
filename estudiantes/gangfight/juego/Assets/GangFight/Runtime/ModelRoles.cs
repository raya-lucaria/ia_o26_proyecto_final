using System;

namespace GangFight
{
    // Roles de las políticas entrenadas: "model:<nombre>" carga Policies/V4 y "model5:<nombre>", Policies/V5.
    // Sin dependencias de Unity para que RunOptions los valide también en tests/Rules.csproj.
    internal static class ModelRoles
    {
        internal static bool IsModelRole(string role) =>
            role.StartsWith("model:", StringComparison.Ordinal) && role.Length > 6 || IsObjectModel(role);

        internal static bool IsObjectModel(string role) =>
            role.StartsWith("model5:", StringComparison.Ordinal) && role.Length > 7;
    }
}
