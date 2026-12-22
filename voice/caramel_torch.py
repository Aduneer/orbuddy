"""Caramel-2 in PyTorch, so it runs on an NVIDIA card on Windows itself, without WSL.

This is a port of Caramel-2's own code (caramel.py, for Apple's MLX) by Cloudy, https://cloudy.so,
https://github.com/naklecha/caramel-2: Copyright 2026 Cloudy Softwares Inc., Apache License 2.0; its LICENSE and
NOTICE are in caramel/ next to this file. Changed: rewritten for PyTorch, only what server.py needs (one take,
streamed), the memory of what was said (the KV cache) is written in place, and lengths are never padded.
Same weights, same numbers: with the same noise it says the same thing.
"""

import json
import math
import re
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from safetensors.torch import load_file
from tokenizers import Tokenizer

STYLES = {
    "normal": "",
    "thinking": "thoughtful and warm, speaking clearly with little pauses",
    "happy": "warm, smiling, cheerful tone",
    "excited": "joyful, warm and animated, speaking clearly at an easy pace",
    "serious": "serious, lower pitched, slow and restrained",
    "shout": "shouting loudly, projecting the voice over a long distance",
}
BOS, AUDIO_START = 1, 101
PAUSES = {"<p:200>": 73442, "<p:500>": 73443, "<p:900>": 73444}
PAUSE = re.compile("(" + "|".join(map(re.escape, PAUSES)) + ")")
LOW, HIGH = 1.25, 1.80              # how firmly it follows the text, from the first step to the last (cosine125_180)
DTYPE = torch.bfloat16


class Rope:
    """Where a word stands, turned into angles."""

    def __init__(self, dim, b, length, device):
        factor = math.sqrt(1.0 + math.log(b["max_pos"] / b["rope_orig_max_pos"]) / math.log(b["rope_orig_max_pos"]))
        ext = np.array(b["rope_long_factor"] if b["max_pos"] > b["rope_orig_max_pos"] else b["rope_short_factor"], np.float32)
        inv = 1.0 / (b["rope_theta"] ** (np.arange(0, dim, 2, dtype=np.float32) / dim))
        a = np.outer(np.arange(length, dtype=np.float32), 1.0 / ext) * inv
        a = np.concatenate([a, a], axis=-1)
        self.cos = torch.tensor(np.cos(a) * factor, dtype=torch.float32, device=device)
        self.sin = torch.tensor(np.sin(a) * factor, dtype=torch.float32, device=device)

    def turn(self, x, at):
        half = x.shape[-1] // 2
        f = x.float()
        cos, sin = self.cos[at:at + x.shape[2]], self.sin[at:at + x.shape[2]]
        return (f * cos + torch.cat([-f[..., half:], f[..., :half]], -1) * sin).to(x.dtype)


class Stack:
    """Transformer layers. w: the weights by name; pre: this stack's part of them."""

    def __init__(self, w, pre, layers, heads, kv_heads, dim, eps, rope=None):
        self.heads, self.kv, self.dim, self.eps, self.rope = heads, kv_heads, dim, eps, rope
        self.sizes = [heads * dim, kv_heads * dim, kv_heads * dim]
        self.layers = []
        for i in range(layers):
            p = f"{pre}layers.{i}."
            self.layers.append((
                w[p + "input_layernorm.weight"],
                torch.cat([w.pop(f"{p}self_attn.{k}_proj.weight") for k in "qkv"]),
                w[p + "self_attn.o_proj.weight"],
                w[p + "post_attention_layernorm.weight"],
                torch.cat([w.pop(f"{p}mlp.{k}_proj.weight") for k in ("gate", "up")]),
                w[p + "mlp.down_proj.weight"]))
        self.norm = w[pre + "norm.weight"]

    def rms(self, x, scale):
        f = x.float()
        return (f * torch.rsqrt(f.pow(2).mean(-1, keepdim=True) + self.eps) * scale).to(x.dtype)

    def __call__(self, x, cache=None, at=0):
        """cache: [(k, v)] with room for what's to come; x is what comes from `at` on. None: x sees all of itself."""
        B, L, _ = x.shape
        mask = None
        if cache is not None and L > 1:
            mask = torch.ones(L, at + L, dtype=torch.bool, device=x.device).tril(at)
        for i, (n1, qkv, o, n2, gate_up, down) in enumerate(self.layers):
            q, k, v = F.linear(self.rms(x, n1), qkv).split(self.sizes, -1)
            q = q.view(B, L, self.heads, self.dim).transpose(1, 2)
            k = k.view(B, L, self.kv, self.dim).transpose(1, 2)
            v = v.view(B, L, self.kv, self.dim).transpose(1, 2)
            if self.rope is not None:
                q, k = self.rope.turn(q, at), self.rope.turn(k, at)
            if cache is not None:
                ck, cv = cache[i]
                ck[:, :, at:at + L], cv[:, :, at:at + L] = k, v
                k, v = ck[:, :, :at + L], cv[:, :, :at + L]
            n = self.heads // self.kv           # each key and value serves n heads
            T = k.shape[2]
            k = k[:, :, None].expand(B, self.kv, n, T, self.dim).reshape(B, self.heads, T, self.dim)
            v = v[:, :, None].expand(B, self.kv, n, T, self.dim).reshape(B, self.heads, T, self.dim)
            h = F.scaled_dot_product_attention(q, k, v, attn_mask=mask)
            x = x + F.linear(h.transpose(1, 2).reshape(B, L, -1), o)
            g, u = F.linear(self.rms(x, n2), gate_up).chunk(2, -1)
            x = x + F.linear(F.silu(g) * u, down)
        return self.rms(x, self.norm)


class Vocoder:
    """Turns what the model imagines into sound, piece by piece: `state` carries each layer's past."""

    def __init__(self, path, rates, device):
        s = {k: v.float().to(device) for k, v in load_file(str(path)).items()}
        conv = lambda n: s[n].permute(0, 2, 1).contiguous()             # noqa: E731  (out, width, in) -> (out, in, width)
        line = lambda n: s[n].reshape(1, -1, 1)                         # noqa: E731  one number per channel
        self.first = (conv("in0.w"), s["in0.b"], s["in0.w"].shape[0]), (conv("in1.w"), s["in1.b"])
        self.blocks = []
        for b, stride in enumerate(rates):
            p = f"b{b}."
            units = [(line(f"{p}r{r}.a0"), conv(f"{p}r{r}.w1"), s[f"{p}r{r}.b1"], dil,
                      line(f"{p}r{r}.a2"), conv(f"{p}r{r}.w3"), s[f"{p}r{r}.b3"]) for r, dil in enumerate((1, 3, 9))]
            self.blocks.append((line(p + "sr_scale"), line(p + "sr_bias"), line(p + "up_a"),
                                s[p + "up_w"].permute(2, 0, 1).contiguous(), line(p + "up_b"),
                                stride, math.ceil(stride / 2) * 2 - stride % 2, units))
        self.last = line("out.a"), conv("out.w"), s["out.b"]

    @staticmethod
    def snake(x, a):
        return x + torch.sin(a * x).square() / (a + 1e-9)

    @torch.inference_mode()
    def decode(self, latents, state):
        def causal(key, x, w, b, pad, groups=1, dil=1):
            x = torch.cat([state[key], x], 2) if key in state else F.pad(x, (pad, 0))
            state[key] = x[:, :, -pad:]
            return F.conv1d(x, w, b, dilation=dil, groups=groups)

        (w0, b0, g0), (w1, b1) = self.first
        x = F.conv1d(causal("in", latents.float().transpose(1, 2), w0, b0, 6, g0), w1, b1)
        for i, (scale, bias, a, up, up_b, stride, trim, units) in enumerate(self.blocks):
            x = F.conv_transpose1d(self.snake(x * scale + bias, a), up, stride=stride)
            if trim:                                    # each piece runs on into the next one: added up there
                x, tail = x[:, :, :-trim], x[:, :, -trim:]
                if i in state:
                    x = torch.cat([x[:, :, :trim] + state[i], x[:, :, trim:]], 2)
                state[i] = tail
            x = x + up_b
            for j, (a0, w1, b1, dil, a2, w3, b3) in enumerate(units):
                y = causal((i, j), self.snake(x, a0), w1, b1, 6 * dil, w1.shape[0], dil)
                x = x + F.conv1d(self.snake(y, a2), w3, b3)
        a, w, b = self.last
        return torch.tanh(causal("out", self.snake(x, a), w, b, 6))[0, 0].float().cpu().numpy()


class CaramelEngine:
    def __init__(self, weights, device="cuda"):
        weights = Path(weights)
        self.cfg = c = json.loads((weights / "config.json").read_text(encoding="utf-8"))
        b, enc, flow = c["backbone"], c["encoder"], c["flow"]
        self.device, self.patch, self.feat = device, c["patch_size"], c["feat_dim"]
        self.tokens = Tokenizer.from_file(str(weights / "tokenizer.json"))
        raw = load_file(str(weights / "voices.safetensors"), device=device)
        self.voices = {v: {k: raw[f"{v}.{k}"].to(DTYPE) for k in ("bk", "bv", "rk", "rv")}
                       for v in ("caramel-2-female", "caramel-2-male")}
        w = {k.removeprefix("feat_decoder."): v.to(DTYPE) for k, v in load_file(str(weights / "model.safetensors"), device=device).items()}
        self.w = w
        rope, near = Rope(b["head_dim"], b, c["max_length"], device), Rope(flow["head_dim"], b, 64, device)
        kv, eps = b["num_kv_heads"], b["rms_eps"]
        self.base = Stack(w, "base_lm.", b["num_layers"], b["num_heads"], kv, b["head_dim"], eps, rope)
        self.residual = Stack(w, "residual_lm.", b["residual_layers"], b["num_heads"], kv, b["head_dim"], eps,
                              None if b["residual_no_rope"] else rope)
        self.encoder = Stack(w, "feat_encoder.encoder.", enc["num_layers"], enc["num_heads"], kv, enc["head_dim"], eps, near)
        self.decoder = Stack(w, "estimator.decoder.", flow["num_layers"], flow["num_heads"], kv, flow["head_dim"], eps, near)
        self.schedules, self.graphs = {}, {}
        self.vocoder = Vocoder(weights / "vocoder.safetensors", c["vocoder_rates"], device)

    def lin(self, name, x):
        return F.linear(x, self.w[name + ".weight"], self.w.get(name + ".bias"))

    def encode(self, text):
        ids = [BOS]
        for part in PAUSE.split(re.sub(r"\s+", " ", text.strip())):
            if part in PAUSES:
                ids.append(PAUSES[part])
            elif part.strip():
                ids += self.tokens.encode(part.strip(), add_special_tokens=False).ids
        return ids + [AUDIO_START]

    def schedule(self, steps):
        """For each step from noise to speech: how far, how firmly, and the time as the model wants it."""
        if steps not in self.schedules:
            t = np.linspace(1.0, 0.0, steps + 1, dtype=np.float32)
            t = t + (np.cos(math.pi / 2.0 * t) - 1.0 + t)
            zero = max(1, int((steps + 1) * 0.04))
            n = steps - zero
            firm = [0.0] * zero + [LOW + (HIGH - LOW) * (1.0 - math.cos(math.pi * i / max(1, n - 1))) / 2.0 for i in range(n)]
            half = self.cfg["flow"]["hidden_size"] // 2
            freq = np.exp(np.arange(half, dtype=np.float32) * -(math.log(10000.0) / (half - 1)))

            def emb(name, v):
                a = 1000.0 * float(v) * freq
                e = torch.tensor(np.concatenate([np.sin(a), np.cos(a)])[None], dtype=DTYPE, device=self.device)
                return self.lin(f"estimator.{name}.linear_2", F.silu(self.lin(f"estimator.{name}.linear_1", e)))
            still = emb("delta_time_mlp", 0.0)
            self.schedules[steps] = [(float(t[i] - t[i + 1]), float(firm[i]), (emb("time_mlp", t[i]) + still)[:, None])
                                     for i in range(zero, steps)]
        return self.schedules[steps]

    def quantize(self, x):
        s = float(self.cfg["fsq_scale"])
        return self.lin("fsq_layer.out_proj", torch.round(torch.tanh(self.lin("fsq_layer.in_proj", x)) * s) / s)

    def hear(self, patch):
        """What it just said, as one thing for the language model."""
        h = self.lin("feat_encoder.in_proj", patch)
        h = torch.cat([self.w["feat_encoder.special_token"].view(1, 1, -1), h], 1)
        return self.lin("enc_to_lm_proj", self.encoder(h)[:, :1])

    def imagine(self, h, r, before, x, steps):
        """From noise to 0.16 s of speech, and what the language model hears of it."""
        mu = torch.cat([self.lin("lm_to_dit_proj", h), self.lin("res_to_dit_proj", r)], 1)
        mu = torch.cat([mu, torch.zeros_like(mu)])                  # with the text, and without
        cond = self.lin("estimator.cond_proj", before).expand(2, -1, -1)
        for dt, firm, time in self.schedule(steps):
            seq = torch.cat([mu, time.expand(2, -1, -1), cond, self.lin("estimator.in_proj", x).expand(2, -1, -1)], 1)
            vel = self.lin("estimator.out_proj", self.decoder(seq)[:, -self.patch:])
            yes, no = vel[:1], vel[1:]
            a, b = yes.float(), no.float()
            ground = no * ((a * b).sum() / (b.square().sum() + 1e-8)).to(DTYPE)
            x = x - dt * (ground + (firm * (yes - ground).float()).to(DTYPE))
        done = self.lin("stop_head", F.silu(self.lin("stop_proj", h[:, 0]))).argmax(-1)
        return x, self.hear(x), done

    def imagined(self, *now, steps):
        """imagine(), recorded once and then played back by the card as one job. Handed over piece by piece,
        its ~3000 small ones kept the card waiting: 0.7x real time instead of what it can do."""
        if steps not in self.graphs:
            takes = [torch.zeros_like(t) for t in now]
            self.schedule(steps)
            for _ in range(2):
                self.imagine(*takes, steps)
            g = torch.cuda.CUDAGraph()
            with torch.cuda.graph(g):
                gives = self.imagine(*takes, steps)
            self.graphs[steps] = g, takes, gives
        g, takes, gives = self.graphs[steps]
        for a, b in zip(takes, now):
            a.copy_(b)
        g.replay()
        return [t.clone() for t in gives]

    @torch.inference_mode()
    def _patches(self, text, voice, seed, steps, style, _schedule=None, noise=None):
        """0.16 s of speech at a time, as the vocoder takes it."""
        ids = self.encode(f"({STYLES[style]}){text}" if STYLES[style] else text)
        v = self.voices[voice]
        was, start = v["bk"].shape[3], v["bk"].shape[3] + len(ids)
        most = max(1, min(6 * (len(ids) - 1) + 10, 4096, self.cfg["max_length"] - start - 1))

        def room(k, val):
            out = []
            for i in range(k.shape[0]):
                pair = [torch.zeros(1, k.shape[2], start + most, k.shape[4], dtype=DTYPE, device=self.device) for _ in range(2)]
                pair[0][:, :, :was], pair[1][:, :, :was] = k[i], val[i]
                out.append(pair)
            return out
        base, res = room(v["bk"], v["bv"]), room(v["rk"], v["rv"])
        h = self.base(F.embedding(torch.tensor([ids], device=self.device), self.w["base_lm.embed_tokens.weight"]), base, was)
        r = self.residual(self.lin("fusion_concat_proj", torch.cat([h, torch.zeros_like(h)], -1)), res, was)
        h, r = h[:, -1:], r[:, -1:]
        before = torch.zeros(1, self.patch, self.feat, dtype=DTYPE, device=self.device)
        if noise is None:
            g = torch.Generator(self.device).manual_seed(int(seed))
            noise = torch.randn((most, 1, self.patch, self.feat), generator=g, device=self.device, dtype=torch.float32)
        for i in range(most):
            x, heard, done = self.imagined(h, r, before, noise[i].to(DTYPE), steps=steps)
            h = self.quantize(self.base(heard, base, start + i))
            r = self.residual(self.lin("fusion_concat_proj", torch.cat([h, heard], -1)), res, start + i)
            before = x
            yield x
            if i > 2 and int(done):
                return
