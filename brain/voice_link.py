"""Hearing in a Discord voice channel: discord.py can speak there but not listen.

`Voice` is discord.py's VoiceClient plus two things:

- The end-to-end encryption (DAVE) kept in step with davey 0.2, the only version built for
  Python 3.15. discord.py 2.7.1 was written for 0.1, where processing a commit switched the
  keys by itself; since 0.2 a switch is prepared and then executed (`Ws`, `State`). Without
  that nothing can be encrypted or read, from the first moment or after someone joins.
- Listening (`listen`): the packets of the people `who` allows, taken out of the transport
  encryption, then DAVE, then Opus, into 16 kHz mono (`Ear`). Everyone else's stay encrypted:
  they're dropped before they're ever decoded.

Packets stop while someone is silent, so `Ear.read` fills the gaps: what listens gets sound
at the speed of the clock, like from a microphone."""

import logging
import struct
import threading
import time

import davey
import nacl.secret
import numpy as np
from discord import VoiceClient, opus
from discord.gateway import DiscordVoiceWebSocket
from discord.voice_state import ConnectionFlowState, VoiceConnectionState
from discord.utils import MISSING

log = logging.getLogger("brain")
RATE = 16000
SILENCE = b"\xf8\xff\xfe"           # Opus silence: sent a few times when someone stops, never encrypted
TAPS = np.sinc(np.arange(-24, 25) / 3) * np.hamming(49)       # nothing above 8 kHz folds back
TAPS = (TAPS / TAPS.sum()).astype(np.float32)


class Ws(DiscordVoiceWebSocket):
    async def received_message(self, msg):
        op, d, state = msg["op"], msg.get("d") or {}, self._connection
        if op == self.SPEAKING and "user_id" in d:
            state.voice_client.speaks(int(d["user_id"]), int(d["ssrc"]))
        elif op == self.DAVE_PREPARE_TRANSITION and state.dave_session and d.get("protocol_version") == 0:
            state.dave_session.prepare_transition(d["transition_id"], 0)
        await super().received_message(msg)

    async def received_binary_message(self, msg):
        op, state = msg[2], self._connection
        if op not in (self.MLS_ANNOUNCE_COMMIT_TRANSITION, self.MLS_WELCOME) or state.dave_session is None:
            return await super().received_binary_message(msg)
        self.seq_ack = struct.unpack_from(">H", msg, 0)[0]
        ident, dave = struct.unpack_from(">H", msg, 3)[0], state.dave_session
        try:
            if op == self.MLS_WELCOME:
                dave.process_welcome(msg[5:])
            elif not dave.process_commit(msg[5:]):
                return                          # not for a group we're in
            dave.prepare_transition(ident, dave.protocol_version)        # 0: in use right away
            if ident:
                state.dave_pending_transitions[ident] = state.dave_protocol_version
                await self.send_transition_ready(ident)
        except Exception as e:
            log.info("discord voice: a key change failed (%s), starting over", type(e).__name__)
            await state._recover_from_invalid_commit(ident)


class State(VoiceConnectionState):
    async def _connect_websocket(self, resume):
        ws = await Ws.from_connection_state(self, resume=resume, hook=self.hook,
                                            seq_ack=-1 if self.ws is MISSING else self.ws.seq_ack)
        self.state = ConnectionFlowState.websocket_connected
        return ws

    async def _execute_transition(self, transition_id):
        if transition_id and transition_id in self.dave_pending_transitions and self.dave_session:
            try:
                self.dave_session.execute_transition(transition_id)
            except Exception as e:
                log.info("discord voice: couldn't switch keys (%s)", type(e).__name__)
        await super()._execute_transition(transition_id)


class Ear:
    """One person's sound: Opus packets in (any thread), 16 kHz mono floats out. Packets come
    unevenly, so it holds back the first 80 ms of what they say: handed out as they came, every
    late one left a hole in the middle of a word ("hello buddy" was heard as "all right")."""
    LEAD = RATE * 8 // 100
    MOST = RATE * 5                  # never further behind than this

    def __init__(self):
        self.dec, self.lock = opus.Decoder(), threading.Lock()
        self.seq, self.tail, self.odd = None, np.zeros(48, np.float32), 0
        self.at, self.on = -9.0, False           # when the last packet came; whether it's handing out
        self.buf, self.packets, self.lost = np.zeros(0, np.float32), 0, 0

    def put(self, seq, packet):
        with self.lock:
            gap = 0 if self.seq is None else (seq - self.seq - 1) & 0xFFFF
            if gap > 0x8000:
                return                              # late, or twice
            pcm = []
            fresh, self.at = time.monotonic() - self.at > 0.2, time.monotonic()
            if 0 < gap <= 5 and not fresh:                        # a few lost on the way: the decoder bridges them
                pcm = [self.dec.decode(None, fec=False) for _ in range(gap)]
                self.lost += gap
            self.seq = seq
            pcm.append(self.dec.decode(packet, fec=False))
            self.packets += 1
            self.buf = np.concatenate([self.buf, self.down(b"".join(pcm))])[-self.MOST:]

    def skip(self, seq):
        """A packet with no sound in it: counted, so it isn't taken for a lost one."""
        with self.lock:
            if self.seq is not None and seq == (self.seq + 1) & 0xFFFF:
                self.seq = seq

    def down(self, pcm):
        """48 kHz stereo to 16 kHz mono, seamless from one packet to the next."""
        a = np.frombuffer(pcm, "<i2").astype(np.float32).reshape(-1, 2).mean(axis=1) / 32768
        full = np.concatenate([self.tail, a])
        self.tail = full[-48:]
        out = np.convolve(full, TAPS, "valid")
        got = out[self.odd::3]
        self.odd = (self.odd - len(out)) % 3
        return got.astype(np.float32)

    def read(self, n):
        """n samples: what has come, then silence."""
        with self.lock:
            if not self.on:
                self.on = len(self.buf) >= max(self.LEAD, n * 3 // 2) or len(self.buf) > 0 and time.monotonic() - self.at > 0.1
                if not self.on:
                    return np.zeros(n, np.float32)
            got, self.buf = self.buf[:n], self.buf[n:]
            self.on = len(got) == n
        return got if len(got) == n else np.concatenate([got, np.zeros(n - len(got), np.float32)])


class Voice(VoiceClient):
    """Use it with channel.connect(cls=Voice), then listen()."""

    def __init__(self, client, channel):
        self.ears, self.by_ssrc, self.who = {}, {}, lambda user: False
        self.stats = {"packets": 0, "transport": 0, "dave": 0, "opus": 0}       # the last three: failures
        self.odd = []                                    # what those were: (length, first byte, why), the first few
        super().__init__(client, channel)

    def create_connection_state(self):
        return State(self)

    def speaks(self, user, ssrc):
        self.by_ssrc[ssrc] = user

    def listen(self, who):
        """who(user id): whether to hear them. Their Ear is `ear(user)`."""
        self.who = who
        self._connection.add_socket_listener(self.packet)

    def ear(self, user):
        return self.ears.setdefault(user, Ear())

    def packet(self, data):
        """One packet off the socket (its reader's thread)."""
        if len(data) < 32 or data[0] >> 6 != 2 or data[1] & 0x7F != 0x78:
            return                                       # not sound: RTCP, keep-alives
        seq, ssrc = struct.unpack_from(">H", data, 2)[0], struct.unpack_from(">I", data, 8)[0]
        user = self.by_ssrc.get(ssrc)
        if user is not None and not self.who(user):
            return
        self.stats["packets"] += 1
        try:
            frame = self.transport(data)
        except Exception:
            self.stats["transport"] += 1
            return
        if not frame:                             # only padding: a test of the line, no sound in it
            if user in self.ears:
                self.ears[user].skip(seq)
            return
        if user is None:
            user = self.whose(frame)              # they were already talking when it joined
            if user is None:
                return
            self.speaks(user, ssrc)
        dave = self._connection.dave_session
        if dave and self._connection.dave_protocol_version and frame != SILENCE:
            try:
                frame = dave.decrypt(user, davey.MediaType.audio, frame)
            except Exception as e:
                self.stats["dave"] += 1                  # a moment around a key change
                if len(self.odd) < 12:
                    self.odd.append((len(frame), frame[0], str(e)[:60]))
                return
        try:
            self.ear(user).put(seq, frame)
        except Exception:
            self.stats["opus"] += 1

    def whose(self, frame):
        """Someone allowed whose key fits: nobody has said whose sound this is yet."""
        dave = self._connection.dave_session
        if not dave or not self._connection.dave_protocol_version or frame == SILENCE:
            return None
        for user in list(dave.get_user_ids()):
            if self.who(user) and not dave.can_passthrough(user):
                try:
                    dave.decrypt(user, davey.MediaType.audio, frame)
                    return user
                except Exception:
                    pass
        return None

    def transport(self, data):
        """Out of the transport encryption (aead_xchacha20_poly1305_rtpsize), without the RTP extras."""
        if self.mode != "aead_xchacha20_poly1305_rtpsize":
            raise ValueError(self.mode)
        more = data[0] & 0x10                           # an extension: its header is in the clear, the rest isn't
        head = 12 + 4 * (data[0] & 0x0F) + (4 if more else 0)
        frame = nacl.secret.Aead(bytes(self.secret_key)).decrypt(data[head:-4], data[:head], data[-4:] + bytes(20))
        if more:
            frame = frame[4 * struct.unpack_from(">H", data, head - 2)[0]:]
        if data[0] & 0x20 and frame:                    # padding: its length is the last byte
            frame = frame[:-frame[-1]]
        return frame
