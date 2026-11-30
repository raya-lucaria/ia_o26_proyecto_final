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
    public static class AlbatrossValidationSelection
    {
        private const string Key="GangFight.Albatross.ValidationSelection";
        private static readonly int[] Checkpoints={0,512,1024,2048,4096,6144,8192};
        [Serializable] private sealed class Manifest
        {
            public string status="running",phase="training",error="",unity_version,processor,
                source_sha256,proxy_sha256,parent_sha256,old_roots_sha256,new_roots_sha256,
                protocol_sha256,validation_plan_sha256,test_plan_sha256,selected_sha256="",selection_sha256="",
                expanded_final_sha256,last_checkpoint_sha256="";
            public int optimizer_updates,validated,tested,selected_updates=-1,old_states,new_states;
            public bool complete,selection_sealed;
            public double wall_seconds,max_slice_ms;
        }
        [Serializable] private sealed class ParentManifest
        {public bool complete;public string status,source_sha256,proxy_sha256,parent_response_sha256,candidate_sha256;}
        [Serializable] private sealed class PlanRound
        {public int index,checkpoint_updates,seed,seat;public string variant,opponent;public float true_temperature;}
        [Serializable] private sealed class Plan {public PlanRound[] rounds;}
        [Serializable] private sealed class Row
        {public string phase,variant,opponent;public int index,checkpoint_updates;public float true_temperature;public MiniZero.PhysicsLookahead.Metrics metrics;}
        [Serializable] private sealed class Score
        {public int updates,rounds,wins,losses,draws,points;public string sha256;}
        [Serializable] private sealed class Selection
        {public string criterion="max validation points, then minimum updates",validation_sha256,selected_sha256;public int selected_updates;public Score[] candidates;}
        [Serializable] private sealed class TestStart
        {public string selection_sha256,selected_sha256,validation_sha256;public int test_rounds_before_start;}
        private static Manifest m;
        private static string directory,source,proxy,parentText,selectedText;
        private static MiniZero.PolicyValueNetwork baseline;
        private static MiniZero.TemperatureNetwork candidate,parent;
        private static readonly List<MiniZero.PhysicsLookahead.ResponseRoot> oldBank=new(),newBank=new();
        private static readonly Dictionary<int,string> checkpointTexts=new();
        private static readonly Dictionary<int,Score> scores=new();
        private static System.Random fitting;
        private static PlanRound[] validation,test;
        private static MiniZero.PhysicsLookahead experiment,cleanup;
        private static IEnumerator<object> steps;
        private static StreamWriter events;
        private static Row row;
        private static Stopwatch timer;
        private static double lastSave,cleanupStart;
        static AlbatrossValidationSelection()=>EditorApplication.playModeStateChanged+=ModeChanged;
        private static string Hash(string s)
        {using var h=SHA256.Create();return BitConverter.ToString(h.ComputeHash(Encoding.UTF8.GetBytes(s))).Replace("-","").ToLowerInvariant();}
        private static string PathForCheckpoint(int n)=>Path.Combine(directory,"checkpoints",n.ToString("D5")+".txt");
        [MenuItem("GangFight/Entrenamiento/Escoger Albatross con validation y medir test")]
        public static void Start()
        {
            if(EditorApplication.isPlaying || m!=null)throw new InvalidOperationException("Detén Play antes de seleccionar.");
            string path=Path.GetFullPath("results/albatross-validation-selection-v1");
            if(Directory.Exists(path))throw new InvalidOperationException("Se conserva la selección existente.");
            const string from="training/minizero/albatross-expanded-training-v1";
            var previous=JsonUtility.FromJson<ParentManifest>(File.ReadAllText(Path.Combine(from,"run.json")));
            source=Resources.Load<TextAsset>("Policies/MiniZero/V3Selected").text;
            proxy=File.ReadAllText(Path.Combine(from,"proxy-frozen.txt"));parentText=File.ReadAllText(Path.Combine(from,"initial-response.txt"));
            if(!previous.complete || previous.status!="measured" || Hash(source)!=previous.source_sha256 || Hash(proxy)!=previous.proxy_sha256 || Hash(parentText)!=previous.parent_response_sha256)
                throw new InvalidOperationException("Referencias incompatibles con los datos ampliados.");
            for(int i=SceneManager.sceneCount-1;i>=0;i--)
            {var scene=SceneManager.GetSceneAt(i);if(string.IsNullOrEmpty(scene.path))
                {if(scene.isDirty || scene.rootCount!=0 || SceneManager.sceneCount==1)throw new InvalidOperationException("Guarda la escena sin título.");EditorSceneManager.CloseScene(scene,true);}}
            directory=path;Directory.CreateDirectory(path);Directory.CreateDirectory(Path.Combine(path,"checkpoints"));
            m=new Manifest{unity_version=Application.unityVersion,processor=SystemInfo.processorType,
                source_sha256=Hash(source),proxy_sha256=Hash(proxy),parent_sha256=Hash(parentText),expanded_final_sha256=previous.candidate_sha256};
            File.WriteAllText(Path.Combine(path,"source-frozen.txt"),source);File.WriteAllText(Path.Combine(path,"proxy-frozen.txt"),proxy);
            File.WriteAllText(Path.Combine(path,"parent-response.txt"),parentText);
            foreach(string name in new[]{"old-roots.jsonl","new-roots.jsonl"})File.Copy(Path.Combine(from,name),Path.Combine(path,name));
            m.old_roots_sha256=Hash(File.ReadAllText(Path.Combine(path,"old-roots.jsonl")));m.new_roots_sha256=Hash(File.ReadAllText(Path.Combine(path,"new-roots.jsonl")));
            foreach(string name in new[]{"protocol","validation","test"})
            {string suffix=name=="protocol"?"":"-plan";File.Copy("training/minizero/albatross-selection-"+name+".json",Path.Combine(path,name+suffix+".json"));}
            m.protocol_sha256=Hash(File.ReadAllText(Path.Combine(path,"protocol.json")));
            m.validation_plan_sha256=Hash(File.ReadAllText(Path.Combine(path,"validation-plan.json")));
            m.test_plan_sha256=Hash(File.ReadAllText(Path.Combine(path,"test-plan.json")));
            File.WriteAllText(Path.Combine(path,"validation-rounds.jsonl"),"");
            File.WriteAllText(Path.Combine(path,"run.json"),JsonUtility.ToJson(m,true));
            SessionState.SetString(Key+".directory",path);SessionState.SetString(Key+".previous",SceneManager.GetActiveScene().path);
            SessionState.SetBool(Key,true);SessionState.SetBool(Key+".cleanup",true);
            var temporary=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Additive);SceneManager.SetActiveScene(temporary);EditorApplication.EnterPlaymode();
        }
        private static void ModeChanged(PlayModeStateChange state)
        {
            if(state==PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key,false))
            {
                directory=SessionState.GetString(Key+".directory","");m=JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.Combine(directory,"run.json")));
                if(UnityEngine.Object.FindObjectsByType<GangFightGame>(FindObjectsSortMode.None).Length!=0){m.status="error";m.error="Live driver contamination";timer=Stopwatch.StartNew();Stop();return;}
                source=File.ReadAllText(Path.Combine(directory,"source-frozen.txt"));proxy=File.ReadAllText(Path.Combine(directory,"proxy-frozen.txt"));parentText=File.ReadAllText(Path.Combine(directory,"parent-response.txt"));
                baseline=MiniZero.PolicyValueNetwork.Load(source);candidate=MiniZero.TemperatureNetwork.Load(parentText);parent=MiniZero.TemperatureNetwork.Load(parentText);
                candidate.UniformAtZero=false;parent.UniformAtZero=false;fitting=new System.Random(91);oldBank.Clear();newBank.Clear();checkpointTexts.Clear();scores.Clear();selectedText=null;
                LoadRoots("old-roots.jsonl",oldBank,"focused");LoadRoots("new-roots.jsonl",newBank,"replan");
                m.old_states=oldBank.Count;m.new_states=newBank.Count;if(m.old_states!=21 || m.new_states!=28)throw new InvalidOperationException("Incorrect training banks.");
                validation=JsonUtility.FromJson<Plan>(File.ReadAllText(Path.Combine(directory,"validation-plan.json"))).rounds;
                test=JsonUtility.FromJson<Plan>(File.ReadAllText(Path.Combine(directory,"test-plan.json"))).rounds;
                if(validation.Length!=336 || test.Length!=288)throw new InvalidOperationException("Incorrect reserved schedules.");
                timer=Stopwatch.StartNew();SaveCheckpoint(0);Save();EditorApplication.update+=Next;
                UnityEngine.Debug.Log("ALBATROSS_SELECTION_STARTED train then validation selection then sealed test");
            }
            if(state==PlayModeStateChange.EnteredEditMode && SessionState.GetBool(Key+".cleanup",false))
            {
                var previous=SceneManager.GetSceneByPath(SessionState.GetString(Key+".previous",""));if(previous.IsValid())SceneManager.SetActiveScene(previous);
                for(int i=SceneManager.sceneCount-1;i>=0;i--){var scene=SceneManager.GetSceneAt(i);if(previous.IsValid() && string.IsNullOrEmpty(scene.path) && !scene.isDirty && scene.rootCount==0)EditorSceneManager.CloseScene(scene,true);}
                SessionState.SetBool(Key+".cleanup",false);AssetDatabase.Refresh();
            }
        }
        private static void LoadRoots(string file,List<MiniZero.PhysicsLookahead.ResponseRoot> bank,string mode)
        {foreach(string line in File.ReadAllLines(Path.Combine(directory,file)))if(!string.IsNullOrWhiteSpace(line))
            {var root=JsonUtility.FromJson<MiniZero.PhysicsLookahead.ResponseRoot>(line);if(root.continuation_mode==mode){if(root.split!="train")throw new InvalidOperationException("Non-training root in optimizer.");bank.Add(root);}}}
        private static void SaveCheckpoint(int updates)
        {
            string text=MiniZero.AlbatrossSession.Weights(candidate);File.WriteAllText(PathForCheckpoint(updates),text);checkpointTexts.Add(updates,text);
            scores.Add(updates,new Score{updates=updates,sha256=Hash(text)});if(updates==8192)m.last_checkpoint_sha256=Hash(text);
        }
        private static void Save()
        {m.wall_seconds=timer.Elapsed.TotalSeconds;string path=Path.Combine(directory,"run.json");File.WriteAllText(path+".tmp",JsonUtility.ToJson(m,true));File.Replace(path+".tmp",path,null);lastSave=m.wall_seconds;}
        [MenuItem("GangFight/Entrenamiento/Detener seleccion Albatross")]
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
                if(cleanup!=null){if(cleanup.CleanupPending){if(timer.Elapsed.TotalSeconds-cleanupStart>15)throw new TimeoutException("Scene cleanup timeout");return;}cleanup=null;}
                if(m.optimizer_updates<8192){FitBatch();return;}
                if(steps==null && m.validated==validation.Length && !m.selection_sealed){Select();return;}
                if(steps==null)Begin();var watch=Stopwatch.StartNew();bool more=steps.MoveNext();m.max_slice_ms=Math.Max(m.max_slice_ms,watch.Elapsed.TotalMilliseconds);
                if(more){if(timer.Elapsed.TotalSeconds-lastSave>1)Save();return;}Complete();
            }
            catch(Exception e){if(m!=null){m.status="error";m.error=e.ToString();}UnityEngine.Debug.LogException(e);Stop();}
            finally{MiniZero.PlanningVisuals.Restore(old);}
        }
        private static void FitBatch()
        {
            for(int i=0;i<128 && m.optimizer_updates<8192;i++)
            {
                var bank=fitting.Next(2)==0?oldBank:newBank;var root=bank[fitting.Next(bank.Count)];float tau,value;float[] policy;
                if(m.optimizer_updates%4==0){tau=5;value=parent.Predict(root.features,tau,out policy);}
                else{int t=fitting.Next(2);tau=t==0?0:10;value=root.target_values[t];policy=new float[16];Array.Copy(root.target_policies,t*16,policy,0,16);}
                candidate.FitConditioned(root.features,tau,policy,value,.003f);m.optimizer_updates++;
                if(Array.IndexOf(Checkpoints,m.optimizer_updates)>=0)SaveCheckpoint(m.optimizer_updates);
            }
            CheckFrozen();Save();
        }
        private static void Begin()
        {
            bool validating=m.validated<validation.Length;int n=validating?m.validated:m.tested;var plan=validating?validation[n]:test[n];
            string response=validating?checkpointTexts[plan.checkpoint_updates]:plan.variant=="selected"?selectedText:parentText;
            if(!validating)
            {
                if(!m.selection_sealed || Hash(selectedText)!=m.selected_sha256 || Hash(File.ReadAllText(Path.Combine(directory,"selection.json")))!=m.selection_sha256)throw new InvalidOperationException("Test needs sealed weights and selection.");
                if(n==0)
                {
                    var seal=new TestStart{selection_sha256=m.selection_sha256,selected_sha256=m.selected_sha256,validation_sha256=Hash(File.ReadAllText(Path.Combine(directory,"validation-rounds.jsonl"))),test_rounds_before_start=m.tested};
                    WriteNew("test-start.json",JsonUtility.ToJson(seal,true));WriteNew("test-rounds.jsonl","");
                }
            }
            row=new Row{phase=validating?"validation":"test",index=n,variant=plan.variant,opponent=plan.opponent,checkpoint_updates=plan.checkpoint_updates,true_temperature=plan.true_temperature};m.phase=row.phase;
            var session=new MiniZero.AlbatrossSession(source);session.ResumeProxy(proxy,Array.Empty<MiniZero.AlbatrossExample>());session.StartResponse(response);
            var context=new MiniZero.AlbatrossContext(session,"evaluation",plan.true_temperature,"adaptive");
            events=new StreamWriter(new FileStream(Path.Combine(directory,row.phase+"-"+n.ToString("D3")+".jsonl"),FileMode.CreateNew)){AutoFlush=true};
            experiment=new MiniZero.PhysicsLookahead(baseline,plan.seed,plan.seat,"passive",20,events.WriteLine,context);
            steps=experiment.RunSteps(plan.variant=="v3"?"policy":"albatross-policy",false,null,false);
        }
        private static void Complete()
        {
            row.metrics=experiment.Measurement;steps.Dispose();steps=null;events.Dispose();events=null;experiment.Dispose();cleanup=experiment;experiment=null;cleanupStart=timer.Elapsed.TotalSeconds;
            if(row.metrics.gate_failures!=0 || row.metrics.budget_fallbacks!=0 || row.metrics.oracle_evaluations!=0 || row.metrics.albatross_examples!=0)throw new InvalidOperationException("Invalid frozen validation/test duel.");
            File.AppendAllText(Path.Combine(directory,row.phase+"-rounds.jsonl"),JsonUtility.ToJson(row)+"\n");
            if(row.phase=="validation")
            {var score=scores[row.checkpoint_updates];score.rounds++;if(row.metrics.winner==0){score.wins++;score.points+=2;}else if(row.metrics.winner==-1){score.draws++;score.points++;}else score.losses++;m.validated++;}
            else m.tested++;
            CheckFrozen();Save();
            if(m.tested==test.Length){m.status="measured";m.complete=true;Save();UnityEngine.Debug.Log("ALBATROSS_SELECTION_FINISHED selected_updates="+m.selected_updates);Stop();}
        }
        private static void Select()
        {
            Score best=null;var all=new List<Score>();foreach(int step in Checkpoints)
            {var score=scores[step];if(score.rounds!=48)throw new InvalidOperationException("Incomplete validation checkpoint.");all.Add(score);if(best==null || score.points>best.points)best=score;}
            selectedText=checkpointTexts[best.updates];m.selected_updates=best.updates;m.selected_sha256=Hash(selectedText);
            var selection=new Selection{validation_sha256=Hash(File.ReadAllText(Path.Combine(directory,"validation-rounds.jsonl"))),selected_sha256=m.selected_sha256,selected_updates=best.updates,candidates=all.ToArray()};
            WriteNew("selected-response.txt",selectedText);string text=JsonUtility.ToJson(selection,true);WriteNew("selection.json",text);m.selection_sha256=Hash(text);m.selection_sealed=true;CheckFrozen();Save();
            UnityEngine.Debug.Log("ALBATROSS_SELECTED_BY_VALIDATION updates="+m.selected_updates+" points="+best.points+"/96; TEST NOT STARTED");
        }
        private static void WriteNew(string name,string text)
        {using var writer=new StreamWriter(new FileStream(Path.Combine(directory,name),FileMode.CreateNew));writer.Write(text);}
        private static void CheckFrozen()
        {
            if(Hash(MiniZero.AlbatrossSession.Weights(parent))!=m.parent_sha256 || Hash(Resources.Load<TextAsset>("Policies/MiniZero/V3Selected").text)!=m.source_sha256)throw new InvalidOperationException("Frozen parent/source changed.");
            foreach(var item in checkpointTexts)if(Hash(File.ReadAllText(PathForCheckpoint(item.Key)))!=Hash(item.Value))throw new InvalidOperationException("Checkpoint changed.");
            if(m.selection_sealed && (Hash(File.ReadAllText(Path.Combine(directory,"selection.json")))!=m.selection_sha256 || Hash(File.ReadAllText(Path.Combine(directory,"selected-response.txt")))!=m.selected_sha256))throw new InvalidOperationException("Selection changed after sealing.");
        }
    }
}
