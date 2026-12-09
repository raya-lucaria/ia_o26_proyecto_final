using GangFight.Genetic;

internal static partial class GeneticTests
{
    // Fusión con el lanzamiento de la CPU difícil: una marca del genoma que se hereda y se guarda.
    private static void RunCpuTossTests()
    {
        Genome plain = Genome.Seed(false);
        Check(!plain.CpuToss, "Genomes do not use the CPU toss by default");
        Check(!Genome.FromJson(plain.ToJson(), "plain").CpuToss, "Old genome files load without the CPU toss");

        plain.CpuToss = true;
        Check(plain.Clone().CpuToss, "Clones keep the CPU toss");
        Check(plain.ToJson().Contains("\"cpu_toss\":true"), "The CPU toss is saved as cpu_toss");
        Check(Genome.FromJson(plain.ToJson(), "toss").CpuToss, "The CPU toss survives a round trip");

        var rng = new System.Random(5);
        Check(GeneticOperators.Crossover(plain, plain.Clone(), 2, rng).CpuToss, "Children of tossing parents toss");
    }
}
