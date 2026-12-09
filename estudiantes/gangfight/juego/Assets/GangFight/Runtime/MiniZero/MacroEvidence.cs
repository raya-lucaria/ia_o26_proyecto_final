using System;
namespace GangFight.MiniZero
{
    // Infer labels only for completed command sequences that match exactly one of Alpha's macros.
    // Unsupported or ambiguous native controls never become invented action labels.
    public sealed class MacroEvidence
    {
        private readonly bool[] possible=new bool[16];
        private int count;
        public MacroEvidence(){Reset();}
        public void Reset(){for(int a=0;a<16;a++)possible[a]=true;count=0;}
        public void Observe(FighterCommand actual,DuelUnit own,DuelUnit other)
        {
            if(count>=5)throw new InvalidOperationException("Macro already complete");
            for(int a=0;a<16;a++)if(possible[a])
            {var expected=FinishingControl.Command(a,own,other,count);possible[a]=actual.X==expected.X&&actual.Z==expected.Z&&actual.Buttons==expected.Buttons;}
            count++;
        }
        public int CompletedAction()
        {
            if(count!=5)return -1;int result=-1;
            for(int a=0;a<16;a++)if(possible[a]){if(result>=0)return -1;result=a;}
            return result;
        }
    }
}
