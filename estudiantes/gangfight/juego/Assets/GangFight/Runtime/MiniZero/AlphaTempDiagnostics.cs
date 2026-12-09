using System;
using UnityEngine;
namespace GangFight.MiniZero
{
    public static class AlphaTempDiagnostics
    {
        [Serializable] public sealed class Result
        {
            public int seed,seat,winner=-1,self_falls;public string opponent,variant;
            public float seconds;
        }
        [Serializable] private sealed class Event{public string type;public int slot=-1,other=-1;}
        public static Result RunCase(bool candidate,string parentWeights,int seed,int seat,string opponent)
        {
            if(!Application.isPlaying)throw new InvalidOperationException("AlphaTemp diagnostics require Play");
            var result=new Result{seed=seed,seat=seat,opponent=opponent,variant=candidate?"AlphaTemp":"parent"};
            var parent=candidate?null:PolicyValueNetwork.Load(parentWeights);var host=new GameObject("AlphaTemp release test temporary");var old=Physics.simulationMode;bool visuals=PlanningVisuals.Suppress();
            try
            {
                Physics.simulationMode=SimulationMode.Script;
                var options=new RunOptions{Evaluate=true,Seed=seed,SeatOffset=seat,Timeout=30,Brawl=true,ImmediateGripCleanup=true,Roles=new[]{candidate?"alphatemp":"passive",opponent}};
                var arena=new Arena(host.transform,new Vector3(0,0,100),options,0,line=>{var e=JsonUtility.FromJson<Event>(line);if(e.type=="elimination"&&e.slot==0&&e.other==-1)result.self_falls++;});int action=0;
                while(!arena.Finished)
                {
                    int tick=arena.ElapsedTicks;
                    if(candidate)arena.Prepare();else
                    {
                        arena.Prepare(0);var state=MiniZeroBot.CaptureState(arena);
                        if(tick%10==0){parent.Evaluate(state.Features(0),out var p);action=SimultaneousSearch.ArgMax(p);}
                        if(tick%Arena.DecisionPeriod==0)arena.Command(0,FinishingControl.Command(action,state.A,state.B,tick/Arena.DecisionPeriod%5));
                    }
                    arena.Apply(.02f);Physics.Simulate(.02f);for(int slot=0;slot<2;slot++)arena.Get(slot).FlushBrokenGrips();arena.Resolve(.02f);
                }
                result.winner=arena.Winner;result.seconds=arena.ElapsedTicks*.02f;return result;
            }
            finally{UnityEngine.Object.DestroyImmediate(host);Physics.simulationMode=old;PlanningVisuals.Restore(visuals);}
        }
    }
}
