using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace GangFight.Editor
{
    [InitializeOnLoad]
    public static class AlbatrossPilot
    {
        [Serializable] private sealed class Manifest
        {
            public string algorithm = "Albatross-inspired two-stage logit proxy / smooth response / online temperature MLE",
                physics_profile = "isolated-physx-synchronous-grip-lifetime-v1", unity_version, processor, source_sha256,
                proxy_sha256, response_sha256, status = "running", error = "";
            public int regression, proxy_attempts, response_attempts, proxy_accepted, response_accepted, evaluated,
                progress_tick, target_rows, gate_failures, solver_failures;
            public int[] proxy_temperature_counts = new int[4], response_temperature_counts = new int[4];
            public int proxy_episodes = 8, response_episodes = 8, evaluation_rounds = 36;
            public double wall_seconds, max_slice_ms;
            public bool complete;
            public string parent_directory = "", parent_proxy_sha256 = "", parent_response_sha256 = "";
            public int initial_proxy_games, initial_response_games, proxy_replay_imported;
            public int proxy_seed_base = 310001, response_seed_base = 410001, evaluation_seed_base = 61001, evaluation_seeds = 2;
            public bool evaluation_only;
        }
        [Serializable] private sealed class Row
        {
            public string phase, variant, opponent;
            public int index;
            public float true_temperature;
            public MiniZero.PhysicsLookahead.Metrics metrics;
        }
        private const string Key = "GangFight.Albatross.Pilot";
        private static readonly float[] Temperatures = {0,2,5,10};
        private static Manifest m;
        private static string directory, source;
        private static MiniZero.PolicyValueNetwork baseline;
        private static MiniZero.AlbatrossSession session;
        private static MiniZero.PhysicsLookahead experiment, cleanup;
        private static IEnumerator<object> steps;
        private static StreamWriter events, targets;
        private static Row row;
        private static Stopwatch timer;
        private static double lastSave, cleanupStart;
        static AlbatrossPilot() => EditorApplication.playModeStateChanged += ModeChanged;
        private static string Hash(string s)
        { using var sha = SHA256.Create(); return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(s))).Replace("-", "").ToLowerInvariant(); }
        private static string BaseWeights(MiniZero.PolicyValueNetwork n)
        { using var w = new StringWriter(System.Globalization.CultureInfo.InvariantCulture); n.Save(w); return w.ToString(); }
        [MenuItem("GangFight/Entrenamiento/Entrenar y medir Albatross adaptado")]
        public static void Start() => StartRun(false);
        [MenuItem("GangFight/Entrenamiento/Continuar Albatross 32 episodios")]
        public static void Continue() => StartRun(true);
        [MenuItem("GangFight/Entrenamiento/Diagnosticar Albatross con temperatura verdadera")]
        public static void Diagnose() => StartRun(true, true);
        private static void StartRun(bool continuation, bool diagnostic = false)
        {
            if (EditorApplication.isPlaying || m != null) throw new InvalidOperationException("Detén Play antes de iniciar Albatross.");
            for (int i = SceneManager.sceneCount-1; i >= 0; i--)
            {
                var s = SceneManager.GetSceneAt(i);
                if (string.IsNullOrEmpty(s.path))
                {
                    if (s.isDirty || s.rootCount != 0 || SceneManager.sceneCount == 1) throw new InvalidOperationException("Guarda la escena sin título.");
                    EditorSceneManager.CloseScene(s, true);
                }
            }
            directory = Path.GetFullPath(diagnostic ? "results/albatross-oracle-v1" : continuation ? "results/albatross-continuation-v2" : "results/albatross-pilot-v1");
            if (Directory.Exists(directory)) throw new InvalidOperationException("El piloto Albatross ya existe; se conserva.");
            source = Resources.Load<TextAsset>("Policies/MiniZero/V3Selected").text;
            m = new Manifest { unity_version = Application.unityVersion, processor = SystemInfo.processorType, source_sha256 = Hash(source) };
            string parentRelative = diagnostic ? "training/minizero/albatross-continuation-v2" : "training/minizero/albatross-pilot-v1";
            string parent = Path.GetFullPath(parentRelative);
            if (continuation)
            {
                var previous = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.Combine(parent,"run.json")));
                if (!previous.complete || previous.status != "measured" || previous.source_sha256 != m.source_sha256)
                    throw new InvalidOperationException("Continuation requires the measured pilot with the same v3 source.");
                string p = File.ReadAllText(Path.Combine(parent,"proxy-frozen.txt")), r = File.ReadAllText(Path.Combine(parent,"response-frozen.txt"));
                if (Hash(p) != previous.proxy_sha256 || Hash(r) != previous.response_sha256)
                    throw new InvalidOperationException("Parent weights changed.");
                m.parent_directory = parentRelative;
                m.parent_proxy_sha256 = Hash(p); m.parent_response_sha256 = Hash(r);
                m.initial_proxy_games = MiniZero.TemperatureNetwork.Load(p).TrainingGames;
                m.initial_response_games = MiniZero.TemperatureNetwork.Load(r).TrainingGames;
                m.proxy_episodes = 16; m.response_episodes = 16; m.evaluation_rounds = 72; m.evaluation_seeds = 4;
                m.proxy_seed_base = 320001; m.response_seed_base = 420001; m.evaluation_seed_base = 63001;
                m.proxy_replay_imported = File.ReadAllLines(Path.Combine(parent,"proxy-targets.jsonl")).Length;
                if (diagnostic)
                {
                    m.evaluation_only = true; m.proxy_episodes = 0; m.response_episodes = 0; m.regression = 1;
                    m.proxy_replay_imported = 0; m.evaluation_seeds = 8; m.evaluation_rounds = 96; m.evaluation_seed_base = 65001;
                    m.proxy_sha256 = m.parent_proxy_sha256; m.response_sha256 = m.parent_response_sha256;
                }
            }
            Directory.CreateDirectory(directory);
            if (continuation)
            {
                File.Copy(Path.Combine(parent,"proxy-frozen.txt"),Path.Combine(directory,"initial-proxy.txt"));
                File.Copy(Path.Combine(parent,"response-frozen.txt"),Path.Combine(directory,"initial-response.txt"));
                File.Copy(Path.Combine(parent,"proxy-targets.jsonl"),Path.Combine(directory,"initial-proxy-targets.jsonl"));
                if (diagnostic)
                {
                    File.Copy(Path.Combine(parent,"proxy-frozen.txt"),Path.Combine(directory,"proxy-frozen.txt"));
                    File.Copy(Path.Combine(parent,"response-frozen.txt"),Path.Combine(directory,"response-frozen.txt"));
                    File.WriteAllText(Path.Combine(directory,"initial-proxy-targets.jsonl"),"");
                }
            }
            File.WriteAllText(Path.Combine(directory,"source-frozen.txt"),source);
            File.WriteAllText(Path.Combine(directory,"run.json"),JsonUtility.ToJson(m,true));
            SessionState.SetString(Key+".directory",directory); SessionState.SetString(Key+".previous",SceneManager.GetActiveScene().path);
            SessionState.SetBool(Key,true); SessionState.SetBool(Key+".cleanup",true);
            var temporary = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Additive);
            SceneManager.SetActiveScene(temporary); EditorApplication.EnterPlaymode();
        }
        private static void ModeChanged(PlayModeStateChange state)
        {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key,false))
            {
                directory = SessionState.GetString(Key+".directory","");
                m = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.Combine(directory,"run.json")));
                if (UnityEngine.Object.FindObjectsByType<GangFightGame>(FindObjectsSortMode.None).Length != 0)
                { UnityEngine.Debug.LogError("Live driver would contaminate Albatross."); Stop(); return; }
                source = File.ReadAllText(Path.Combine(directory,"source-frozen.txt"));
                baseline = MiniZero.PolicyValueNetwork.Load(source); session = new MiniZero.AlbatrossSession(source);
                if (m.parent_directory.Length > 0)
                {
                    var examples = new List<MiniZero.AlbatrossExample>();
                    foreach (string line in File.ReadAllLines(Path.Combine(directory,"initial-proxy-targets.jsonl")))
                        if (!string.IsNullOrWhiteSpace(line)) examples.Add(JsonUtility.FromJson<MiniZero.AlbatrossExample>(line));
                    session.ResumeProxy(File.ReadAllText(Path.Combine(directory,"initial-proxy.txt")), examples);
                    if (m.evaluation_only) session.StartResponse(File.ReadAllText(Path.Combine(directory,"initial-response.txt")));
                }
                timer = Stopwatch.StartNew(); EditorApplication.update += Next;
                UnityEngine.Debug.Log("ALBATROSS_STARTED: regression first; proxy then response then frozen evaluation");
            }
            if (state == PlayModeStateChange.EnteredEditMode && SessionState.GetBool(Key+".cleanup",false))
            {
                var previous = SceneManager.GetSceneByPath(SessionState.GetString(Key+".previous",""));
                if (previous.IsValid()) SceneManager.SetActiveScene(previous);
                for (int i=SceneManager.sceneCount-1;i>=0;i--)
                {
                    var s=SceneManager.GetSceneAt(i);
                    if (previous.IsValid() && string.IsNullOrEmpty(s.path) && !s.isDirty && s.rootCount==0) EditorSceneManager.CloseScene(s,true);
                }
                SessionState.SetBool(Key+".cleanup",false); AssetDatabase.Refresh();
            }
        }
        private static void Save()
        {
            m.wall_seconds=timer.Elapsed.TotalSeconds;
            string p=Path.Combine(directory,"run.json"); File.WriteAllText(p+".tmp",JsonUtility.ToJson(m,true)); File.Replace(p+".tmp",p,null);
            lastSave=m.wall_seconds;
        }
        [MenuItem("GangFight/Entrenamiento/Detener Albatross")]
        public static void Stop()
        {
            EditorApplication.update-=Next; SessionState.SetBool(Key,false);
            try { steps?.Dispose(); steps=null; experiment?.Dispose(); experiment=null;
                events?.Dispose(); events=null; targets?.Dispose(); targets=null; if(m!=null && timer!=null) Save(); }
            finally { m=null; cleanup=null; if(EditorApplication.isPlaying) EditorApplication.ExitPlaymode(); }
        }
        private static void Next()
        {
            bool old=MiniZero.PlanningVisuals.Suppress();
            try
            {
                if(cleanup!=null)
                {
                    if(cleanup.CleanupPending) { if(timer.Elapsed.TotalSeconds-cleanupStart>15) throw new TimeoutException("Scene unload timed out."); return; }
                    cleanup=null;
                }
                if(steps==null) Begin();
                if(m==null) return;
                var slice=Stopwatch.StartNew(); bool more=steps.MoveNext();
                m.max_slice_ms=Math.Max(m.max_slice_ms,slice.Elapsed.TotalMilliseconds); m.progress_tick=experiment.ElapsedTicks;
                if(more) { if(timer.Elapsed.TotalSeconds-lastSave>1) Save(); return; }
                Complete();
            }
            catch(Exception error) { if(m!=null) {m.status="error";m.error=error.ToString();} UnityEngine.Debug.LogException(error);Stop(); }
            finally {MiniZero.PlanningVisuals.Restore(old);}
        }
        private static void Begin()
        {
            MiniZero.AlbatrossContext context=null;
            MiniZero.PolicyValueNetwork valueReference=baseline;
            string mode="albatross"; bool selfplay=true; int seed,seat; float timeout=12;
            if(m.regression==0)
            {
                row=new Row{phase="regression",variant="legacy-joint-search",opponent="selfplay",index=0,true_temperature=-1};
                valueReference=MiniZero.PolicyValueNetwork.Load(File.ReadAllText("training/minizero/planning-cooperative-evaluated/checkpoint-03.txt"));
                seed=270004;seat=1;timeout=8;mode="physx";
            }
            else if(m.proxy_attempts<m.proxy_episodes)
            {
                int n=m.proxy_attempts;float tau=Temperatures[n/2%4];
                row=new Row{phase="proxy",variant="logit-proxy",opponent="selfplay",index=n,true_temperature=tau};
                context=new MiniZero.AlbatrossContext(session,"proxy",tau);seed=m.proxy_seed_base+n;seat=n%2;
            }
            else if(m.response_attempts<m.response_episodes)
            {
                int n=m.response_attempts;float tau=Temperatures[n/2%4];
                row=new Row{phase="response",variant="smooth-response",opponent="frozen-proxy",index=n,true_temperature=tau};
                context=new MiniZero.AlbatrossContext(session,"response",tau);seed=m.response_seed_base+n;seat=n%2;
            }
            else
            {
                int n=m.evaluated,cell=m.evaluation_seeds*2,rivals=m.evaluation_only?2:3,variant=n/(cell*rivals),rival=n%(cell*rivals)/cell;
                string inference=m.evaluation_only ? (variant==0?"fixed":variant==1?"adaptive":"oracle") : variant==0?"v3":variant==1?"fixed":"adaptive";
                float tau=rival==0?1:rival==1?8:-1;
                row=new Row{phase="evaluation",variant=inference,opponent=rival==0?"proxy-tau1":rival==1?"proxy-tau8":"frozen-v3",index=n,true_temperature=tau};
                context=new MiniZero.AlbatrossContext(session,"evaluation",tau,inference);
                seed=m.evaluation_seed_base+n%cell/2;seat=n%2;timeout=20;selfplay=false;mode=inference=="v3"?"policy":"albatross-policy";
            }
            events=new StreamWriter(new FileStream(Path.Combine(directory,$"{row.phase}-{row.index:D3}.jsonl"),FileMode.CreateNew)){AutoFlush=true};
            targets=new StreamWriter(Path.Combine(directory,row.phase+"-targets.jsonl"),true){AutoFlush=true};
            experiment=new MiniZero.PhysicsLookahead(valueReference,seed,seat,"passive",timeout,events.WriteLine,context);
            steps=experiment.RunSteps(mode,selfplay,line=>{targets.WriteLine(line);m.target_rows++;},false);
            UnityEngine.Debug.Log($"ALBATROSS_EPISODE {row.phase} index={row.index} temperature={row.true_temperature}");
        }
        private static bool Accepted(MiniZero.PhysicsLookahead.Metrics x) => x.gate_failures==0 && x.budget_fallbacks==0 && x.solver_failures==0;
        private static void Complete()
        {
            row.metrics=experiment.Measurement;steps.Dispose();steps=null;events.Dispose();events=null;targets.Dispose();targets=null;
            experiment.Dispose();cleanup=experiment;experiment=null;cleanupStart=timer.Elapsed.TotalSeconds;
            File.AppendAllText(Path.Combine(directory,"rounds.jsonl"),JsonUtility.ToJson(row)+"\n");
            m.gate_failures+=row.metrics.gate_failures;m.solver_failures+=row.metrics.solver_failures;
            if(row.phase=="regression")
            {
                m.regression=1;
                if(!Accepted(row.metrics)) {m.status="blocked-grip-regression";Finish();return;}
            }
            else if(row.phase=="proxy")
            {
                m.proxy_attempts++;
                if(Accepted(row.metrics)) {m.proxy_accepted++;m.proxy_temperature_counts[row.index/2%4]++;File.WriteAllText(Path.Combine(directory,$"proxy-checkpoint-{m.proxy_attempts:D2}.txt"),MiniZero.AlbatrossSession.Weights(session.Proxy));}
                if(m.proxy_attempts==m.proxy_episodes)
                {
                    if(Array.Exists(m.proxy_temperature_counts,x=>x==0)){m.status="blocked-proxy-coverage";Finish();return;}
                    string frozen=MiniZero.AlbatrossSession.Weights(session.Proxy);m.proxy_sha256=Hash(frozen);File.WriteAllText(Path.Combine(directory,"proxy-frozen.txt"),frozen);
                    session.StartResponse(m.parent_directory.Length > 0 ? File.ReadAllText(Path.Combine(directory,"initial-response.txt")) : null);
                }
            }
            else if(row.phase=="response")
            {
                m.response_attempts++;
                if(Hash(MiniZero.AlbatrossSession.Weights(session.Proxy))!=m.proxy_sha256) throw new InvalidOperationException("Response training modified the frozen proxy.");
                if(Accepted(row.metrics)) {m.response_accepted++;m.response_temperature_counts[row.index/2%4]++;File.WriteAllText(Path.Combine(directory,$"response-checkpoint-{m.response_attempts:D2}.txt"),MiniZero.AlbatrossSession.Weights(session.Response));}
                if(m.response_attempts==m.response_episodes)
                {
                    if(Array.Exists(m.response_temperature_counts,x=>x==0)){m.status="blocked-response-coverage";Finish();return;}
                    string frozen=MiniZero.AlbatrossSession.Weights(session.Response);m.response_sha256=Hash(frozen);File.WriteAllText(Path.Combine(directory,"response-frozen.txt"),frozen);
                }
            }
            else
            {
                if(Hash(MiniZero.AlbatrossSession.Weights(session.Proxy))!=m.proxy_sha256 || Hash(MiniZero.AlbatrossSession.Weights(session.Response))!=m.response_sha256)
                    throw new InvalidOperationException("Evaluation modified frozen networks.");
                m.evaluated++;
            }
            Save();UnityEngine.Debug.Log($"ALBATROSS_PROGRESS proxy={m.proxy_attempts}/{m.proxy_episodes} response={m.response_attempts}/{m.response_episodes} evaluation={m.evaluated}/{m.evaluation_rounds}");
            if(m.evaluated==m.evaluation_rounds){m.status="measured";Finish();}
        }
        private static void Finish()
        {
            if(Hash(Resources.Load<TextAsset>("Policies/MiniZero/V3Selected").text)!=m.source_sha256 || Hash(BaseWeights(baseline))!=m.source_sha256)
                throw new InvalidOperationException("Frozen MiniZero v3 changed.");
            m.complete=true;Save();UnityEngine.Debug.Log("ALBATROSS_FINISHED "+m.status+" "+directory);Stop();
        }
    }
}
