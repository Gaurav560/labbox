/*
 * Jarvis's voice processing (owner, 28 November: "i like the verse cinematic and verse ai system"). OpenAI's realtime
 * voice comes over WebRTC; before the learner hears it, the browser mixes it the way the audition did with ffmpeg
 * (tools/jarvis_voice_fx.py): a lower, larger voice, a film-style mix, and either a large quiet room ("cinematic") or
 * a doubled, slightly metallic voice heard through room speakers ("ai-system"). Only the sound is processed: the words
 * and the voice are OpenAI's; no other speech provider is involved (specs/jarvis-realtime.md, section 1).
 *
 * The same chain renders offline (OfflineAudioContext), which is how it is checked against the audition's clips.
 */

export type VoiceFx = "off" | "cinematic" | "ai-system";
export const VOICE_FX: { id: VoiceFx; title: string; help: string }[] = [
  { id: "cinematic", title: "Cinematic", help: "Deeper and fuller, in a large quiet room." },
  { id: "ai-system", title: "AI system", help: "Doubled, with a faint metallic edge, as if from room speakers." },
  { id: "off", title: "Natural", help: "The voice as OpenAI makes it, no processing." },
];

const WORKLET_URL = "/jarvis-pitch.worklet.js";
const loaded = new WeakSet<BaseAudioContext>();

async function pitch(ctx: BaseAudioContext, ratio: number): Promise<AudioNode> {
  if (!loaded.has(ctx)) {
    await ctx.audioWorklet.addModule(WORKLET_URL);
    loaded.add(ctx);
  }
  const node = new AudioWorkletNode(ctx, "jarvis-pitch", {
    numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [1], channelCount: 1, channelCountMode: "explicit",
  });
  node.parameters.get("ratio")!.value = ratio;
  return node;
}

function biquad(ctx: BaseAudioContext, type: BiquadFilterType, frequency: number, gain = 0, q = 0.707): BiquadFilterNode {
  const f = ctx.createBiquadFilter();
  f.type = type;
  f.frequency.value = frequency;
  f.gain.value = gain;
  f.Q.value = q;
  return f;
}

function gainNode(ctx: BaseAudioContext, value: number): GainNode {
  const g = ctx.createGain();
  g.gain.value = value;
  return g;
}

function series(nodes: AudioNode[]): [AudioNode, AudioNode] {
  for (let i = 0; i + 1 < nodes.length; i++) nodes[i].connect(nodes[i + 1]);
  return [nodes[0], nodes[nodes.length - 1]];
}

/* The audition's STUDIO: warmth, less mud, presence, air, gentle compression. */
function studio(ctx: BaseAudioContext): [AudioNode, AudioNode] {
  const comp = ctx.createDynamicsCompressor();
  comp.threshold.value = -20;
  comp.ratio.value = 3;
  comp.knee.value = 6;
  comp.attack.value = 0.008;
  comp.release.value = 0.12;
  return series([
    biquad(ctx, "highpass", 70), biquad(ctx, "lowshelf", 160, 3), biquad(ctx, "peaking", 350, -2.5, 1.2),
    biquad(ctx, "peaking", 3500, 2.5, 1.0), biquad(ctx, "highshelf", 10000, 1.5), comp, gainNode(ctx, 1.26),
  ]);
}

/* Early reflections: the dry sound plus a few short, quiet copies (no echo tail). */
function taps(ctx: BaseAudioContext, ms: number[], gains: number[]): [AudioNode, AudioNode] {
  const input = gainNode(ctx, 1), output = gainNode(ctx, 1);
  input.connect(output);
  ms.forEach((m, i) => {
    const d = ctx.createDelay(1);
    d.delayTime.value = m / 1000;
    const g = gainNode(ctx, gains[i]);
    input.connect(d).connect(g).connect(output);
  });
  return [input, output];
}

/* A chorus: copies of the voice on slowly moving short delays (the "processed intelligence" doubling). */
function chorus(ctx: BaseAudioContext, ms: number[], gains: number[], hz: number[], depthMs: number[], dry: number): [AudioNode, AudioNode] {
  const input = gainNode(ctx, 1), output = gainNode(ctx, 1);
  input.connect(gainNode(ctx, dry)).connect(output);
  ms.forEach((m, i) => {
    const d = ctx.createDelay(0.1);
    d.delayTime.value = (m + depthMs[i] / 2) / 1000;
    const lfo = ctx.createOscillator();
    lfo.frequency.value = hz[i];
    const depth = gainNode(ctx, depthMs[i] / 2000);
    lfo.connect(depth).connect(d.delayTime);
    lfo.start();
    input.connect(d).connect(gainNode(ctx, gains[i])).connect(output);
  });
  return [input, output];
}

/* The faint metallic edge: a very short moving delay fed back into itself, mixed under the voice. */
function edge(ctx: BaseAudioContext): [AudioNode, AudioNode] {
  const input = gainNode(ctx, 1), output = gainNode(ctx, 1);
  input.connect(output);
  const d = ctx.createDelay(0.01);
  d.delayTime.value = 0.00075;
  const lfo = ctx.createOscillator();
  lfo.frequency.value = 0.25;
  lfo.connect(gainNode(ctx, 0.0006)).connect(d.delayTime);
  lfo.start();
  const fb = gainNode(ctx, 0.25);
  input.connect(d);
  d.connect(fb).connect(d);
  d.connect(gainNode(ctx, 0.5)).connect(output);
  const [eqIn, eqOut] = series([gainNode(ctx, 0.75), biquad(ctx, "peaking", 2400, 2, 2)]);
  output.connect(eqIn);
  return [input, eqOut];
}

function limiter(ctx: BaseAudioContext, trim: number): [AudioNode, AudioNode] {
  const c = ctx.createDynamicsCompressor();
  c.threshold.value = -3;
  c.knee.value = 0;
  c.ratio.value = 20;
  c.attack.value = 0.002;
  c.release.value = 0.1;
  return series([gainNode(ctx, trim), c]);
}

/* Builds the chain between `source` and `destination`. */
export async function buildChain(ctx: BaseAudioContext, source: AudioNode, destination: AudioNode, fx: VoiceFx): Promise<void> {
  if (fx === "off") {
    source.connect(destination);
    return;
  }
  const parts: [AudioNode, AudioNode][] = [];
  if (fx === "cinematic") {
    const p = await pitch(ctx, 0.917);
    parts.push([p, p]);
    parts.push(studio(ctx));
    parts.push(taps(ctx, [23, 41, 67], [0.16, 0.10, 0.06]));
    parts.push(limiter(ctx, 0.9));
  } else {
    const p = await pitch(ctx, 0.891);
    parts.push([p, p]);
    parts.push(studio(ctx));
    parts.push(chorus(ctx, [12, 19, 31], [0.35, 0.28, 0.2], [0.3, 0.4, 0.25], [1.5, 2, 1.2], 0.6));
    parts.push(edge(ctx));
    parts.push(series([biquad(ctx, "highpass", 120), biquad(ctx, "lowpass", 9000)]));
    parts.push(taps(ctx, [35, 60, 95], [0.22, 0.14, 0.08]));
    parts.push(limiter(ctx, 1.0));
  }
  let prev: AudioNode = source;
  for (const [inp, out] of parts) {
    prev.connect(inp);
    prev = out;
  }
  prev.connect(destination);
}

/* Live use: plays a WebRTC stream through the chain. Chrome only pulls a remote WebRTC track when it is attached to a
 * media element, so the caller keeps its <audio> element on the stream, muted. */
export class VoicePlayer {
  ctx: AudioContext | null = null;

  async play(stream: MediaStream, fx: VoiceFx): Promise<boolean> {
    if (fx === "off" || typeof AudioWorkletNode === "undefined") return false;
    try {
      this.ctx = new AudioContext({ latencyHint: "interactive" });
      await buildChain(this.ctx, this.ctx.createMediaStreamSource(stream), this.ctx.destination, fx);
      if (this.ctx.state === "suspended") await this.ctx.resume();
      return this.ctx.state === "running";
    } catch {
      this.close();
      return false; // the caller plays the plain voice instead
    }
  }

  close(): void {
    this.ctx?.close().catch(() => {});
    this.ctx = null;
  }
}

/* Offline rendering of a clip through the chain (used to check it against the audition's ffmpeg clips). */
export async function renderOffline(samples: Float32Array, rate: number, fx: VoiceFx): Promise<Float32Array> {
  const ctx = new OfflineAudioContext(1, samples.length + Math.round(rate * 0.2), rate);
  const buf = ctx.createBuffer(1, samples.length, rate);
  buf.getChannelData(0).set(samples);
  const src = ctx.createBufferSource();
  src.buffer = buf;
  await buildChain(ctx, src, ctx.destination, fx);
  src.start();
  return (await ctx.startRendering()).getChannelData(0);
}
