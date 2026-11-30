/*
 * Jarvis live, the browser's audio (specs/jarvis.md, Parts 3 and 11; owner, 28 November, night: "use open ai real time
 * to answer and listen and fish audio to just speak").
 *
 * Listening: the microphone (with the browser's echo cancellation, noise suppression and gain control) is resampled to
 * 24 kHz by the "jarvis-mic" worklet and streamed to the server continuously, 20 ms at a time, while it is not muted.
 * The server passes it to OpenAI Realtime, which decides when the learner has finished speaking (semantic turn
 * detection) and when they start talking over him. Nothing here decides turns any more.
 * Speaking: Fish Audio's PCM arrives per turn and goes to the "jarvis-player" worklet queue; flush() silences him at
 * once (the server says "barge_in" the moment OpenAI hears the learner).
 * Speakers (owner: "i am talking over speaker"): his voice is played through a local WebRTC loop, so Chrome's echo
 * cancellation knows it and removes it from the microphone, as it did for the OpenAI realtime voice.
 */

export interface LiveAudioEvents {
  frame: (pcm: ArrayBuffer) => void; // 16-bit little-endian PCM, 24 kHz mono, 20 ms
  playing: (on: boolean) => void;
  level?: (db: number) => void;
  voice?: (frames: number) => void; // every 100 ms with any: how many 20 ms slices sounded like a human voice
}

/*
 * Is this slice a voice? (owner, 28 November: "when I moved my hair ... my chair's sound cut off the talk"). A voice has
 * a pitch: its waveform repeats every 2.5 to 14 ms (70 to 400 Hz), and most of its energy is below about 800 Hz.
 * Rustling, hiss, rumble and creaks have no such repeat, or their energy sits higher. The check looks at the last 40 ms,
 * at 12 kHz and low-passed at 800 Hz, for the strongest repeat in that range (normalised autocorrelation), searched only
 * after the signal first falls out of step with itself (smooth rumble never does). Measured on speech and on noises:
 * 70 to 80% of speech slices pass, 1% or less of hiss, rumble, rustle and creak; about 4 ms of work a second of audio.
 */
function periodicity(x: Float32Array): number {
  let dipped = false, best = 0;
  for (let lag = 4; lag <= 171; lag++) {
    let xy = 0, xx = 0, yy = 0;
    for (let i = 0; i + lag < x.length; i++) {
      const a = x[i], b = x[i + lag];
      xy += a * b; xx += a * a; yy += b * b;
    }
    const r = xy / Math.sqrt(xx * yy + 1e-12);
    if (!dipped) { if (r < 0) dipped = true; continue; }
    if (lag >= 30 && r > best) best = r;
  }
  return best;
}
const LOW = 1 - Math.exp((-2 * Math.PI * 800) / 12000); // a two-pole low-pass at 800 Hz, for 12 kHz
const VOICE_DB = -50; // quieter than this is not the learner (they speak at about -45 dBFS on a laptop microphone)
const VOICE_DB_OVER_HIM = -44; // while he plays, what is left of his voice after echo cancellation must not count
const VOICE_PITCH = 0.55;
// Keeping the speaker awake (owner, 28 November: "the first one or two words of every answer are cut"; his speaker is a
// Bluetooth one). Speakers like that mute their amplifier on digital silence and open it a moment after sound returns,
// swallowing his first words. A faint, low rumble under the output (-60 dBFS, 120 to 400 Hz) keeps it awake. Owner,
// 29 November: "a constant machine voice, like a CPU over working, until I log out ... winter night, everything still":
// it now plays only around his speech (from the moment the learner stops talking, or a reply starts, until 3 s after
// his voice ends), where his voice covers it, and it is a soft low rumble instead of a hiss.
const KEEP_AWAKE_DB = -63.9; // measured after the WebRTC loop: -60 dBFS while on (his voice peaks near -5), silence while off
const VOICE_LOW_DB = -53; // the low band itself must be loud enough
const VOICE_LOW_SHARE = 8; // and hold most of the energy: within 8 dB of the whole

const WORKLET = "/jarvis-live.worklet.js";
const LOUDEST_KEY = "labbox.jarvis.loudest"; // his voice's loudest moment, for a steady level from the first word
export const VOLUME_MAX = 1.7; // +4.6 dB: the most his voice can be raised without distortion
export const VOLUME_DEFAULT = 1.4;

/** An iPhone or iPad (an iPad reports itself as a Mac with a touch screen). */
export function isIOS(): boolean {
  return /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
}

/** A phone or tablet: a touch screen as the main pointer. */
export function isPhone(): boolean {
  return Boolean(window.matchMedia?.("(pointer: coarse)").matches);
}

function toPcm16(f: Float32Array): ArrayBuffer {
  const out = new Int16Array(f.length);
  for (let i = 0; i < f.length; i++) {
    const s = Math.max(-1, Math.min(1, f[i]));
    out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return out.buffer;
}

export class LiveAudio {
  private out: AudioContext; // playback, at 24 kHz like Fish Audio's PCM (on an iPhone, at the phone's own rate)
  private waiting: Float32Array[] = []; // his voice (24 kHz) not yet played to the end: replayed if playback is rebuilt
  private inCtx: AudioContext | null = null; // microphone, at the device's own rate
  private player: AudioWorkletNode | null = null;
  private volume: GainNode | null = null;
  private ducker: GainNode | null = null;
  private awake: GainNode | null = null; // the keep-awake rumble's switch
  private sleepTimer = 0;
  private level = 1.4;
  private micNode: AudioWorkletNode | null = null;
  private stream: MediaStream | null = null;
  private loop: [RTCPeerConnection, RTCPeerConnection] | null = null;
  private outEl: HTMLAudioElement | null = null;
  private analyser: AnalyserNode | null = null;
  private wave = new Float32Array(512);
  micDb = -100; // the learner's latest loudness, for the visualiser
  private last40 = new Float32Array(480); // the last 40 ms at 12 kHz, low-passed, for the pitch check
  private lp1 = 0;
  private lp2 = 0;
  private voiced = 0;
  private slices = 0;
  private playingNow = false;
  private playingUntil = 0; // a little after his voice stops, the echo guard still holds
  muted = false;

  constructor(private on: LiveAudioEvents) {
    // An iPhone plays a context made at a rate other than its own a few percent slow and deep once the microphone
    // opens (owner's iPhone, 1 December: "deeper and slower"), so there he plays at the phone's rate, resampled in play().
    this.out = new AudioContext(isIOS() ? { latencyHint: "interactive" } : { sampleRate: 24000, latencyHint: "interactive" });
  }

  get running(): boolean {
    return this.out.state === "running";
  }

  /** Loads the player. Works before a tap; sound starts when resume() is allowed. */
  async init(): Promise<void> {
    await this.out.audioWorklet.addModule(WORKLET);
    this.player = new AudioWorkletNode(this.out, "jarvis-player", { numberOfInputs: 0, numberOfOutputs: 1, outputChannelCount: [1] });
    this.player.port.onmessage = (e) => {
      if (e.data?.type === "loudest") { // his loudest moment so far: remembered, so the next conversation starts at a steady level
        try { localStorage.setItem(LOUDEST_KEY, String(e.data.value)); } catch { /* private window: fine */ }
        return;
      }
      if (e.data?.type !== "playing") return;
      this.playingNow = e.data.playing;
      if (!e.data.playing) this.waiting = []; // all of it was heard
      if (e.data.playing) this.wake();
      else { this.playingUntil = performance.now() + 300; this.sleepSoon(); }
      this.on.playing(e.data.playing);
    };
    // One volume knob (owner, 28 November: "one knob just one"), applied inside the player through its look-ahead
    // limiter (public/jarvis-live.worklet.js): loud syllables are turned down smoothly before they arrive, so nothing
    // clips, whatever the voice or the knob (owner, 29 November: "voice distorts a bit").
    this.player.port.postMessage({ type: "volume", value: this.level });
    let loudest = 0.56; // -5 dBFS, a typical Fish Audio voice's loudest moment, until his own is known
    try { loudest = Number(localStorage.getItem(LOUDEST_KEY)) || loudest; } catch { /* no storage: the default */ }
    this.player.port.postMessage({ type: "loudest", value: loudest });
    this.volume = this.out.createGain(); // the visualiser's tap (gain 1)
    const limit = this.out.createGain(); // where the output and the keep-awake hiss meet
    // The ducker lowers him while a sound is checked (it may be the learner, or a chair), like OpenAI's own voice.
    this.ducker = this.out.createGain();
    this.player.connect(this.ducker).connect(this.volume);
    const phone = isPhone();
    if (phone) this.louder(this.volume, limit);
    else this.volume.connect(limit);
    // The keep-awake hiss stops desktop audio from cutting his first syllable; on phones it was heard as a constant sound
    // (owner's iPhone test, 30 November), so touch screens go without it.
    if (!phone) this.keepAwake(limit);
    const dest = this.out.createMediaStreamDestination();
    limit.connect(dest);
    if (!(await this.loopback(dest.stream))) limit.connect(this.out.destination); // no WebRTC: plain playback
    this.analyser = this.out.createAnalyser();
    this.analyser.fftSize = 512;
    this.volume.connect(this.analyser);
  }

  /* The faint hiss (KEEP_AWAKE_DB): two seconds of noise, looped, low-passed at 2 kHz so it is soft, not sharp. It joins
   * after the volume knob, the ducker and the visualiser's tap, so none of them sees it. */
  private keepAwake(into: AudioNode): void {
    const rate = this.out.sampleRate, buf = this.out.createBuffer(1, rate * 2, rate), d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() + Math.random() + Math.random() - 1.5) * 2; // RMS 1
    const src = this.out.createBufferSource();
    src.buffer = buf;
    src.loop = true;
    const low = this.out.createBiquadFilter();
    low.type = "highpass";
    low.frequency.value = 120;
    const soft = this.out.createBiquadFilter();
    soft.type = "lowpass";
    soft.frequency.value = 400;
    const level = this.out.createGain();
    level.gain.value = 10 ** (KEEP_AWAKE_DB / 20) / Math.sqrt(280 / (rate / 2)); // the filters keep about 280 Hz of the band
    this.awake = this.out.createGain();
    this.awake.gain.value = 0; // off until he is about to speak
    src.connect(low).connect(soft).connect(level).connect(this.awake).connect(into);
    src.start();
  }

  /** The keep-awake rumble on: he is about to speak or speaking. It goes off 3 s after his voice stops. */
  wake(): void {
    window.clearTimeout(this.sleepTimer);
    this.sleepTimer = 0;
    this.awake?.gain.setTargetAtTime(1, this.out.currentTime, 0.05);
  }

  private sleepSoon(): void {
    window.clearTimeout(this.sleepTimer);
    this.sleepTimer = window.setTimeout(() => this.awake?.gain.setTargetAtTime(0, this.out.currentTime, 0.4), 3000);
  }

  /* His voice through a WebRTC connection to this same page: Chrome's echo cancellation then treats it like a call's
   * audio and removes it from the microphone (speakers instead of headphones). Opus at a high bitrate keeps the voice. */
  /** Phones (owner, 1 December: "the voice is a bit low on phone"): with the microphone open, a phone plays web audio
   * at its call level, quieter than media. The player already brings his loudest moments to -4 dBFS, so turning him up
   * would only clip; instead a compressor brings his quieter syllables up toward the loud ones, a little makeup gain
   * follows, and a fast second compressor catches what is left. Measured offline on three of his voice clips: 8 to 10 dB
   * louder on average, peaks at -2.7 to -3.2 dBFS (a first try at +9.5 dB makeup peaked at +5 dBFS: clipping). */
  private louder(from: AudioNode, to: AudioNode): void {
    const ctx = this.out!;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -20;
    comp.knee.value = 6;
    comp.ratio.value = 3;
    comp.attack.value = 0.003;
    comp.release.value = 0.15;
    const makeup = ctx.createGain();
    makeup.gain.value = 10 ** (1.5 / 20);
    const catcher = ctx.createDynamicsCompressor();
    catcher.threshold.value = -11;
    catcher.knee.value = 0;
    catcher.ratio.value = 20;
    catcher.attack.value = 0.001;
    catcher.release.value = 0.05;
    from.connect(comp).connect(makeup).connect(catcher).connect(to);
  }

  private async loopback(stream: MediaStream): Promise<boolean> {
    if (typeof RTCPeerConnection === "undefined") return false;
    try {
      const a = new RTCPeerConnection(), b = new RTCPeerConnection();
      a.onicecandidate = (e) => { if (e.candidate) b.addIceCandidate(e.candidate).catch(() => {}); };
      b.onicecandidate = (e) => { if (e.candidate) a.addIceCandidate(e.candidate).catch(() => {}); };
      const el = new Audio();
      el.autoplay = true;
      b.ontrack = (e) => { el.srcObject = e.streams[0] ?? new MediaStream([e.track]); el.play().catch(() => {}); };
      stream.getAudioTracks().forEach((t) => a.addTrack(t, stream));
      const hq = (sdp?: string) => (sdp ?? "").replace(/useinbandfec=1/g, "useinbandfec=1;maxaveragebitrate=128000;stereo=0");
      const offer = await a.createOffer();
      await a.setLocalDescription(offer);
      await b.setRemoteDescription({ type: "offer", sdp: hq(offer.sdp) });
      const answer = await b.createAnswer();
      await b.setLocalDescription(answer);
      await a.setRemoteDescription({ type: "answer", sdp: hq(answer.sdp) });
      this.loop = [a, b];
      this.outEl = el;
      return true;
    } catch {
      return false;
    }
  }

  /** After a click or tap (browsers allow sound only then). */
  async resume(): Promise<boolean> {
    try {
      if (this.out.state === "suspended") await this.out.resume();
      if (this.inCtx?.state === "suspended") await this.inCtx.resume();
      if (this.outEl?.paused) await this.outEl.play();
    } catch { /* still suspended: a tap will do it */ }
    return this.running && !this.outEl?.paused;
  }

  /** Opens the microphone. Throws the browser's own error (NotAllowedError, NotFoundError, ...). */
  private starting: Promise<void> | null = null;
  /** One opening at a time: an iPhone tap fires touchend, pointerdown and click, and each asked for the microphone
   * (owner's iPhone test, 30 November: "The microphone could not be opened" while it was on). */
  async startMic(): Promise<void> {
    if (this.stream) return;
    if (!this.starting) this.starting = this.openMic().finally(() => { this.starting = null; });
    return this.starting;
  }

  private async openMic(): Promise<void> {
    if (this.stream) return;
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    });
    this.inCtx = new AudioContext({ latencyHint: "interactive" });
    // An open microphone moves an iPhone to another rate (its call mode). Playback made before that is rebuilt at the
    // new rate, or he would sound slow and deep.
    if (isIOS() && this.player && this.inCtx.sampleRate !== this.out.sampleRate) await this.rebuildOutput(this.inCtx.sampleRate);
    await this.inCtx.audioWorklet.addModule(WORKLET);
    const src = this.inCtx.createMediaStreamSource(this.stream);
    this.micNode = new AudioWorkletNode(this.inCtx, "jarvis-mic", { numberOfInputs: 1, numberOfOutputs: 1, channelCount: 1, channelCountMode: "explicit" });
    this.micNode.port.onmessage = (e) => this.onFrame(e.data as Float32Array);
    const sink = this.inCtx.createGain(); // the worklet must reach the destination to run; silently
    sink.gain.value = 0;
    src.connect(this.micNode).connect(sink).connect(this.inCtx.destination);
    if (this.inCtx.state === "suspended") await this.inCtx.resume().catch(() => {});
  }

  /** Playback again, at the rate the phone runs at now; what was waiting for a tap plays from the start. */
  private async rebuildOutput(rate: number): Promise<void> {
    const old = this.out, waiting = this.waiting;
    this.waiting = [];
    this.loop?.forEach((pc) => pc.close());
    this.loop = null;
    if (this.outEl) { this.outEl.pause(); this.outEl.srcObject = null; this.outEl = null; }
    this.player = null;
    window.clearTimeout(this.sleepTimer);
    old.close().catch(() => {});
    this.out = new AudioContext({ sampleRate: rate, latencyHint: "interactive" });
    await this.init();
    try {
      if (this.out.state === "suspended") await this.out.resume(); // allowed: the page is capturing the microphone
      const el = this.outEl as HTMLAudioElement | null; // set again by init()
      if (el?.paused) await el.play();
    } catch { /* a tap will do it */ }
    for (const f of waiting) this.push(f);
  }

  get micOpen(): boolean {
    return !!this.stream && this.stream.getAudioTracks().some((t) => t.readyState === "live");
  }

  setMuted(m: boolean): void {
    this.muted = m;
    this.stream?.getAudioTracks().forEach((t) => (t.enabled = !m));
  }

  /** Jarvis's voice for the current turn. */
  play(pcm: ArrayBuffer): void {
    if (!this.player) return;
    const i16 = new Int16Array(pcm);
    const f = new Float32Array(i16.length);
    for (let i = 0; i < i16.length; i++) f[i] = i16[i] / 0x8000;
    // Fish sends 24 kHz; push() resamples it to the rate playback runs at (an iPhone's own rate).
    this.waiting.push(f.slice()); // until it has played to the end: kept in case playback is rebuilt
    this.push(f);
  }

  /** 24 kHz voice into the player, resampled to the rate it runs at (linear, fine for a voice): a browser that kept
   * its own rate would otherwise play him fast and high, or slow and deep. */
  private push(voice24k: Float32Array): void {
    if (!this.player) return;
    let f = voice24k;
    const rate = this.out.sampleRate;
    if (rate !== 24000) {
      const n = Math.round(f.length * rate / 24000), r = new Float32Array(n), step = 24000 / rate;
      for (let i = 0; i < n; i++) { const x = i * step, k = Math.floor(x), t = x - k; r[i] = (f[k] ?? 0) * (1 - t) + (f[k + 1] ?? f[k] ?? 0) * t; }
      f = r;
    } else f = f.slice();
    this.player.port.postMessage({ type: "push", samples: f }, [f.buffer]);
  }

  /** The volume knob: 0 (silent) to VOLUME_MAX. */
  setVolume(v: number): void {
    this.level = Math.max(0, Math.min(VOLUME_MAX, v));
    this.player?.port.postMessage({ type: "volume", value: this.level });
  }

  /** Silences him at once and drops everything queued (an interruption). */
  flush(): void {
    this.waiting = [];
    this.player?.port.postMessage({ type: "flush" });
    this.duck(false);
  }

  /** Lowers his voice to a murmur (true) while a sound is checked, or brings it back (false). */
  duck(on: boolean): void {
    if (this.ducker) this.ducker.gain.setTargetAtTime(on ? 0.25 : 1, this.out.currentTime, on ? 0.03 : 0.08);
  }

  /** How loud his voice is right now, 0 to 1 (for the visualiser). */
  outputLevel(): number {
    if (!this.analyser) return 0;
    this.analyser.getFloatTimeDomainData(this.wave);
    let sum = 0;
    for (let i = 0; i < this.wave.length; i++) sum += this.wave[i] * this.wave[i];
    return Math.min(1, Math.sqrt(sum / this.wave.length) * 4);
  }

  get speaking(): boolean {
    return this.playingNow || performance.now() < this.playingUntil;
  }

  private onFrame(f: Float32Array): void {
    let sum = 0;
    for (let i = 0; i < f.length; i++) sum += f[i] * f[i];
    const db = 10 * Math.log10(sum / f.length + 1e-12);
    this.micDb = this.muted ? -100 : db;
    this.on.level?.(db);
    if (!this.muted && this.on.voice) {
      this.last40.copyWithin(0, 240); // keep the previous 20 ms, add this one at half the rate, low-passed
      let low = 0;
      for (let i = 0; i < 240; i++) {
        this.lp1 += LOW * ((f[2 * i] + f[2 * i + 1]) / 2 - this.lp1);
        this.lp2 += LOW * (this.lp1 - this.lp2);
        this.last40[240 + i] = this.lp2;
        low += this.lp2 * this.lp2;
      }
      const lowDb = 10 * Math.log10(low / 240 + 1e-12);
      if (db > (this.speaking ? VOICE_DB_OVER_HIM : VOICE_DB) && lowDb > VOICE_LOW_DB && lowDb > db - VOICE_LOW_SHARE
          && periodicity(this.last40) > VOICE_PITCH) this.voiced++;
      if (++this.slices === 5) {
        if (this.voiced) this.on.voice(this.voiced);
        this.slices = this.voiced = 0;
      }
    }
    if (!this.muted) this.on.frame(toPcm16(f)); // all of it: OpenAI decides when they speak and when they finish
  }

  stopMic(): void {
    this.stream?.getTracks().forEach((t) => t.stop());
    this.micNode?.disconnect();
    this.inCtx?.close().catch(() => {});
    this.stream = null;
    this.micNode = null;
    this.inCtx = null;
  }

  close(): void {
    this.stopMic();
    this.flush();
    this.loop?.forEach((pc) => pc.close());
    this.loop = null;
    if (this.outEl) this.outEl.srcObject = null;
    this.out.close().catch(() => {});
  }
}
