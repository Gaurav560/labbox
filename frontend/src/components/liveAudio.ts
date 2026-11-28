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
}

const WORKLET = "/jarvis-live.worklet.js";
export const VOLUME_MAX = 1.7; // +4.6 dB: the most his voice can be raised without distortion
export const VOLUME_DEFAULT = 1.4;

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
  private loop: [RTCPeerConnection, RTCPeerConnection] | null = null;
  private outEl: HTMLAudioElement | null = null;
  private analyser: AnalyserNode | null = null;
  private wave = new Float32Array(512);
  micDb = -100; // the learner's latest loudness, for the visualiser
  private playingNow = false;
  private playingUntil = 0; // a little after his voice stops, the echo guard still holds
  muted = false;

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
    this.player.connect(this.volume).connect(limit);
    const dest = this.out.createMediaStreamDestination();
    limit.connect(dest);
    if (!(await this.loopback(dest.stream))) limit.connect(this.out.destination); // no WebRTC: plain playback
    this.analyser = this.out.createAnalyser();
    this.analyser.fftSize = 512;
    this.volume.connect(this.analyser);
  }

  /* His voice through a WebRTC connection to this same page: Chrome's echo cancellation then treats it like a call's
   * audio and removes it from the microphone (speakers instead of headphones). Opus at a high bitrate keeps the voice. */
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
    this.on.level?.(db);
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
