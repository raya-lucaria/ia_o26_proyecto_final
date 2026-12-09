using System;
using System.Collections.Generic;
namespace GangFight.MiniZero
{
    public static class AlphaAdaptive
    {
        public static float[] Condition(float[] observation,float tau)
        {
            if(observation.Length!=347||float.IsNaN(tau)||tau<0||tau>10)throw new ArgumentException("Invalid adaptive observation");
            var result=new float[348];Array.Copy(observation,result,347);result[347]=tau/10;return result;
        }
        public static float[] Proxy(PolicyValueNetwork proxy,float[] observation,float tau)
        {
            if(proxy.FeatureCount!=347||float.IsNaN(tau)||tau<0||tau>10)throw new ArgumentException("Invalid proxy");
            proxy.Evaluate(observation,out var p);var logits=new float[16];for(int a=0;a<16;a++)logits[a]=(float)Math.Log(Math.Max(1e-8f,p[a]));
            return AlbatrossMath.Softmax(logits,tau/5);
        }
        public static Func<float[],float,float[]> CachedPredictor(PolicyValueNetwork proxy)
        {
            var cache=new Dictionary<float[],float[]>();
            return (observation,tau)=>
            {
                if(float.IsNaN(tau)||tau<0||tau>10)throw new ArgumentException("Invalid temperature");
                if(!cache.TryGetValue(observation,out var logits))
                {
                    proxy.Evaluate(observation,out var p);logits=new float[16];for(int a=0;a<16;a++)logits[a]=(float)Math.Log(Math.Max(1e-8f,p[a]));
                    if(cache.Count>=64)cache.Clear();
                    cache.Add(observation,logits);
                }
                return AlbatrossMath.Softmax(logits,tau/5);
            };
        }
        public static float Evaluate(PolicyValueNetwork response,Arena arena,float tau,out float[] p)
        {
            var f=AlphaObservations.Capture(arena,0,response.FeatureCount==24?24:347);
            return response.Evaluate(response.FeatureCount==348?Condition(f,tau):f,out p);
        }
    }
}
