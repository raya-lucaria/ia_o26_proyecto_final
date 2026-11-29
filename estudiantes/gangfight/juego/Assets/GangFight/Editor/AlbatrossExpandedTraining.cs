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
    public static class AlbatrossExpandedTraining
    {
        [Serializable] private sealed class Manifest
        {
            public string status="running",error="",phase="training",unity_version,processor,
                source_sha256,proxy_sha256,parent_response_sha256,candidate_sha256="",plan_sha256,schedule_sha256,old_roots_sha256,previous_candidate_sha256,protocol_sha256,
                parent_directory="training/minizero/albatross-continuation-v2";
            public int collected,validated,evaluated,train_roots,validation_roots,old_roots=21,accepted_training,accepted_validation,
                optimizer_updates,planned_updates=8192,evaluation_rounds=352,progress_tick,gate_failures,budget_fallbacks;
            public double wall_seconds,max_slice_ms;public bool complete;
        }
        [Serializable] private sealed class CollectionRound
        {public string phase;public int index,seed,seat,profile,max_states;public float true_temperature;}
        [Serializable] private sealed class CollectionPlan {public CollectionRound[] rounds;}
        [Serializable] private sealed class EvaluationRound
        {public int index,seed,seat;public string variant,opponent;public float true_temperature;}
        [Serializable] private sealed class EvaluationPlan {public EvaluationRound[] rounds;}
        [Serializable] private sealed class ExpandedParent {public bool complete;public string status,candidate_sha256;}
        [Serializable] private sealed class Parent { public bool complete; public string status,source_sha256,proxy_sha256,response_sha256; }
        [Serializable] private sealed class Row
        {
            public string phase,variant,opponent; public int index; public float true_temperature;
            public MiniZero.PhysicsLookahead.Metrics metrics;
        }
        private const string Key="GangFight.Albatross.ExpandedTraining";
        private static Manifest m;
        private static string directory,source;
        private static MiniZero.PolicyValueNetwork baseline;
        private static MiniZero.AlbatrossSession parent;
        private static MiniZero.TemperatureNetwork candidate;
        private static string previousCandidate;
        private static MiniZero.PhysicsLookahead experiment,cleanup;
        private static IEnumerator<object> steps;
        private static StreamWriter events;
        private static Row row;
        private static readonly List<MiniZero.PhysicsLookahead.ResponseRoot> episodeRoots=new(), trainRoots=new(), newTrainRoots=new();
        private static System.Random fitting;
        private static Stopwatch timer;
        private static double lastSave,cleanupStart;
        private static CollectionRound[] collection;
        private static EvaluationRound[] evaluation;
        static AlbatrossExpandedTraining()=>EditorApplication.playModeStateChanged+=ModeChanged;
        private static string Hash(string s)
        {using var h=SHA256.Create();return BitConverter.ToString(h.ComputeHash(Encoding.UTF8.GetBytes(s))).Replace("-","").ToLowerInvariant();}
        [MenuItem("GangFight/Entrenamiento/Ampliar situaciones y entrenar Albatross")]
        public static void Start()
        {
            if(EditorApplication.isPlaying || m!=null)throw new InvalidOperationException("Detén Play antes del ampliación de datos.");
            string path=Path.GetFullPath("results/albatross-expanded-training-v1");
            if(Directory.Exists(path))throw new InvalidOperationException("Se conserva la corrida existente.");
            const string from="training/minizero/albatross-continuation-v2";
            var previous=JsonUtility.FromJson<Parent>(File.ReadAllText(Path.Combine(from,"run.json")));
            string baseText=Resources.Load<TextAsset>("Policies/MiniZero/V3Selected").text;
            string proxy=File.ReadAllText(Path.Combine(from,"proxy-frozen.txt")),response=File.ReadAllText(Path.Combine(from,"response-frozen.txt"));
            string plan=File.ReadAllText("training/minizero/albatross-expanded-collection.json"),schedule=File.ReadAllText("training/minizero/albatross-expanded-evaluation.json");
            if(!previous.complete || previous.status!="measured" || Hash(baseText)!=previous.source_sha256 || Hash(proxy)!=previous.proxy_sha256 || Hash(response)!=previous.response_sha256)
                throw new InvalidOperationException("Los pesos iniciales no corresponden a la continuación medida.");
            if(JsonUtility.FromJson<CollectionPlan>(plan).rounds.Length!=24 || JsonUtility.FromJson<EvaluationPlan>(schedule).rounds.Length!=352)
                throw new InvalidOperationException("El plan de ampliación no coincide con el protocolo.");
            for(int i=SceneManager.sceneCount-1;i>=0;i--)
            {
                var scene=SceneManager.GetSceneAt(i);
                if(string.IsNullOrEmpty(scene.path))
                {if(scene.isDirty || scene.rootCount!=0 || SceneManager.sceneCount==1)throw new InvalidOperationException("Guarda la escena sin título.");EditorSceneManager.CloseScene(scene,true);}
            }
            const string oldDirectory="training/minizero/albatross-focused-training-v1";
            var oldManifest=JsonUtility.FromJson<ExpandedParent>(File.ReadAllText(Path.Combine(oldDirectory,"run.json")));
            string oldRoots=File.ReadAllText(Path.Combine(oldDirectory,"refined-roots.jsonl"));
            string previousWeights=File.ReadAllText(Path.Combine(oldDirectory,"candidate-frozen.txt"));
            string protocol=File.ReadAllText("training/minizero/albatross-expanded-protocol.json");
            if(!oldManifest.complete || oldManifest.status!="measured" || Hash(previousWeights)!=oldManifest.candidate_sha256)
                throw new InvalidOperationException("La candidata anterior no está congelada.");
            directory=path;m=new Manifest{unity_version=Application.unityVersion,processor=SystemInfo.processorType,
                source_sha256=Hash(baseText),proxy_sha256=Hash(proxy),parent_response_sha256=Hash(response),plan_sha256=Hash(plan),schedule_sha256=Hash(schedule),old_roots_sha256=Hash(oldRoots),previous_candidate_sha256=Hash(previousWeights),protocol_sha256=Hash(protocol)};
            Directory.CreateDirectory(path);
            File.WriteAllText(Path.Combine(path,"source-frozen.txt"),baseText);File.WriteAllText(Path.Combine(path,"proxy-frozen.txt"),proxy);
            File.WriteAllText(Path.Combine(path,"initial-response.txt"),response);File.WriteAllText(Path.Combine(path,"collection-plan.json"),plan);
            File.WriteAllText(Path.Combine(path,"evaluation-plan.json"),schedule);File.WriteAllText(Path.Combine(path,"new-roots.jsonl"),"");
            File.WriteAllText(Path.Combine(path,"validation-roots.jsonl"),"");
            File.WriteAllText(Path.Combine(path,"old-roots.jsonl"),oldRoots);
            File.WriteAllText(Path.Combine(path,"previous-candidate.txt"),previousWeights);
            File.WriteAllText(Path.Combine(path,"protocol.json"),protocol);
            File.WriteAllText(Path.Combine(path,"run.json"),JsonUtility.ToJson(m,true));
            SessionState.SetString(Key+".directory",path);SessionState.SetString(Key+".previous",SceneManager.GetActiveScene().path);
            SessionState.SetBool(Key,true);SessionState.SetBool(Key+".cleanup",true);
            var temporary=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Additive);
            SceneManager.SetActiveScene(temporary);EditorApplication.EnterPlaymode();
        }
        private static void ModeChanged(PlayModeStateChange state)
        {
            if(state==PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key,false))
            {
                directory=SessionState.GetString(Key+".directory","");
                m=JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.Combine(directory,"run.json")));
                if(UnityEngine.Object.FindObjectsByType<GangFightGame>(FindObjectsSortMode.None).Length!=0)
                {UnityEngine.Debug.LogError("Live driver would contaminate response study.");Stop();return;}
                source=File.ReadAllText(Path.Combine(directory,"source-frozen.txt"));baseline=MiniZero.PolicyValueNetwork.Load(source);
                parent=NewSession(false);candidate=MiniZero.TemperatureNetwork.Load(File.ReadAllText(Path.Combine(directory,"initial-response.txt")));
                candidate.UniformAtZero=false;fitting=new System.Random(91);trainRoots.Clear();newTrainRoots.Clear();
                foreach(string line in File.ReadAllLines(Path.Combine(directory,"old-roots.jsonl")))
                    if(!string.IsNullOrWhiteSpace(line))trainRoots.Add(JsonUtility.FromJson<MiniZero.PhysicsLookahead.ResponseRoot>(line));
                if(trainRoots.Count!=21)throw new InvalidOperationException("Expected21 old roots.");
                previousCandidate=File.ReadAllText(Path.Combine(directory,"previous-candidate.txt"));
                collection=JsonUtility.FromJson<CollectionPlan>(File.ReadAllText(Path.Combine(directory,"collection-plan.json"))).rounds;
                evaluation=JsonUtility.FromJson<EvaluationPlan>(File.ReadAllText(Path.Combine(directory,"evaluation-plan.json"))).rounds;
                timer=Stopwatch.StartNew();EditorApplication.update+=Next;
                UnityEngine.Debug.Log("ALBATROSS_EXPANDED_STARTED new interaction data, fresh validation, distillation and matched evaluation");
            }
            if(state==PlayModeStateChange.EnteredEditMode && SessionState.GetBool(Key+".cleanup",false))
            {
                var previous=SceneManager.GetSceneByPath(SessionState.GetString(Key+".previous",""));
                if(previous.IsValid())SceneManager.SetActiveScene(previous);
                for(int i=SceneManager.sceneCount-1;i>=0;i--)
                {var s=SceneManager.GetSceneAt(i);if(previous.IsValid() && string.IsNullOrEmpty(s.path) && !s.isDirty && s.rootCount==0)EditorSceneManager.CloseScene(s,true);}
                SessionState.SetBool(Key+".cleanup",false);AssetDatabase.Refresh();
            }
        }
        private static MiniZero.AlbatrossSession NewSession(bool useCandidate,bool usePrevious=false)
        {
            var session=new MiniZero.AlbatrossSession(source);
            session.ResumeProxy(File.ReadAllText(Path.Combine(directory,"proxy-frozen.txt")),Array.Empty<MiniZero.AlbatrossExample>());
            session.StartResponse(usePrevious?previousCandidate:useCandidate ? MiniZero.AlbatrossSession.Weights(candidate) : File.ReadAllText(Path.Combine(directory,"initial-response.txt")));
            return session;
        }
        private static void Save()
        {
            m.wall_seconds=timer.Elapsed.TotalSeconds;string p=Path.Combine(directory,"run.json");
            File.WriteAllText(p+".tmp",JsonUtility.ToJson(m,true));File.Replace(p+".tmp",p,null);lastSave=m.wall_seconds;
        }
        [MenuItem("GangFight/Entrenamiento/Detener ampliacion Albatross")]
        public static void Stop()
        {
            EditorApplication.update-=Next;SessionState.SetBool(Key,false);
            try{steps?.Dispose();steps=null;experiment?.Dispose();experiment=null;events?.Dispose();events=null;if(m!=null && timer!=null)Save();}
            finally{m=null;cleanup=null;if(EditorApplication.isPlaying)EditorApplication.ExitPlaymode();}
        }
        private static void Next()
        {
            bool old=MiniZero.PlanningVisuals.Suppress();
            try
            {
                if(cleanup!=null)
                {if(cleanup.CleanupPending){if(timer.Elapsed.TotalSeconds-cleanupStart>15)throw new TimeoutException("Scene unload timed out.");return;}cleanup=null;}
                if(steps==null && m.collected==16 && m.validated==8 && m.optimizer_updates<m.planned_updates)
                {FitBatch();return;}
                if(steps==null)Begin();
                var watch=Stopwatch.StartNew();bool more=steps.MoveNext();
                m.max_slice_ms=Math.Max(m.max_slice_ms,watch.Elapsed.TotalMilliseconds);m.progress_tick=experiment.ElapsedTicks;
                if(more){if(timer.Elapsed.TotalSeconds-lastSave>1)Save();return;}
                Complete();
            }
            catch(Exception e){if(m!=null){m.status="error";m.error=e.ToString();}UnityEngine.Debug.LogException(e);Stop();}
            finally{MiniZero.PlanningVisuals.Restore(old);}
        }
        private static void FitBatch()
        {
            m.phase="distillation";
            var profiles=new HashSet<int>();foreach(var root in newTrainRoots)profiles.Add(root.collection_profile);
            if(newTrainRoots.Count<16 || m.validation_roots<6 || profiles.Count<3){m.status="blocked-data-coverage";Finish();return;}
            var watch=Stopwatch.StartNew();
            for(int i=0;i<128 && m.optimizer_updates<m.planned_updates;i++,m.optimizer_updates++)
            {
                var bank=fitting.Next(2)==0?trainRoots:newTrainRoots;var root=bank[fitting.Next(bank.Count)];float tau,value;float[] policy;
                if(m.optimizer_updates%4==0)
                {tau=5;value=parent.Response.Predict(root.features,tau,out policy);}
                else
                {int t=fitting.Next(2);tau=t==0?0:10;value=root.target_values[t];policy=new float[16];Array.Copy(root.target_policies,t*16,policy,0,16);}
                candidate.FitConditioned(root.features,tau,policy,value,.003f);
            }
            m.max_slice_ms=Math.Max(m.max_slice_ms,watch.Elapsed.TotalMilliseconds);
            if(m.optimizer_updates==m.planned_updates)
            {string w=MiniZero.AlbatrossSession.Weights(candidate);m.candidate_sha256=Hash(w);File.WriteAllText(Path.Combine(directory,"candidate-frozen.txt"),w);}
            CheckFrozen();Save();
        }
        private static void Begin()
        {
            bool training=m.collected<16,validation=!training && m.validated<8;
            int n=training?m.collected:validation?m.validated:m.evaluated;
            int seed,seat;float tau;string inference="fixed",variant,opponent,mode="albatross-policy";bool useCandidate=false,usePrevious=false;
            if(training || validation)
            {var plan=collection[training?n:16+n];seed=plan.seed;seat=plan.seat;tau=plan.true_temperature;variant="collection-profile"+plan.profile;opponent="proxy-tau"+tau.ToString(System.Globalization.CultureInfo.InvariantCulture);}
            else
            {
                var plan=evaluation[n];seed=plan.seed;seat=plan.seat;tau=plan.true_temperature;variant=plan.variant;opponent=plan.opponent;
                useCandidate=variant.StartsWith("candidate-",StringComparison.Ordinal);usePrevious=variant.StartsWith("previous-",StringComparison.Ordinal);
                inference=variant.EndsWith("adaptive",StringComparison.Ordinal)?"adaptive":variant.EndsWith("oracle",StringComparison.Ordinal)?"oracle":"fixed";
                if(variant=="v3")mode="policy";
            }
            row=new Row{phase=training?"training":validation?"validation":"evaluation",index=n,variant=variant,opponent=opponent,true_temperature=tau};
            m.phase=row.phase;episodeRoots.Clear();var session=(training||validation)?parent:NewSession(useCandidate,usePrevious);
            var context=new MiniZero.AlbatrossContext(session,"evaluation",tau,inference);
            events=new StreamWriter(new FileStream(Path.Combine(directory,$"{row.phase}-{n:D3}.jsonl"),FileMode.CreateNew)){AutoFlush=true};
            experiment=new MiniZero.PhysicsLookahead(baseline,seed,seat,"passive",training||validation?10:20,events.WriteLine,context);
            if(training || validation)
            {
                experiment.ResponseRootSink=root=>episodeRoots.Add(root);experiment.ResponseInteractionCollection=true;
                var plan=collection[training?n:16+n];
                experiment.ResponseCollectionProfile=plan.profile;experiment.ResponseRootHorizons=new[]{60};
                experiment.ResponseReplanComparison=true;experiment.ResponseContinuationSamples=4;experiment.ResponseMaximumRootStates=plan.max_states;
            }
            steps=experiment.RunSteps(mode,false,null,false);
        }
        private static void Complete()
        {
            row.metrics=experiment.Measurement;steps.Dispose();steps=null;events.Dispose();events=null;
            experiment.Dispose();cleanup=experiment;experiment=null;cleanupStart=timer.Elapsed.TotalSeconds;
            File.AppendAllText(Path.Combine(directory,"rounds.jsonl"),JsonUtility.ToJson(row)+"\n");
            m.gate_failures+=row.metrics.gate_failures;m.budget_fallbacks+=row.metrics.budget_fallbacks;
            bool accepted=row.metrics.gate_failures==0 && row.metrics.budget_fallbacks==0;
            if(row.phase=="training")
            {
                m.collected++;
                if(accepted)
                {
                    m.accepted_training++;
                    foreach(var root in episodeRoots)
                    {root.split="train";if(root.continuation_mode=="replan"){newTrainRoots.Add(root);m.train_roots++;}File.AppendAllText(Path.Combine(directory,"new-roots.jsonl"),JsonUtility.ToJson(root)+"\n");}
                }
            }
            else if(row.phase=="validation")
            {
                m.validated++;
                if(accepted)
                {
                    m.accepted_validation++;
                    foreach(var root in episodeRoots)
                    {root.split="validation";if(root.continuation_mode=="replan")m.validation_roots++;File.AppendAllText(Path.Combine(directory,"validation-roots.jsonl"),JsonUtility.ToJson(root)+"\n");}
                }
            }
            else
            {
                m.evaluated++;
                if(Hash(MiniZero.AlbatrossSession.Weights(candidate))!=m.candidate_sha256)throw new InvalidOperationException("Evaluation changed candidate.");
            }
            CheckFrozen();Save();
            UnityEngine.Debug.Log($"ALBATROSS_EXPANDED_PROGRESS collect={m.collected}/16 validation={m.validated}/8 updates={m.optimizer_updates}/8192 eval={m.evaluated}/352");
            if(m.evaluated==352){m.status="measured";Finish();}
        }
        private static void CheckFrozen()
        {
            if(Hash(MiniZero.AlbatrossSession.Weights(parent.Proxy))!=m.proxy_sha256 ||
                Hash(MiniZero.AlbatrossSession.Weights(parent.Response))!=m.parent_response_sha256 ||
                Hash(Resources.Load<TextAsset>("Policies/MiniZero/V3Selected").text)!=m.source_sha256 ||
                Hash(File.ReadAllText(Path.Combine(directory,"previous-candidate.txt")))!=m.previous_candidate_sha256 ||
                Hash(File.ReadAllText(Path.Combine(directory,"old-roots.jsonl")))!=m.old_roots_sha256)
                throw new InvalidOperationException("Study changed a frozen reference.");
        }
        private static void Finish(){CheckFrozen();m.complete=true;Save();UnityEngine.Debug.Log("ALBATROSS_EXPANDED_FINISHED "+m.status);Stop();}
    }
}
