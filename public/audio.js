let ctx, audio, request;
export function sound(game) {
  const saved = localStorage.getItem('lq_reader');
  game.voice = game.voices.some((v) => v.id === saved) ? saved : game.voices[0]?.id || 'teacher';
  game.speed = localStorage.getItem('lq_speed') === 'slow' ? 'slow' : 'normal';
  game.preview = () => game.speak('Spell the word. Sheep. The sheep is on the farm.', undefined, true);
  game.setSpeed = (speed) => {
    game.speed = speed;
    localStorage.setItem('lq_speed', speed);
    game.preview();
  };
  game.muted = localStorage.getItem('lq_mute') === '1';
  game.setVoice = (id) => {
    game.voice = id;
    localStorage.setItem('lq_reader', id);
    game.preview();
  };
  function stop() {
    request?.abort();
    audio?.pause();
    window.speechSynthesis?.cancel();
  }
  game.stopSpeech = stop;
  game.toggleSound = () => {
    game.muted = !game.muted;
    localStorage.setItem('lq_mute', game.muted ? '1' : '0');
    stop();
    game.chime();
  };
  game.chime = (hz = 520, win = false) => {
    if (game.muted || !window.AudioContext) return;
    ctx ??= new AudioContext();
    if (ctx.state === 'suspended') ctx.resume();
    (win ? [1, 1.25, 1.5, 2] : [1]).forEach((ratio, i) => {
      const o = ctx.createOscillator(),
        gain = ctx.createGain(),
        t = ctx.currentTime + i * 0.1;
      o.type = 'triangle';
      o.frequency.value = hz * ratio;
      gain.gain.setValueAtTime(0.14, t);
      gain.gain.exponentialRampToValueAtTime(0.001, t + 0.21);
      o.connect(gain);
      gain.connect(ctx.destination);
      o.start(t);
      o.stop(t + 0.22);
    });
  };
  game.speak = async (text, duration, preview = false) => {
    stop();
    if ((game.muted && !preview) || !text) return;
    const controller = (request = new AbortController());
    try {
      const res = await fetch(
        '/api/say?t=' + encodeURIComponent(text) + '&v=' + encodeURIComponent(game.voice),
        { signal: controller.signal },
      );
      if (!res.ok) throw new Error('Server voice unavailable');
      const blob = await res.blob();
      if (controller.signal.aborted) return;
      const url = URL.createObjectURL(blob);
      audio = new Audio(url);
      audio.playbackRate = game.speed === 'slow' ? 0.82 : 1;
      audio.preservesPitch = true;
      const clip = audio;
      clip.onloadedmetadata = () => {
        if (!controller.signal.aborted && Number.isFinite(clip.duration))
          duration?.(clip.duration / clip.playbackRate);
      };
      const release = () => URL.revokeObjectURL(url);
      audio.onended = audio.onpause = audio.onerror = release;
      await audio.play();
    } catch {
      if (controller.signal.aborted) return;
      if (window.speechSynthesis) {
        const u = new SpeechSynthesisUtterance(text);
        u.lang = 'en-US';
        const local = window.speechSynthesis
          .getVoices()
          .find((v) => v.localService && v.lang.startsWith('en'));
        if (!local) return;
        u.voice = local;
        u.rate = game.speed === 'slow' ? 0.67 : 0.82;
        window.speechSynthesis.speak(u);
      }
    }
  };
}
