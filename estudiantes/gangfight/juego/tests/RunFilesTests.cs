using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using GangFight.Genetic;

internal static partial class GeneticTests
{
    private static void RunFilesTests()
    {
        RewriteCsvDropsTruncatedAndLaterRows();
        AppendRetriesWhileLocked();
        SaveWritesCsvBeforeState();
        SnapshotEveryHundredGenerations();
    }

    // S45: el mejor se guarda aparte cada 100 generaciones completas para medir sobreajuste al final.
    private static void SnapshotEveryHundredGenerations()
    {
        Check(RunFiles.SnapshotName(100, 100) == "best_g0100.json", "Snapshot at 100");
        Check(RunFiles.SnapshotName(1000, 100) == "best_g1000.json", "Snapshot at 1000");
        Check(RunFiles.SnapshotName(99, 100) == null && RunFiles.SnapshotName(0, 100) == null, "No snapshot between hundreds");
        Check(RunFiles.SnapshotName(100, 0) == null, "Snapshots off");
    }

    private static string TempFolder()
    {
        string folder = Path.Combine(Path.GetTempPath(), "gangfight-tests-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(folder);
        return folder;
    }

    private const string Header = "generation,phase,best";

    // Final review #1: una fila truncada por un corte no debe sobrevivir a la reanudación.
    private static void RewriteCsvDropsTruncatedAndLaterRows()
    {
        string folder = TempFolder();
        string csv = Path.Combine(folder, "generations.csv");
        File.WriteAllText(csv, $"{Header}\n0,1,0.5\n1,1\n2,1,0.7\n3,1,0.8\n4,2,");
        RunFiles.RewriteCsv(csv, Header, 3);
        string[] lines = File.ReadAllLines(csv);
        Check(lines.SequenceEqual(new[] { Header, "0,1,0.5", "2,1,0.7" }), "Keeps complete rows below the resumed generation");
        Directory.Delete(folder, true);
    }

    // Final review #1: un archivo bloqueado (Excel, antivirus) no debe terminar la corrida.
    private static void AppendRetriesWhileLocked()
    {
        string folder = TempFolder();
        string csv = Path.Combine(folder, "generations.csv");
        File.WriteAllText(csv, Header + "\n");
        var locked = new FileStream(csv, FileMode.Open, FileAccess.Read, FileShare.None);
        Task release = Task.Run(() =>
        {
            Thread.Sleep(300);
            locked.Dispose();
        });
        RunFiles.Append(csv, "0,1,0.5\n", attempts: 30, delayMs: 50);
        release.Wait();
        Check(File.ReadAllText(csv) == Header + "\n0,1,0.5\n", "Append succeeds after the lock is released");

        string state = Path.Combine(folder, "gen_001.json");
        File.WriteAllText(state, "old");
        locked = new FileStream(state, FileMode.Open, FileAccess.Read, FileShare.None);
        release = Task.Run(() =>
        {
            Thread.Sleep(300);
            locked.Dispose();
        });
        RunFiles.WriteAtomic(state, "new", attempts: 30, delayMs: 50);
        release.Wait();
        Check(File.ReadAllText(state) == "new", "Atomic write succeeds after the lock is released");
        Directory.Delete(folder, true);
    }

    // Final review #1: si la escritura del estado falla, la fila ya está y al retomar se descarta y se repite.
    private static void SaveWritesCsvBeforeState()
    {
        string folder = TempFolder();
        string csv = Path.Combine(folder, "generations.csv");
        File.WriteAllText(csv, Header + "\n");
        string blocked = Path.Combine(folder, "gen_001.json");
        Directory.CreateDirectory(blocked); // un directorio con ese nombre hace fallar la escritura del estado
        try
        {
            RunFiles.SaveGeneration(csv, "0,1,0.5", new[] { (Path.Combine(folder, "best.json"), "{}") }, blocked, "{}",
                attempts: 2, delayMs: 1);
            throw new InvalidOperationException("SaveGeneration should fail when the state cannot be written");
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        Check(File.ReadAllText(csv) == Header + "\n0,1,0.5\n", "CSV row written before the state");
        Check(File.Exists(Path.Combine(folder, "best.json")), "Artifacts written before the state");
        Check(RunFiles.LatestState(folder) == null, "No state file means resume restarts that generation");
        File.WriteAllText(Path.Combine(folder, "gen_000.json"), "zero");
        File.WriteAllText(Path.Combine(folder, "gen_010.json"), "ten");
        File.WriteAllText(Path.Combine(folder, "gen_002.json.tmp"), "partial");
        Check(Path.GetFileName(RunFiles.LatestState(folder)) == "gen_010.json", "Latest state by number, ignoring .tmp");
        Directory.Delete(folder, true);
    }
}
