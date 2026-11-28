/*
 * Jarvis live (specs/jarvis.md, Parts 3 and 11): the two audio processors the page needs.
 *
 * "jarvis-mic": the microphone, resampled to 16-bit-ready mono at 24 kHz, in 20 ms frames (480 samples) for the
 *   voice activity detection on the page and for the server (OpenAI speech recognition takes PCM at 24 kHz).
 * "jarvis-player": Jarvis's voice (Fish Audio PCM at 24 kHz) from a queue; "flush" empties it at once, which is how an
 *   interruption silences him before the server even hears about it. It reports when it starts and stops playing.
 *   It also sets his volume ("volume", the one knob) at one steady level (owner, 29 November: "voice distorts a bit"
 *   (loud voices clipped on loud syllables), then "the voice keeps going high and low": a limiter that rode every
 *   syllable made him waver). His voice arrives about twice as fast as it plays, so the player knows his loudest moment
 *   before it is heard (`loudest`, from every chunk as it is queued) and holds one gain that keeps it under CEILING.
 *   A louder moment later steps the gain down once, smoothly, before it plays; the gain never pumps back up.
 */
const CEILING = 0.631; // -4 dBFS: the WebRTC loop adds about 2 dB on peaks, so the speaker still gets headroom
const STEP = 0.985; // the most the gain falls per 128-sample block (5.3 ms) when it must come down: smooth, not a jump

class JarvisMic extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = sampleRate / 24000; // input samples per output sample
    this.pos = 0;
    this.frame = new Float32Array(480);
    this.n = 0;
    this.prev = 0;
  }

  process(inputs) {
    const inp = inputs[0] && inputs[0][0];
    if (!inp) return true;
    // Linear interpolation from the context's rate to 24 kHz; position -1 is the last sample of the previous block.
    const last = inp.length - 1;
    while (this.pos <= last) {
      const i = Math.floor(this.pos), f = this.pos - i;
      const a = i < 0 ? this.prev : inp[i];
      const b = i + 1 <= last ? inp[i + 1] : inp[last];
      this.frame[this.n++] = a + (b - a) * f;
      if (this.n === 480) {
        this.port.postMessage(this.frame, [this.frame.buffer]);
        this.frame = new Float32Array(480);
        this.n = 0;
      }
      this.pos += this.step;
    }
    this.pos -= inp.length;
    this.prev = inp[last];
    return true;
  }
}

class JarvisPlayer extends AudioWorkletProcessor {
  constructor() {
    super();
    this.queue = [];
    this.cur = null;
    this.at = 0;
    this.playing = false;
    this.volume = 1;
    this.gain = 1; // the level's own gain, at most 1, on top of the volume
    this.loudest = 0; // the loudest sample of his voice seen so far (this conversation)
    this.port.onmessage = (e) => {
      const m = e.data;
      if (m.type === "push") {
        this.queue.push(m.samples);
        const before = this.loudest;
        for (let k = 0; k < m.samples.length; k++) { const v = Math.abs(m.samples[k]); if (v > this.loudest) this.loudest = v; }
        if (this.loudest > before * 1.06) this.port.postMessage({ type: "loudest", value: this.loudest }); // remembered by the page
      }
      else if (m.type === "loudest") this.loudest = Math.max(this.loudest, Math.min(1, Number(m.value) || 0));
      else if (m.type === "flush") { this.queue = []; this.cur = null; this.at = 0; }
      else if (m.type === "volume") this.volume = Math.max(0, Math.min(4, Number(m.value) || 0));
    };
  }


  process(_inputs, outputs) {
    const out = outputs[0] && outputs[0][0];
    if (!out) return true;
    // One steady level: the gain that keeps the loudest moment seen so far under CEILING. It only ever comes down
    // (gently, a little each block), and a new knob setting moves it at once to the new safe level.
    const vol = this.volume;
    const safe = this.loudest * vol > CEILING ? CEILING / (this.loudest * vol) : 1;
    const start = this.gain;
    const end = safe < start ? Math.max(safe, start * STEP) : safe;
    let i = 0;
    while (i < out.length) {
      if (!this.cur) {
        this.cur = this.queue.shift() || null;
        this.at = 0;
        if (!this.cur) break;
      }
      const n = Math.min(out.length - i, this.cur.length - this.at);
      for (let k = 0; k < n; k++) {
        const g = start + (end - start) * ((i + k) / out.length);
        let v = this.cur[this.at + k] * vol * g;
        if (v > CEILING) v = CEILING; else if (v < -CEILING) v = -CEILING; // never reached in practice: a last guard
        out[i + k] = v;
      }
      i += n;
      this.at += n;
      if (this.at >= this.cur.length) this.cur = null;
    }
    this.gain = end;
    out.fill(0, i);
    for (let c = 1; c < outputs[0].length; c++) outputs[0][c].set(out);
    const playing = !!this.cur || this.queue.length > 0;
    if (playing !== this.playing) {
      this.playing = playing;
      this.port.postMessage({ type: "playing", playing });
    }
    return true;
  }
}

registerProcessor("jarvis-mic", JarvisMic);
registerProcessor("jarvis-player", JarvisPlayer);
