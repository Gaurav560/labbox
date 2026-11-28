/*
 * Jarvis's voice: a pitch shifter for the voice processing in jarvisVoice.ts (owner, 28 November: verse, the
 * "cinematic" and "ai-system" mixes). Two read heads move through a short delay line at `ratio` times the speed of
 * the writer, each faded in and out with a sin-squared window half a window apart, so their sum is smooth. This lowers
 * pitch and the voice's formants together, like the audition's "rubberband ... formant=shifted" (a larger chest and
 * head), and keeps time unchanged. About 60 ms of latency.
 */
class JarvisPitch extends AudioWorkletProcessor {
  static get parameterDescriptors() {
    return [{ name: "ratio", defaultValue: 1, minValue: 0.5, maxValue: 2, automationRate: "k-rate" }];
  }

  constructor() {
    super();
    this.window = Math.round(sampleRate * 0.06);
    this.buf = new Float32Array(this.window * 4);
    this.w = 0;
    this.phase = 0;
  }

  process(inputs, outputs, params) {
    const out = outputs[0] && outputs[0][0];
    if (!out) return true;
    const inp = inputs[0] && inputs[0][0];
    const ratio = params.ratio[0];
    const buf = this.buf, n = buf.length, win = this.window;
    const step = (1 - ratio) / win;
    for (let i = 0; i < out.length; i++) {
      buf[this.w] = inp ? inp[i] : 0;
      this.phase += step;
      if (this.phase >= 1) this.phase -= 1;
      else if (this.phase < 0) this.phase += 1;
      let y = 0;
      for (let k = 0; k < 2; k++) {
        let p = this.phase + k * 0.5;
        if (p >= 1) p -= 1;
        let r = this.w - (p * win + 1);
        while (r < 0) r += n;
        const i0 = Math.floor(r), f = r - i0, i1 = (i0 + 1) % n;
        const s = buf[i0] + (buf[i1] - buf[i0]) * f;
        const g = Math.sin(Math.PI * p);
        y += s * g * g;
      }
      out[i] = y;
      this.w = (this.w + 1) % n;
    }
    for (let c = 1; c < outputs[0].length; c++) outputs[0][c].set(out);
    return true;
  }
}

registerProcessor("jarvis-pitch", JarvisPitch);
