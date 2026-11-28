/*
 * Jarvis live (specs/jarvis.md, Parts 3 and 11): the two audio processors the page needs.
 *
 * "jarvis-mic": the microphone, resampled to 16-bit-ready mono at 24 kHz, in 20 ms frames (480 samples) for the
 *   voice activity detection on the page and for the server (OpenAI speech recognition takes PCM at 24 kHz).
 * "jarvis-player": Jarvis's voice (Fish Audio PCM at 24 kHz) from a queue; "flush" empties it at once, which is how an
 *   interruption silences him before the server even hears about it. It reports when it starts and stops playing.
 *   It also sets his volume ("volume", the one knob) through a look-ahead limiter (owner, 29 November: "voice distorts
 *   a bit, frequently ... hampers premium experience"; measured: a louder voice hit full scale on loud syllables and was
 *   clipped, which the old compressor did not prevent). The queue holds his voice ahead of time, so the limiter sees a
 *   loud syllable coming and lowers the gain smoothly before it: nothing ever goes above CEILING.
 */
const CEILING = 0.631; // -4 dBFS: the WebRTC loop adds about 2 dB on peaks, so the speaker still gets headroom
const BLOCK = 128;
const RELEASE = 1.004; // per 128-sample block (5.3 ms) the gain may rise this much: back to full in about 0.5 s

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
    this.gain = 1; // the limiter's own gain, at most 1, on top of the volume
    this.port.onmessage = (e) => {
      const m = e.data;
      if (m.type === "push") this.queue.push(m.samples);
      else if (m.type === "flush") { this.queue = []; this.cur = null; this.at = 0; }
      else if (m.type === "volume") this.volume = Math.max(0, Math.min(4, Number(m.value) || 0));
    };
  }

  /** The loudest sample in the n samples after the next `skip`, without taking them from the queue. */
  peakAhead(skip, n) {
    let peak = 0, left = skip + n, pos = 0;
    const scan = (arr, from) => {
      for (let k = from; k < arr.length && left > 0; k++, left--, pos++) {
        if (pos >= skip) { const v = Math.abs(arr[k]); if (v > peak) peak = v; }
      }
    };
    if (this.cur) scan(this.cur, this.at);
    for (let q = 0; q < this.queue.length && left > 0; q++) scan(this.queue[q], 0);
    return peak;
  }

  process(_inputs, outputs) {
    const out = outputs[0] && outputs[0][0];
    if (!out) return true;
    // The limiter: the gain this block ends on is low enough for the two blocks after it, so it is already down when a
    // loud syllable arrives; it rises again slowly. A ramp inside the block keeps the change smooth.
    const vol = this.volume;
    const ahead = this.peakAhead(out.length, 2 * BLOCK) * vol;
    const start = this.gain;
    const end = Math.min(1, start * RELEASE, ahead > CEILING ? CEILING / ahead : 1);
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
