using System;

namespace GangFight
{
    // Los prefijos model:, model5: y model6: seleccionan Policies/V4, V5 y V6.
    // Sin dependencias de Unity para que RunOptions los valide también en tests/Rules.csproj.
    internal static class ModelRoles
    {
        internal static bool IsModelRole(string role) =>
            role.StartsWith("model:", StringComparison.Ordinal) && role.Length > 6 || IsObjectModel(role) || IsClockModel(role);

        internal static bool IsClockModel(string role) =>
            role.StartsWith("model6:", StringComparison.Ordinal) && role.Length > 7;

        internal static bool IsObjectModel(string role) =>
            role.StartsWith("model5:", StringComparison.Ordinal) && role.Length > 7;
    }
}
