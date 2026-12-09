"""Offline tests: planner geometry and protocol mock. No Geometry Dash needed."""
import unittest
from gd_planner import plan_jumps, PredictiveExpert, DX, PROFILE, JUMP_TICKS
from gd_session import StrictSession, ProtocolError
from unittest.mock import Mock

class PlannerTests(unittest.TestCase):
    def test_known_layouts(self):
        for centers in ([165,435,525], [555,622.5], [1065,1140], [705,795,915]):
            with self.subTest(centers=centers):
                plan=plan_jumps(0,centers)
                self.assertIsNotNone(plan)
                self.assertTrue(all(b-a>=DX*JUMP_TICKS-1e-6 for a,b in zip(plan,plan[1:])))
                for i in range(int((max(centers)+50)/DX)):
                    x=i*DX
                    if any(abs(x-c)<=18.5 for c in centers):
                        age=[round((x-j)/DX) for j in plan if j<=x+1e-7 and x-j<=JUMP_TICKS*DX+1e-7]
                        self.assertTrue(age and PROFILE[age[-1]]>=22.)
    def test_no_plan(self):
        self.assertIsNone(plan_jumps(0,[1]))
    def test_receding_horizon(self):
        for centers in ([165,435,525], [195,555,622.5,885,952.5], [105,315,405,705,795,915,1335,1410]):
            expert=PredictiveExpert(); age=0
            for i in range(int((max(centers)+100)/DX)):
                x=i*DX; h=float(PROFILE[age]); ground=age==0
                self.assertFalse(any(abs(x-c)<=18.5 and h<22 for c in centers))
                obs={'x':x,'y':105+h,'on_ground':ground,'speed':.9,'mode':'cubo','objects':[[c-x,-h,6,12,2,2] for c in centers if -60<=c-x<=600]}
                a=expert.action(obs)
                if ground and a: age=1
                elif not ground: age=(age+1)%JUMP_TICKS

def state(a,s,**kw):
    return dict(debug_bridge_revision='strict_protocol_v1',debug_sync_mode=True,debug_auto_restart=False,attempt_id=a,step=s,x=0.,dead=False,won=False,prev_hold=False,**kw)

class ProtocolTests(unittest.TestCase):
    def make(self,*states):
        session=StrictSession(); session.client=Mock(); session.client.recv_state.side_effect=states
        return session
    def test_reset_death_reset_win(self):
        a=state(1,8); b=state(2,0); c=state(2,1); c['dead']=True
        d=state(3,0); e=state(3,1); e.update(won=True,x=100,level_length=100,debug_pending_won=True)
        s=self.make(a,b,c,d,e); self.assertEqual(s.reset(),b); self.assertTrue(s.step(0)['dead']); self.assertEqual(s.reset(),d); self.assertTrue(s.step(1)['won'])
        self.assertEqual([x.kwargs['reset'] for x in s.client.send_action.call_args_list],[True,False,True,False])
    def test_unexpected_reset(self):
        s=self.make(state(1,8),state(2,0),state(3,0));s.reset()
        with self.assertRaises(ProtocolError):s.step(0)
    def test_false_win(self):
        bad=state(2,1);bad.update(won=True,x=20,level_length=100,debug_pending_won=True)
        s=self.make(state(1,8),state(2,0),bad);s.reset()
        with self.assertRaises(ProtocolError):s.step(0)
    def test_wrong_revision(self):
        bad=state(1,0);bad['debug_bridge_revision']='death_fix_v2';s=self.make(bad)
        with self.assertRaises(ProtocolError):s.reset()

if __name__=='__main__':unittest.main()
