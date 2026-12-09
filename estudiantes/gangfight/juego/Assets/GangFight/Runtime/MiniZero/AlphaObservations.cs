using System;
using System.Collections.Generic;
using UnityEngine;
namespace GangFight.MiniZero
{
    public static class AlphaObservations
    {
        public const int Count=347;
        public static float[] Capture(Arena arena,int slot,int count,int target=-1)
        {
            if(target<0)target=MiniZeroBot.SelectTarget(arena,slot);
            if(target<0)throw new ArgumentException("Alpha needs a living opponent");
            var basic=MiniZeroBot.CapturePair(arena,slot,target).Features(0);
            if(count==24)return basic;
            if(count!=Count)throw new ArgumentException("Alpha observation contract mismatch");
            var values=new List<float>(Count);values.AddRange(basic);
            var own=arena.Get(slot);var rival=arena.Get(target);
            Quaternion view=Quaternion.Inverse(Quaternion.LookRotation(own.Facing,Vector3.up));
            foreach(var f in new[]{own,rival})
            {
                for(int i=0;i<Fighter.BodyCount;i++)
                {
                    var b=f.ReadBody(i);Vector(values,view*(b.Position-f.Position),2);
                    var q=view*b.Rotation;Vector(values,q*Vector3.forward,1);Vector(values,q*Vector3.up,1);
                    Vector(values,view*b.Velocity,16);Vector(values,view*b.AngularVelocity,24);
                }
                for(int i=0;i<Fighter.AttackCount;i++){var a=f.ReadAttack(i);for(int phase=0;phase<4;phase++)values.Add((int)a.Phase==phase?1:0);values.Add(a.Progress);}
            }
            foreach(var f in new[]{own,rival})
            {
                Vector(values,f.Position-arena.Center,arena.HalfSize);Vector(values,f.Velocity,8);values.Add(f.Facing.x);values.Add(f.Facing.z);
                values.AddRange(new[]{f.Upright,B(f.Grounded),B(f.KoTime>0),f.KoFraction,B(f.LeftGrip),B(f.RightGrip),B(f.Lifting),B(f.ArmsRaised),B(f.CanJump),B(f.CanKick),B((f.PreviousButtons&FighterButtons.Jump)!=0),B((f.PreviousButtons&FighterButtons.Kick)!=0),f.HandProgress(0),f.HandProgress(1),B(f.CanPunch(0)),B(f.CanPunch(1)),B(f.CanHeadbutt),f.Stagger,B(f.AirBoostAvailable),B((f.PreviousButtons&FighterButtons.Headbutt)!=0)});
            }
            var props=new List<int>();for(int i=0;i<arena.ObjectCount;i++){var b=arena.ObjectAt(i);if(b&&b.gameObject.activeInHierarchy&&!b.isKinematic)props.Add(i);}
            props.Sort((a,b)=>{int c=(arena.ObjectAt(a).worldCenterOfMass-own.Position).sqrMagnitude.CompareTo((arena.ObjectAt(b).worldCenterOfMass-own.Position).sqrMagnitude);return c!=0?c:a.CompareTo(b);});
            for(int i=0;i<3;i++)
            {
                if(i>=props.Count){for(int n=0;n<13;n++)values.Add(0);continue;}
                int index=props[i];var body=arena.ObjectAt(index);var kind=arena.ObjectKindAt(index);bool held=own.HoldsBody(body),other=arena.HeldByAnother(body,own);
                values.Add(1);Vector(values,view*(body.worldCenterOfMass-own.Position),arena.HalfSize*2);Vector(values,view*(body.linearVelocity-own.Velocity),16);
                values.AddRange(new[]{B(kind==Arena.PropKind.Box),B(kind==Arena.PropKind.Jug),B(kind==Arena.PropKind.Other),B(!held&&!other),B(held),B(other)});
            }
            values.AddRange(new[]{B(own.Holds(rival,0)),B(own.Holds(rival,1)),B(rival.Holds(own,0)),B(rival.Holds(own,1)),B(own.HoldsScenery(0)),B(own.HoldsScenery(1)),B(rival.HoldsScenery(0)),B(rival.HoldsScenery(1))});
            if(values.Count!=Count)throw new InvalidOperationException("Alpha emitted "+values.Count+" observations, expected "+Count);
            for(int i=0;i<values.Count;i++){if(float.IsNaN(values[i])||float.IsInfinity(values[i]))throw new InvalidOperationException("Non-finite Alpha observation");values[i]=Mathf.Clamp(values[i],-1,1);}
            return values.ToArray();
        }
        private static float B(bool value)=>value?1:0;
        private static void Vector(List<float> values,Vector3 v,float scale){values.Add(v.x/scale);values.Add(v.y/scale);values.Add(v.z/scale);}
    }
}
