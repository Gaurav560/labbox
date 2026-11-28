/*
 * Jarvis live, the browser's audio (specs/jarvis.md, Parts 3 and 11).
 *
 * Listening: the microphone (with the browser's echo cancellation and noise suppression) goes through the "jarvis-mic"
 * worklet (20 ms frames at 24 kHz) into the voice activity detection below. Only while the learner speaks are frames
 * sent to the server, as 16-bit PCM, with 300 ms from just before the speech began.
 * Speaking: Fish Audio's PCM arrives per turn and goes to the "jarvis-player" worklet queue; flush() silences him at
 * once (an interruption is heard locally first, then told to the server).
 *
 * Voice activity detection: the loudness of each frame against an adaptive noise floor. Settings (Part 3.3):
 * threshold (dB above the floor), silence before a turn ends, minimum speech, maximum utterance; while Jarvis is
 * speaking the threshold rises by a guard, so his own voice from speakers is not taken for the learner.
 * Retuned 28 November (owner: "it doesnt catch my voice too often ... i have to speak too loud"): laptop microphones
 * give normal speech at about -45 to -50 dBFS, under the old -48 floor; speech now starts when 4 of the last 8 frames
 * are voiced (gaps between syllables no longer reset it); short answers ("yes") count; 500 ms before the start is kept.
 */

export interface VadSettings {
  thresholdDb: number; // above the noise floor
  minLevelDb: number; // never below this (quiet rooms)
  silenceMs: number; // a pause this long ends the utterance
  minSpeechMs: number; // shorter sounds are noise
  maxUtteranceMs: number; // a very long utterance is ended for them
  startMs: number; // speech must last this long to count as starting
  prerollMs: number; // audio kept from just before the start
  guardDb: number; // added while Jarvis is speaking (echo)
}

export const VAD_DEFAULTS: VadSettings = {
  thresholdDb: 9, minLevelDb: -62, silenceMs: 900, minSpeechMs: 150, maxUtteranceMs: 30_000, startMs: 80, prerollMs: 500,
  guardDb: 6,
};
const START_WINDOW = 8; // frames looked at to decide that speech has started (160 ms)

const FRAME_MS = 20;
export const VOLUME_MAX = 1.7; // +4.6 dB: the most his voice can be raised without distortion
export const VOLUME_DEFAULT = 1.4;
const WORKLET = "/jarvis-live.worklet.js";

export interface LiveAudioEvents {
  speechStart: () => void;
  speechEnd: () => void;
  speechCancel: () => void;
  frame: (pcm: ArrayBuffer) => void; // 16-bit little-endian PCM, 24 kHz mono
  playing: (on: boolean) => void;
  level: (db: number) => void;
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
  private out: AudioContext; // playback, at 24 kHz like Fish Audio's PCM
  private inCtx: AudioContext | null = null; // microphone, at the device's own rate
  private player: AudioWorkletNode | null = null;
  private volume: GainNode | null = null;
  private level = 1.4;
  private micNode: AudioWorkletNode | null = null;
  private stream: MediaStream | null = null;
  private vad = { speaking: false, floor: -60, recent: [] as boolean[], speechMs: 0, silenceMs: 0, preroll: [] as ArrayBuffer[] };
  private analyser: AnalyserNode | null = null;
  private wave = new Float32Array(512);
  micDb = -100; // the learner's latest loudness, for the visualiser
  private playingNow = false;
  private playingUntil = 0; // a little after his voice stops, the echo guard still holds
  muted = false;
  settings: VadSettings = { ...VAD_DEFAULTS };

  constructor(private on: LiveAudioEvents) {
    this.out = new AudioContext({ sampleRate: 24000, latencyHint: "interactive" });
  }

  get running(): boolean {
    return this.out.state === "running";
  }

  /** Loads the player. Works before a tap; sound starts when resume() is allowed. */
  async init(): Promise<void> {
    await this.out.audioWorklet.addModule(WORKLET);
    this.player = new AudioWorkletNode(this.out, "jarvis-player", { numberOfInputs: 0, numberOfOutputs: 1, outputChannelCount: [1] });
    this.player.port.onmessage = (e) => {
      if (e.data?.type !== "playing") return;
      this.playingNow = e.data.playing;
      if (!e.data.playing) this.playingUntil = performance.now() + 300;
      this.on.playing(e.data.playing);
    };
    // One volume knob (owner, 28 November: "one knob just one"). His natural peaks are about -5.6 dBFS, so the knob
    // stops at x1.7 (+4.6 dB): up to there nothing reaches the limiter, and nothing distorts.
    this.volume = this.out.createGain();
    this.volume.gain.value = this.level;
    const limit = this.out.createDynamicsCompressor();
    limit.threshold.value = -1;
    limit.knee.value = 0;
    limit.ratio.value = 20;
    limit.attack.value = 0.001;
    limit.release.value = 0.1;
    this.player.connect(this.volume).connect(limit).connect(this.out.destination);
    this.analyser = this.out.createAnalyser();
    this.analyser.fftSize = 512;
    this.volume.connect(this.analyser);
  }

  /** After a click or tap (browsers allow sound only then). */
  async resume(): Promise<boolean> {
    try {
      if (this.out.state === "suspended") await this.out.resume();
      if (this.inCtx?.state === "suspended") await this.inCtx.resume();
    } catch { /* still suspended */ }
    return this.running;
  }

  /** Opens the microphone. Throws the browser's own error (NotAllowedError, NotFoundError, ...). */
  async startMic(): Promise<void> {
    if (this.stream) return;
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    });
    this.inCtx = new AudioContext({ latencyHint: "interactive" });
    await this.inCtx.audioWorklet.addModule(WORKLET);
    const src = this.inCtx.createMediaStreamSource(this.stream);
    this.micNode = new AudioWorkletNode(this.inCtx, "jarvis-mic", { numberOfInputs: 1, numberOfOutputs: 1, channelCount: 1, channelCountMode: "explicit" });
    this.micNode.port.onmessage = (e) => this.onFrame(e.data as Float32Array);
    const sink = this.inCtx.createGain(); // the worklet must reach the destination to run; silently
    sink.gain.value = 0;
    src.connect(this.micNode).connect(sink).connect(this.inCtx.destination);
    if (this.inCtx.state === "suspended") await this.inCtx.resume().catch(() => {});
  }

  get micOpen(): boolean {
    return !!this.stream && this.stream.getAudioTracks().some((t) => t.readyState === "live");
  }

  setMuted(m: boolean): void {
    this.muted = m;
    this.stream?.getAudioTracks().forEach((t) => (t.enabled = !m));
    if (m && this.vad.speaking) this.endSpeech(true);
  }

  /** Jarvis's voice for the current turn. */
  play(pcm: ArrayBuffer): void {
    if (!this.player) return;
    const i16 = new Int16Array(pcm);
    const f = new Float32Array(i16.length);
    for (let i = 0; i < i16.length; i++) f[i] = i16[i] / 0x8000;
    this.player.port.postMessage({ type: "push", samples: f }, [f.buffer]);
  }

  /** The volume knob: 0 (silent) to VOLUME_MAX. */
  setVolume(v: number): void {
    this.level = Math.max(0, Math.min(VOLUME_MAX, v));
    if (this.volume) this.volume.gain.setTargetAtTime(this.level, this.out.currentTime, 0.02);
  }

  /** Silences him at once and drops everything queued (an interruption). */
  flush(): void {
    this.player?.port.postMessage({ type: "flush" });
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
    this.on.level(db);
    if (this.muted) return;
    const v = this.vad, s = this.settings;
    const pcm = toPcm16(f);
    if (!v.speaking) {
      // The floor follows the room: quickly down, slowly up (about 1.5 dB a second), never below digital silence.
      v.floor = Math.max(-85, db < v.floor ? v.floor * 0.8 + db * 0.2 : v.floor + 0.03);
      v.preroll.push(pcm);
      if (v.preroll.length > s.prerollMs / FRAME_MS) v.preroll.shift();
    }
    const guard = this.speaking ? s.guardDb : 0;
    const threshold = Math.max(v.floor + s.thresholdDb, s.minLevelDb) + guard;
    if (!v.speaking) {
      v.recent.push(db > threshold);
      if (v.recent.length > START_WINDOW) v.recent.shift();
      const voiced = v.recent.filter(Boolean).length;
      // Speech has started when enough of the last frames are voiced (more of them while he is talking: echo).
      if (voiced * FRAME_MS >= s.startMs && voiced >= (this.speaking ? 6 : 4)) {
        v.speaking = true;
        v.speechMs = voiced * FRAME_MS;
        v.silenceMs = 0;
        v.recent = [];
        this.on.speechStart();
        v.preroll.forEach((p) => this.on.frame(p));
        v.preroll = [];
      }
      return;
    }
    this.on.frame(pcm);
    v.speechMs += FRAME_MS;
    v.silenceMs = db > threshold - 6 ? 0 : v.silenceMs + FRAME_MS; // hysteresis: soft word endings still count
    if (v.silenceMs >= s.silenceMs) this.endSpeech(v.speechMs - v.silenceMs < s.minSpeechMs);
    else if (v.speechMs >= s.maxUtteranceMs) this.endSpeech(false);
  }

  private endSpeech(tooShort: boolean): void {
    const v = this.vad;
    v.speaking = false;
    v.recent = [];
    v.speechMs = 0;
    v.silenceMs = 0;
    if (tooShort) this.on.speechCancel();
    else this.on.speechEnd();
  }

  stopMic(): void {
    if (this.vad.speaking) this.endSpeech(true);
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
    this.out.close().catch(() => {});
  }
}
