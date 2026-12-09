using System;
namespace GangFight.MiniZero
{
    internal sealed class AlphaTempRuntime
    {
        private readonly PolicyValueNetwork proxy;
        private TemperatureEstimator estimator;
        private readonly MacroEvidence evidence=new();
        private float[] previous;
        private int start=-1,lastApplied=-1,skipped;
        internal float Temperature {get;private set;}=5;
        internal int Observations=>estimator.Observations;
        internal AlphaTempRuntime(PolicyValueNetwork proxy){this.proxy=proxy;ResetEstimator();}
        private void ResetEstimator(){estimator=new TemperatureEstimator(AlphaAdaptive.CachedPredictor(proxy),347);Temperature=5;}
        internal float Begin(Arena arena,int slot)
        {
            if(previous!=null&&arena.Tick-start==10)
            {
                int action=evidence.CompletedAction();
                if(action>=0){estimator.ObserveCompleted(previous,action);skipped=0;}
                else if(++skipped>=8){ResetEstimator();skipped=0;}
            }
            Temperature=estimator.Observations>=4?estimator.Estimate():5;
            previous=AlphaObservations.Capture(arena,1-slot,347);start=arena.Tick;lastApplied=-1;evidence.Reset();return Temperature;
        }
        internal void ObserveApplied(Arena arena,int slot)
        {
            int elapsed=arena.Tick-start;
            if(previous==null||elapsed<0||elapsed>=10||elapsed%2!=0||lastApplied==arena.Tick)return;
            var state=MiniZeroBot.CaptureState(arena);int rival=1-slot;
            evidence.Observe(arena.Get(rival).LastCommand,state.Unit(rival),state.Unit(slot));lastApplied=arena.Tick;
        }
    }
}
