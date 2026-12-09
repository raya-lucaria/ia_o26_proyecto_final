using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using GangFight;
using GangFight.MiniZero;

internal static class MiniZeroRunner
{
    private sealed class Example { internal float[] Features, Policy; internal float Result; }
    private static string Option(string[] args, string name, string fallback)
    {
        int i = Array.IndexOf(args, name);
        if (i < 0) return fallback;
        if (i + 1 == args.Length) throw new ArgumentException("Missing " + name);
        return args[i + 1];
    }
    private static int Number(string[] args, string name, int fallback) => int.Parse(Option(args, name, fallback.ToString()), CultureInfo.InvariantCulture);
    public static int Main(string[] args)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        try
        {
            if (args.Length == 0 || args[0] == "check") { Checks(); return 0; }
            string model = Option(args, "--model", "Assets/GangFight/Resources/Policies/MiniZero/Seed41.txt");
            int simulations = Number(args, "--simulations", 16);
            if (simulations < 1 || simulations > 512) throw new ArgumentException("Use 1..512 simulations.");
            if (args[0] == "train") Train(model, Number(args, "--games", 256), simulations, Number(args, "--seed", 41));
            else if (args[0] == "evaluate") Evaluate(model, Option(args, "--output", "training/minizero/measured-surrogate"), Number(args, "--rounds", 40), simulations, Number(args, "--seed", 9001));
            else throw new ArgumentException("Use check, train or evaluate.");
            return 0;
        }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
    private static void Train(string path, int games, int simulations, int seed)
    {
        if (games < 1 || File.Exists(path)) throw new ArgumentException("Training needs positive games and a NEW model path.");
        var network = new PolicyValueNetwork(seed); var random = new Random(seed);
        var replay = new List<Example>(); var watch = Stopwatch.StartNew();
        Console.WriteLine("game,result,steps,replay_examples,mean_update_loss,seconds");
        for (int game = 0; game < games; game++)
        {
            DuelState state = DuelState.Initial(random.Next(), game % 2);
            var episode = new List<Example>(); var search = new SimultaneousSearch(network);
            while (!state.Terminal)
            {
                var result = search.Run(state, simulations, random);
                for (int slot = 0; slot < 2; slot++) episode.Add(new Example { Features = state.Features(slot), Policy = result.Policy[slot] });
                state = state.Next(SimultaneousSearch.Sample(result.Policy[0], random), SimultaneousSearch.Sample(result.Policy[1], random));
            }
            for (int i = 0; i < episode.Count; i++) { episode[i].Result = (i % 2 == 0 ? 1 : -1) * state.Result; replay.Add(episode[i]); }
            if (replay.Count > 8192) replay.RemoveRange(0, replay.Count - 8192);
            float loss = 0;
            for (int i = 0; i < 64; i++) { Example sample = replay[random.Next(replay.Count)]; loss += network.Fit(sample.Features, sample.Policy, sample.Result); }
            network.TrainingGames++;
            Console.WriteLine($"{game + 1},{state.Result},{state.Step},{replay.Count},{loss / 64:R},{watch.Elapsed.TotalSeconds:F3}");
        }
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
        using var writer = new StreamWriter(path); network.Save(writer);
        Console.Error.WriteLine($"MINIZERO_TRAIN_OK games={games} seed={seed} seconds={watch.Elapsed.TotalSeconds:F2}");
    }
    private static int Opponent(DuelState state, string role, Random random) => role == "passive" ? 0 :
        role == "random" ? random.Next(16) : DuelState.Heuristic(state, 1, role == "edge");
    private static void Evaluate(string model, string destination, int rounds, int simulations, int seed)
    {
        if (rounds < 2 || rounds % 2 != 0 || Directory.Exists(destination)) throw new ArgumentException("Evaluation requires even rounds and a NEW output directory.");
        string weights = File.ReadAllText(model); var network = PolicyValueNetwork.Load(weights);
        if (network.TrainingGames < 1) throw new ArgumentException("Evaluate a trained network.");
        Directory.CreateDirectory(destination);
        using var csv = new StreamWriter(Path.Combine(destination, "rounds.csv"));
        csv.WriteLine("domain,mode,opponent,seed,seat,outcome,steps,decisions,total_ms,max_ms,expanded_nodes");
        foreach (string mode in new[] { "uniform-macro", "policy", "search" })
            foreach (string opponent in new[] { "passive", "random", "chase", "edge" })
            {
                int wins = 0, losses = 0;
                for (int round = 0; round < rounds; round++)
                {
                    int pairSeed = seed + round / 2;
                    var opponentRandom = new Random(unchecked(pairSeed * 31));
                    var actorRandom = new Random(unchecked(pairSeed * 17));
                    DuelState state = DuelState.Initial(pairSeed, round % 2);
                    int decisions = 0, nodes = 0; double total = 0, max = 0;
                    while (!state.Terminal)
                    {
                        var watch = Stopwatch.StartNew(); int action;
                        if (mode == "uniform-macro") action = actorRandom.Next(16);
                        else
                        {
                            var result = new SimultaneousSearch(network).Run(state, mode == "policy" ? 0 : simulations);
                            action = SimultaneousSearch.ArgMax(result.Policy[0]); nodes += result.ExpandedNodes;
                        }
                        watch.Stop(); total += watch.Elapsed.TotalMilliseconds; max = Math.Max(max, watch.Elapsed.TotalMilliseconds); decisions++;
                        int other = Opponent(state, opponent, opponentRandom);
                        state = state.Next(action, other);
                    }
                    if (state.Result > 0) wins++; else if (state.Result < 0) losses++;
                    csv.WriteLine($"surrogate-v1,{mode},{opponent},{pairSeed},{round % 2},{state.Result},{state.Step},{decisions},{total:R},{max:R},{nodes}");
                }
                Console.WriteLine($"surrogate-v1 {mode} vs {opponent}: wins={wins} losses={losses} draws/timeouts={rounds-wins-losses}/{rounds}");
            }
        using var copy = new StreamWriter(Path.Combine(destination, "frozen-model.txt")); copy.Write(weights);
        File.WriteAllText(Path.Combine(destination, "settings.txt"), $"domain=surrogate-v1\ntraining_games={network.TrainingGames}\ntraining_seed={network.Seed}\nevaluation_seed={seed}\nrounds_per_cell={rounds}\nsimulations={simulations}\ndepth=8\nmacro_seconds=.20\ntimeout_seconds=30\n");
        Console.Error.WriteLine("MINIZERO_EVALUATE_OK (surrogate only; not Unity combat results)");
    }
    private static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    private static void Checks()
    {
        var network = new PolicyValueNetwork(41); var state = DuelState.Initial(9001);
        float v = network.Evaluate(state.Features(0), out float[] p);
        Require(p.All(x => x > 0 && !float.IsNaN(x)) && Math.Abs(p.Sum() - 1) < 1e-5 && Math.Abs(v) <= 1, "Normalized policy and bounded value");
        var text = new StringWriter(); network.Save(text); string original = text.ToString();
        var copy = PolicyValueNetwork.Load(original);
        Require(copy.Evaluate(state.Features(0), out float[] copied) == v && p.SequenceEqual(copied), "Weights round-trip exactly");
        var pure = new SimultaneousSearch(network).Run(state, 0);
        Require(p.SequenceEqual(pure.Policy[0]), "Zero simulations is exactly the frozen network");
        var result = new SimultaneousSearch(network).Run(state, 32);
        Require(result.Policy.All(pi => Math.Abs(pi.Sum() - 1) < 1e-5) && result.ExpandedNodes <= 33, "Visit budgets and normalized search targets");
        var repeat = new SimultaneousSearch(network).Run(state, 32);
        Require(result.Policy[0].SequenceEqual(repeat.Policy[0]), "Frozen search is deterministic without exploration");
        text = new StringWriter(); network.Save(text); Require(original == text.ToString(), "Search never trains or modifies weights");
        var swapped = state; swapped.A = state.B; swapped.B = state.A;
        var next = state.Next(11, 14); var swappedNext = swapped.Next(14, 11);
        Require(next.A.X == swappedNext.B.X && next.A.VX == swappedNext.B.VX && next.Result == -swappedNext.Result, "Joint transitions are player-symmetric");
        var edge = state; edge.A.X = edge.HalfSize + 2; edge.B.X = -edge.HalfSize - 2;
        var draw = edge.Next(0, 0); Require(draw.Terminal && draw.Result == 0, "Simultaneous falls draw");
        edge.B.X = 0; var loss = edge.Next(0, 0); Require(loss.Terminal && loss.Result == -1, "Own fall loses");
        var terminal = loss.Next(11, 11); Require(terminal.Step == loss.Step && terminal.Result == loss.Result, "Terminal states are immutable");
        float[] oneHot = new float[16]; oneHot[11] = 1;
        float before = network.Fit(state.Features(0), oneHot, 1);
        float after = before;
        for (int i = 0; i < 150; i++) after = network.Fit(state.Features(0), oneHot, 1);
        Require(after < before * .25f, "Policy and value gradient training reduces supervised loss");
        Require(DuelState.Command(10, state.A, state.B, 0).Has(FighterButtons.LeftGrip) &&
            !DuelState.Command(10, state.A, state.B, 1).Has(FighterButtons.LeftGrip), "Punch macro presses then releases");
        Require(DuelState.Command(12, state.A, state.B, 4).Has(FighterButtons.RightGrip), "Grip macro survives the hold threshold");
        Require(state.Features(0).All(x => Math.Abs(x) <= 1), "Reduced observations are bounded");
        foreach (string malformed in new[] { "garbage", original.Replace("24 16 16", "25 16 16"), original + "0\n" })
        {
            bool rejected = false; try { PolicyValueNetwork.Load(malformed); } catch (InvalidDataException) { rejected = true; }
            Require(rejected, "Invalid model contracts fail closed");
        }
        var actor = new PolicyValueNetwork(42);
        actor.Evaluate(state.Features(0), out var initialPolicy);
        for (int i = 0; i < 150; i++) actor.LearnOutcome(state.Features(0), 11, 1, .005f, 0);
        actor.Evaluate(state.Features(0), out var learnedPolicy);
        Require(learnedPolicy[11] > initialPolicy[11], "Real-return update can reinforce a successful action.");
        bool rejectedOutcome = false;
        try { actor.LearnOutcome(state.Features(0), 11, float.NaN); } catch (ArgumentException) { rejectedOutcome = true; }
        Require(rejectedOutcome, "Invalid physics returns are rejected.");
        var matching = JointActionSearch.Solve(new float[,] { { 1, -1 }, { -1, 1 } });
        Require(Math.Abs(matching.Policy[0][0] - .5f) < .01f && Math.Abs(matching.Policy[1][0] - .5f) < .01f,
            "Simultaneous matching-pennies search retains mixed strategies.");
        var dominant = JointActionSearch.Solve(new float[,] { { 1, 1 }, { -1, -1 } });
        Require(dominant.Policy[0][0] > .99f, "Matrix search finds a dominant action.");
        int calls = 0;
        var joint = JointActionSearch.Run(p, copied, 4, new Random(18), (a,b) => { calls++; return a == b ? 1 : -1; });
        Require(calls == 16 && joint.Policy.All(pi => Math.Abs(pi.Sum() - 1) < 1e-4f), "Joint budget and normalized training targets.");
        int[] shortlist = JointActionSearch.Shortlist(p, 4, new Random(18));
        Require(shortlist.Distinct().Count() == 4 && shortlist.Contains(SimultaneousSearch.ArgMax(p)), "Unique candidates include prior best.");
        var recovery=state;recovery.HalfSize=5;recovery.A.X=4.5f;recovery.A.Z=0;recovery.A.Ko=0;
        int recoveryAction=DuelState.RecoveryCollectionAction(recovery,100);
        Require(DuelState.Command(recoveryAction,recovery.A,recovery.B,0).X<0,"Recovery collector moves toward center near an edge.");
        recovery.A.Ko=1;
        Require(DuelState.RecoveryCollectionAction(recovery,100)==0,"Recovery collector allows knockdown recovery.");
        var conditioned = TemperatureNetwork.FromMiniZero(original, 71);
        float migrated = conditioned.Predict(state.Features(0), 5, out var migratedPolicy);
        Require(migrated == v && migratedPolicy.SequenceEqual(p), "Warm-start preserves all original predictions before temperature learning.");
        conditioned.UniformAtZero = true;
        Require(conditioned.Policy(state.Features(0), 0).All(x => x == 1f/16), "Proxy temperature zero is uniformly random.");
        var le = AlbatrossMath.LogitEquilibrium(new float[,] { { 1,-1 }, { -1,1 } }, 10);
        Require(le.SolverResidual < .001f && Math.Abs(le.Policy[0][0] - .5f) < .01f, "Logit matrix solver preserves mixed equilibrium.");
        var response = AlbatrossMath.SmoothResponse(new float[,] { { 1,-1 }, { -1,1 } }, new float[] { .95f,.05f }, new int[] {0,1});
        Require(response.Policy[0][0] > .99f, "Smooth response exploits a biased proxy.");
        var oppositeResponse = AlbatrossMath.SmoothResponse(new float[,] { { 1,-1 }, { -1,1 } }, new float[] { .05f,.95f }, new int[] {0,1});
        Require(oppositeResponse.Policy[0][1] > .99f, "The same physical payoff matrix can teach different actions against different opponents.");
        var learnCondition = new TemperatureNetwork(81); var zeroObservation = new float[24];
        var lowTarget = new float[16]; var highTarget = new float[16]; lowTarget[0] = 1; highTarget[1] = 1;
        for (int i=0;i<4096;i++) learnCondition.FitConditioned(zeroObservation, i%2==0?0:10, i%2==0?lowTarget:highTarget, 0);
        Require(SimultaneousSearch.ArgMax(learnCondition.Policy(zeroObservation,0))==0 &&
            SimultaneousSearch.ArgMax(learnCondition.Policy(zeroObservation,10))==1,
            "The unchanged architecture can learn distinct actions from paired state-temperature targets.");
        var mle = new TemperatureEstimator((features,tau) => { var x = new float[16]; float chance = .5f + .045f * tau;
            x[0] = chance; x[1] = 1 - chance; return x; });
        Require(mle.Estimate() == 5 && mle.Observations == 0, "No rival action is known before it is revealed.");
        for (int i = 0; i < 32; i++) mle.ObserveCompleted(state.Features(1), 0);
        Require(mle.Estimate() > 9, "Completed rival actions increase estimated inverse temperature.");
        var misleading = new AlbatrossContext(new AlbatrossSession(original), "evaluation", 1, "adaptive");
        var otherTruth = new AlbatrossContext(new AlbatrossSession(original), "evaluation", 8, "adaptive");
        Require(misleading.Temperature == otherTruth.Temperature, "Online inference cannot inspect the rival's hidden true temperature.");
        var known = new AlbatrossContext(misleading.Session, "evaluation", 8, "oracle");
        Require(known.Temperature == 8 && known.Estimator.Observations == 0, "Oracle uses known temperature only in the explicit diagnostic variant.");
        Require(new AlbatrossContext(misleading.Session, "evaluation", 1, "fixed").Temperature ==
            new AlbatrossContext(misleading.Session, "evaluation", 8, "fixed").Temperature, "Fixed response cannot inspect true temperature.");
        bool invalidOracle = false;
        try { new AlbatrossContext(misleading.Session, "evaluation", -1, "oracle"); } catch (ArgumentException) { invalidOracle = true; }
        Require(invalidOracle, "Frozen v3 has no true temperature and cannot be used for oracle diagnostics.");
        var continued = new AlbatrossSession(original);
        conditioned.TrainingGames = 8;
        string parentWeights = AlbatrossSession.Weights(conditioned);
        continued.ResumeProxy(parentWeights, new[] { new AlbatrossExample { features=state.Features(0), policy=p, temperature=5, result=.2f, slot=0 } });
        Require(continued.Proxy.TrainingGames == 8 && continued.Proxy.UniformAtZero, "Proxy continuation preserves counter and role.");
        continued.StartResponse(parentWeights);
        Require(continued.Response.TrainingGames == 8 && !continued.Response.UniformAtZero, "Response continuation preserves weights without inheriting uniform behavior.");
        string frozenProxy = AlbatrossSession.Weights(continued.Proxy);
        continued.Learn(false, new System.Collections.Generic.List<AlbatrossExample> { new AlbatrossExample { features=state.Features(0), policy=p, temperature=5, result=.2f, slot=0 } });
        Require(continued.Response.TrainingGames == 9 && AlbatrossSession.Weights(continued.Proxy) == frozenProxy,
            "Continuing the response cannot update the frozen opponent model.");
        Console.WriteLine("GANGFIGHT_MINIZERO_CHECKS_OK");
    }
}
