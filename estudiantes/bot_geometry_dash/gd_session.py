"""Strict request/response session for strict_protocol_v1, sync ON, auto restart OFF."""
import math
from gd_bridge import GDBridgeClient

class ProtocolError(RuntimeError):
    pass

class StrictSession:
    def __init__(self, host='127.0.0.1', port=5555, timeout=10):
        self.client = GDBridgeClient(host=host, port=port, timeout=timeout)
        self.state = None
        self.start_x = None

    def __enter__(self):
        self.connect(); return self

    def __exit__(self, *exc):
        self.close()

    def connect(self):
        if self.state is None:
            self.client.connect()
            self.state = self._recv()

    def close(self):
        self.client.close(); self.state = None; self.start_x = None

    def _recv(self):
        s = self.client.recv_state()
        if s.get('debug_bridge_revision') != 'strict_protocol_v1' or 'attempt_id' not in s:
            raise ProtocolError('Wrong bridge revision: rebuild and install strict_protocol_v1')
        if s.get('debug_sync_mode') is not True or s.get('debug_auto_restart') is not False:
            raise ProtocolError('Set Synchronous Step Mode ON and Instant Auto-Restart OFF')
        if s.get('won') and s.get('dead'):
            raise ProtocolError('Conflicting terminal flags')
        return s

    def reset(self):
        self.connect()
        old = self.state
        self.client.send_action(0, reset=True)
        s = self._recv()
        if (s['attempt_id'] <= old['attempt_id'] or s['step'] != 0 or s['dead'] or s['won'] or s['prev_hold']):
            raise ProtocolError(f'Reset not acknowledged: {s}')
        x = float(s['x'])
        if self.start_x is None:
            self.start_x = x
        if abs(x-self.start_x)>5:
            raise ProtocolError(f'Inconsistent start: {x} vs {self.start_x}')
        self.state = s
        return s

    def step(self, action):
        old = self.state
        if old is None or old['dead'] or old['won']:
            raise ProtocolError('Call reset before step')
        self.client.send_action(action, reset=False)
        s = self._recv()
        self.state = s
        if s['attempt_id'] != old['attempt_id'] or s['step'] != old['step']+1:
            raise ProtocolError(f'Unexpected attempt/step: {old["attempt_id"]}:{old["step"]} -> {s["attempt_id"]}:{s["step"]}')
        if not (s['dead'] or s['won']) and bool(s['prev_hold']) != bool(action):
            raise ProtocolError('Action acknowledgement mismatch')
        if s['won']:
            length = float(s.get('level_length',0))
            if not s.get('debug_pending_won') or not math.isfinite(length) or length <= 0 or float(s['x']) < .95*length:
                raise ProtocolError(f'Suspicious victory: {s}')
        return s
