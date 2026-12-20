let ctx, audio, request;
export function sound(game) {
  game.voice = localStorage.getItem('lq_voice') || 'teacher';
  game.muted = localStorage.getItem('lq_mute') === '1';
  game.setVoice = (id) => {
    game.voice = id;
    localStorage.setItem('lq_voice', id);
    game.speak(id);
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
  game.speak = async (text) => {
    stop();
    if (game.muted || !text) return;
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
      const release = () => URL.revokeObjectURL(url);
      audio.onended = audio.onpause = audio.onerror = release;
      await audio.play();
    } catch {
      if (controller.signal.aborted) return;
      if (window.speechSynthesis) {
        const u = new SpeechSynthesisUtterance(text);
        u.lang = 'en-US';
        u.rate = 0.82;
        window.speechSynthesis.speak(u);
      }
    }
  };
}
